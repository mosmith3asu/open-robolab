// Runs the joint firmware on a Seeed Studio XIAO ESP32-S3: CAN bus, USB, output sensor and watchdog.
#include <algorithm>
#include <cstdio>
#include <cstring>

#include "console.h"
#include "driver/i2c_master.h"
#include "driver/usb_serial_jtag.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "esp_twai.h"
#include "esp_twai_onchip.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"

// Wiring. The labels are printed on the board
static constexpr gpio_num_t CAN_TX = GPIO_NUM_1;  // D0, to CTX on the CAN board
static constexpr gpio_num_t CAN_RX = GPIO_NUM_2;  // D1, to CRX
static constexpr gpio_num_t I2C_SDA = GPIO_NUM_5;  // D4, to SDA of the AS5600
static constexpr gpio_num_t I2C_SCL = GPIO_NUM_6;  // D5, to SCL

static constexpr int64_t UPDATE_US = 1000000 / UPDATE_RATE_HZ;
static constexpr uint32_t WATCHDOG_MS = 500;  // saving the calibration can take part of this
static constexpr uint32_t SAVED_VERSION = 1;  // change it when Calibration changes
static constexpr int SENSOR_RETRY = 200;      // updates

class EspBoard : public Board {
public:
    bool begin() {
        received_ = xQueueCreate(32, sizeof(mks::Frame));
        usb_serial_jtag_driver_config_t usb = {};
        usb.tx_buffer_size = 4096;
        usb.rx_buffer_size = 2048;
        ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb));

        i2c_master_bus_config_t bus = {};
        bus.i2c_port = I2C_NUM_0;
        bus.sda_io_num = I2C_SDA;
        bus.scl_io_num = I2C_SCL;
        bus.clk_source = I2C_CLK_SRC_DEFAULT;
        bus.glitch_ignore_cnt = 7;
        bus.flags.enable_internal_pullup = true;
        ESP_ERROR_CHECK(i2c_new_master_bus(&bus, &i2c_));
        i2c_device_config_t sensor = {};
        sensor.dev_addr_length = I2C_ADDR_BIT_LEN_7;
        sensor.device_address = 0x36;  // AS5600
        sensor.scl_speed_hz = 400000;
        ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c_, &sensor, &sensor_));
        return set_bus_rate(1000000);
    }

    // ---- CAN ----

    void send(const mks::Frame& frame) override {
        // The CAN driver keeps pointing at the message until it is sent, so each needs its own place
        for (int i = 0; i < PLACES; i++) {
            Place& place = places_[(next_ + i) % PLACES];
            if (place.busy) continue;
            next_ = (next_ + i + 1) % PLACES;
            memcpy(place.data, frame.data, sizeof place.data);
            place.frame = {};
            place.frame.header.id = frame.id;
            place.frame.header.dlc = frame.length;
            place.frame.buffer = place.data;
            place.frame.buffer_len = frame.length;
            place.busy = true;
            if (twai_node_transmit(node_, &place.frame, 0) != ESP_OK) place.busy = false;
            return;
        }
        // All places busy: the message is lost, and the joint notices the missing answer
    }

    bool set_bus_rate(uint32_t bits_per_s) override {
        if (node_) {
            twai_node_disable(node_);
            twai_node_delete(node_);
            node_ = nullptr;
        }
        for (Place& place : places_) place.busy = false;
        xQueueReset(received_);
        bus_off_ = false;
        twai_onchip_node_config_t config = {};
        config.io_cfg.tx = CAN_TX;
        config.io_cfg.rx = CAN_RX;
        config.io_cfg.quanta_clk_out = GPIO_NUM_NC;
        config.io_cfg.bus_off_indicator = GPIO_NUM_NC;
        config.bit_timing.bitrate = bits_per_s;
        config.fail_retry_cnt = 1;  // never keep an old move for a driver that comes back later
        config.tx_queue_depth = PLACES;
        twai_event_callbacks_t callbacks = {};
        callbacks.on_tx_done = on_sent;
        callbacks.on_rx_done = on_received;
        callbacks.on_state_change = on_state;
        return twai_new_node_onchip(&config, &node_) == ESP_OK &&
               twai_node_register_event_callbacks(node_, &callbacks, this) == ESP_OK &&
               twai_node_enable(node_) == ESP_OK;
    }

    bool next_message(mks::Frame& frame, TickType_t wait) {
        return xQueueReceive(received_, &frame, wait) == pdTRUE;
    }

    void recover_bus() {
        if (bus_off_) {
            bus_off_ = false;
            twai_node_recover(node_);
        }
    }

    // ---- The rest ----

    void save(const Calibration& calibration) override {
        nvs_handle_t store;
        bool saved = nvs_open("joint", NVS_READWRITE, &store) == ESP_OK;
        if (saved) {
            saved = nvs_set_u32(store, "version", SAVED_VERSION) == ESP_OK &&
                    nvs_set_blob(store, "calibration", &calibration, sizeof calibration) == ESP_OK &&
                    nvs_commit(store) == ESP_OK;
            nvs_close(store);
        }
        say(saved ? "note calibration saved" : "note calibration NOT saved, so it is lost at the next start");
    }

    static Calibration load() {
        Calibration calibration;
        nvs_handle_t store;
        if (nvs_open("joint", NVS_READONLY, &store) != ESP_OK) return calibration;
        uint32_t version = 0;
        size_t size = sizeof calibration;
        const bool good = nvs_get_u32(store, "version", &version) == ESP_OK && version == SAVED_VERSION &&
                          nvs_get_blob(store, "calibration", &calibration, &size) == ESP_OK &&
                          size == sizeof calibration;
        nvs_close(store);
        return good ? calibration : Calibration{};
    }

    void say(const char* text) override {  // never waits: a line is dropped if nobody reads
        char line[330];
        const int length = snprintf(line, sizeof line, "%s\n", text);
        if (length > 0) usb_serial_jtag_write_bytes(line, std::min(size_t(length), sizeof line - 1), 0);
    }

    void read_output() {
        if (sensor_wait_ > 0) {
            sensor_wait_--;
            return;
        }
        const uint8_t angle_register = 0x0C;
        uint8_t bytes[2];
        if (i2c_master_transmit_receive(sensor_, &angle_register, 1, bytes, 2, 2) == ESP_OK) {
            output_counts_ = ((bytes[0] & 0x0F) << 8) | bytes[1];
        } else {
            output_counts_ = -1;
            sensor_wait_ = SENSOR_RETRY;
        }
    }
    int output_counts() override { return output_counts_; }

    void hang() override {
        volatile bool stuck = true;  // volatile, or the compiler may remove the loop
        while (stuck) {}
    }

private:
    static constexpr int PLACES = 16;
    struct Place {
        volatile bool busy = false;
        twai_frame_t frame = {};
        uint8_t data[8] = {};
    };

    static bool IRAM_ATTR on_sent(twai_node_handle_t, const twai_tx_done_event_data_t* event, void* self) {
        for (Place& place : static_cast<EspBoard*>(self)->places_) {
            if (&place.frame == event->done_tx_frame) place.busy = false;
        }
        return false;
    }
    static bool IRAM_ATTR on_received(twai_node_handle_t node, const twai_rx_done_event_data_t*, void* self) {
        mks::Frame message;
        twai_frame_t frame = {};
        frame.buffer = message.data;
        frame.buffer_len = sizeof message.data;
        BaseType_t woken = pdFALSE;
        if (twai_node_receive_from_isr(node, &frame) == ESP_OK && !frame.header.ide && !frame.header.rtr) {
            message.id = uint16_t(frame.header.id);
            message.length = uint8_t(std::min<unsigned>(frame.header.dlc, 8));
            xQueueSendFromISR(static_cast<EspBoard*>(self)->received_, &message, &woken);
        }
        return woken == pdTRUE;
    }
    static bool IRAM_ATTR on_state(twai_node_handle_t, const twai_state_change_event_data_t* event, void* self) {
        if (event->new_sta == TWAI_ERROR_BUS_OFF) static_cast<EspBoard*>(self)->bus_off_ = true;
        return false;
    }

    twai_node_handle_t node_ = nullptr;
    QueueHandle_t received_ = nullptr;
    Place places_[PLACES];
    int next_ = 0;
    volatile bool bus_off_ = false;
    i2c_master_bus_handle_t i2c_ = nullptr;
    i2c_master_dev_handle_t sensor_ = nullptr;
    int output_counts_ = -1;
    int sensor_wait_ = 0;
};

static void run(void*) {
    static EspBoard board;
    static const JointConfig config;
    if (nvs_flash_init() != ESP_OK) {  // full or from another version. Only the calibration is in there
        nvs_flash_erase();
        nvs_flash_init();
    }
    const bool bus_works = board.begin();
    static Joint joint(config, board, EspBoard::load());
    static Console console(joint, board, config);
    if (!bus_works) joint.fail("the control board's CAN controller didn't start");
    // The driver has its own power, so after any other restart it may still be holding the arm
    if (esp_reset_reason() != ESP_RST_POWERON) joint.fail("the control board restarted. The motor may still hold");

    esp_task_wdt_config_t watchdog = {};
    watchdog.timeout_ms = WATCHDOG_MS;
    watchdog.trigger_panic = true;
    if (esp_task_wdt_reconfigure(&watchdog) != ESP_OK) ESP_ERROR_CHECK(esp_task_wdt_init(&watchdog));
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));

    int64_t next_us = esp_timer_get_time();
    while (true) {
        next_us += UPDATE_US;
        // Handle messages until the next update is due
        while (true) {
            const int64_t left_us = next_us - esp_timer_get_time();
            mks::Frame frame;
            const TickType_t wait = left_us > 1000 ? pdMS_TO_TICKS(left_us / 1000) : 0;
            if (board.next_message(frame, wait)) {
                console.show(frame);
                joint.receive(frame);
            } else if (left_us <= 1000) {
                if (left_us > 0) esp_rom_delay_us(uint32_t(left_us));
                break;
            }
        }
        if (esp_timer_get_time() - next_us > UPDATE_US) next_us = esp_timer_get_time();  // late: don't rush after it

        char typed[256];
        const int count = usb_serial_jtag_read_bytes(typed, sizeof typed, 0);
        for (int i = 0; i < count; i++) console.take(typed[i]);
        board.recover_bus();
        joint.update();
        board.read_output();
        console.update(uint32_t(esp_timer_get_time() / 1000));
        esp_task_wdt_reset();
    }
}

extern "C" void app_main() {
    xTaskCreatePinnedToCore(run, "joint", 8192, nullptr, configMAX_PRIORITIES - 2, nullptr, 1);
}
