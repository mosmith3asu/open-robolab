// Runs the joint firmware on a Seeed Studio XIAO ESP32-S3: step pulses, relay, switch, sensors, USB, watchdog.
#include <algorithm>
#include <atomic>
#include <cstdio>

#include "console.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/rmt_encoder.h"
#include "driver/rmt_tx.h"
#include "driver/usb_serial_jtag.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"

// Wiring. The labels are printed on the board
static constexpr gpio_num_t STEP = GPIO_NUM_1;         // D0
static constexpr gpio_num_t DIRECTION = GPIO_NUM_2;    // D1
static constexpr gpio_num_t NOT_ENABLE = GPIO_NUM_4;   // D3, low switches the driver on. 10 kOhm to 3.3 V
static constexpr gpio_num_t I2C_SDA = GPIO_NUM_5;      // D4
static constexpr gpio_num_t I2C_SCL = GPIO_NUM_6;      // D5
static constexpr gpio_num_t HOME_SWITCH = GPIO_NUM_7;  // D8, to ground when pressed
static constexpr adc_channel_t SUPPLY = ADC_CHANNEL_7;  // D9, GPIO 8, behind the divider
static constexpr gpio_num_t RELAY = GPIO_NUM_9;        // D10, low shorts the windings. 10 kOhm to ground

static constexpr uint32_t WATCHDOG_MS = 500;  // saving the calibration can take part of this
static constexpr uint32_t SAVED_VERSION = 2;  // change it when Calibration changes
static constexpr int SENSOR_TRIES = 40;       // updates without an answer before asking less often
static constexpr int SENSOR_RETRY = 200;      // updates between two questions then

// Sends the pulses of each update as one block of exactly 5 ms. The blocks follow each other without a gap,
// timed by the chip, so a late update of the program doesn't disturb the motor as long as one is waiting. If
// the program stops, so do the pulses, and the motor holds.
class PulseTrain {
public:
    void begin() {
        rmt_tx_channel_config_t channel = {};
        channel.gpio_num = STEP;
        channel.clk_src = RMT_CLK_SRC_DEFAULT;
        channel.resolution_hz = 1000000;  // 1 us
        channel.mem_block_symbols = SOC_RMT_MEM_WORDS_PER_CHANNEL;
        channel.trans_queue_depth = BLOCKS;
        ESP_ERROR_CHECK(rmt_new_tx_channel(&channel, &channel_));
        rmt_copy_encoder_config_t copy = {};
        ESP_ERROR_CHECK(rmt_new_copy_encoder(&copy, &encoder_));
        rmt_tx_event_callbacks_t callbacks = {};
        callbacks.on_trans_done = on_sent;
        ESP_ERROR_CHECK(rmt_tx_register_event_callbacks(channel_, &callbacks, this));
        ESP_ERROR_CHECK(rmt_enable(channel_));
    }

    int waiting() const { return int(sent_ - done_.load()); }

    bool send(const Steps& steps) {
        if (waiting() == 0) {  // stay one block ahead, so that a late update leaves no gap
            static Steps none;  // too large for the stack
            none.count = 0;
            none.direction = steps.count ? last_direction_ : steps.direction;
            if (!queue(none)) return false;
        }
        last_direction_ = steps.direction;
        return queue(steps);
    }

private:
    bool queue(const Steps& steps) {
        const uint32_t number = sent_;
        Block& block = blocks_[number % BLOCKS];
        block.level = steps.direction > 0;
        size_t length = 0;
        uint32_t at_us = 0;
        for (int i = 0; i < steps.count; i++) {
            block.symbols[length++] = symbol(steps.start_us[i] - at_us, 0, PULSE_US, 1);
            at_us = steps.start_us[i] + PULSE_US;
        }
        const uint32_t rest = UPDATE_US - at_us;  // at least 10 us
        block.symbols[length++] = symbol(rest / 2, 0, rest - rest / 2, 0);
        rmt_transmit_config_t config = {};
        config.flags.queue_nonblocking = 1;
        sent_ = number + 1;
        if (rmt_transmit(channel_, encoder_, block.symbols, length * sizeof block.symbols[0], &config) != ESP_OK) {
            sent_ = number;
            return false;
        }
        // The direction pin changes when a block starts, which `on_sent` does. If nothing was before this one,
        // it has started already. Its first pulse after a change comes no sooner than TURN_AROUND_US
        if (done_.load() == number) gpio_set_level(DIRECTION, block.level);
        return true;
    }

    static constexpr int BLOCKS = 4;
    struct Block {
        int level = 1;
        rmt_symbol_word_t symbols[MOST_STEPS + 1];
    };
    static rmt_symbol_word_t symbol(uint32_t first_us, uint32_t first_level, uint32_t second_us, uint32_t second_level) {
        rmt_symbol_word_t word;
        word.duration0 = uint16_t(first_us);
        word.level0 = uint16_t(first_level);
        word.duration1 = uint16_t(second_us);
        word.level1 = uint16_t(second_level);
        return word;
    }
    static bool on_sent(rmt_channel_handle_t, const rmt_tx_done_event_data_t*, void* self);

    rmt_channel_handle_t channel_ = nullptr;
    rmt_encoder_handle_t encoder_ = nullptr;
    Block blocks_[BLOCKS];
    int last_direction_ = 1;
    volatile uint32_t sent_ = 0;
    std::atomic<uint32_t> done_{0};
};

// Defined outside the class, or the compiler can't place it in the internal memory
bool IRAM_ATTR PulseTrain::on_sent(rmt_channel_handle_t, const rmt_tx_done_event_data_t*, void* self) {
    PulseTrain& train = *static_cast<PulseTrain*>(self);
    const uint32_t now = train.done_.load() + 1;
    train.done_.store(now);
    if (now != train.sent_) gpio_set_level(DIRECTION, train.blocks_[now % BLOCKS].level);
    return false;
}

class EspBoard : public Board {
public:
    void begin_outputs() {  // first of all, so that the pins are in a safe state
        gpio_set_level(NOT_ENABLE, 1);
        gpio_set_level(RELAY, 0);
        gpio_config_t outputs = {};
        outputs.pin_bit_mask = 1ULL << NOT_ENABLE | 1ULL << RELAY | 1ULL << DIRECTION;
        outputs.mode = GPIO_MODE_OUTPUT;
        ESP_ERROR_CHECK(gpio_config(&outputs));
        gpio_config_t input = {};
        input.pin_bit_mask = 1ULL << HOME_SWITCH;
        input.mode = GPIO_MODE_INPUT;
        input.pull_up_en = GPIO_PULLUP_ENABLE;
        ESP_ERROR_CHECK(gpio_config(&input));
    }

    void begin() {
        pulses_.begin();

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

        adc_oneshot_unit_init_cfg_t unit = {};
        unit.unit_id = ADC_UNIT_1;
        ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &adc_));
        adc_oneshot_chan_cfg_t channel = {};
        channel.atten = ADC_ATTEN_DB_12;
        channel.bitwidth = ADC_BITWIDTH_DEFAULT;
        ESP_ERROR_CHECK(adc_oneshot_config_channel(adc_, SUPPLY, &channel));
        adc_cali_curve_fitting_config_t curve = {};
        curve.unit_id = ADC_UNIT_1;
        curve.chan = SUPPLY;
        curve.atten = ADC_ATTEN_DB_12;
        curve.bitwidth = ADC_BITWIDTH_DEFAULT;
        if (adc_cali_create_scheme_curve_fitting(&curve, &adc_scale_) != ESP_OK) adc_scale_ = nullptr;
    }

    // ---- Motor ----

    void enable_driver(bool on) override { gpio_set_level(NOT_ENABLE, !on); }
    void free_windings(bool on) override { gpio_set_level(RELAY, on); }
    void step(const Steps& steps) override {
        if (!pulses_.send(steps)) say("note pulses lost. Home again");  // `ready` keeps this from happening
    }
    bool ready() const { return pulses_.waiting() < 3; }  // room for the pulses of one more update

    // ---- Readings ----

    Readings read(const JointConfig& config) {
        Readings readings;
        readings.switch_pressed = gpio_get_level(HOME_SWITCH) == 0;
        readings.output_counts = read_output();
        int raw = 0, millivolts = 0;
        if (adc_scale_ && adc_oneshot_read(adc_, SUPPLY, &raw) == ESP_OK &&
            adc_cali_raw_to_voltage(adc_scale_, raw, &millivolts) == ESP_OK) {
            readings.supply_v = float(millivolts) / 1000 * config.supply_divider;
        }
        return readings;  // without a voltage, the motor can't be switched on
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

    void hang() override {
        volatile bool stuck = true;  // volatile, or the compiler may remove the loop
        while (stuck) {}
    }

private:
    int read_output() {
        if (sensor_wait_ > 0) {
            sensor_wait_--;
            return -1;
        }
        const uint8_t angle_register = 0x0C;
        uint8_t bytes[2];
        if (i2c_master_transmit_receive(sensor_, &angle_register, 1, bytes, 2, 2) == ESP_OK) {
            sensor_missed_ = 0;
            return ((bytes[0] & 0x0F) << 8) | bytes[1];
        }
        if (++sensor_missed_ >= SENSOR_TRIES) sensor_wait_ = SENSOR_RETRY;
        return -1;
    }

    PulseTrain pulses_;
    i2c_master_bus_handle_t i2c_ = nullptr;
    i2c_master_dev_handle_t sensor_ = nullptr;
    int sensor_missed_ = 0;
    int sensor_wait_ = 0;
    adc_oneshot_unit_handle_t adc_ = nullptr;
    adc_cali_handle_t adc_scale_ = nullptr;
};

static void run(void*) {
    static EspBoard board;
    static const JointConfig config;
    board.begin_outputs();
    if (nvs_flash_init() != ESP_OK) {  // full or from another version. Only the calibration is in there
        nvs_flash_erase();
        nvs_flash_init();
    }
    board.begin();
    static Joint joint(config, board, EspBoard::load());
    static Console console(joint, board, config);
    if (esp_reset_reason() == ESP_RST_TASK_WDT) board.say("note the watchdog restarted the board");

    esp_task_wdt_config_t watchdog = {};
    watchdog.timeout_ms = WATCHDOG_MS;
    watchdog.trigger_panic = true;
    if (esp_task_wdt_reconfigure(&watchdog) != ESP_OK) ESP_ERROR_CHECK(esp_task_wdt_init(&watchdog));
    ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));

    int64_t next_us = esp_timer_get_time();
    while (true) {
        next_us += UPDATE_US;
        const int64_t left_us = next_us - esp_timer_get_time();
        if (left_us > 1000) vTaskDelay(pdMS_TO_TICKS(left_us / 1000));
        const int64_t rest_us = next_us - esp_timer_get_time();
        if (rest_us > 0) esp_rom_delay_us(uint32_t(rest_us));
        // Up to two updates late are made up for at once, to keep pulses waiting. After a longer pause, go on from now
        if (rest_us < -int64_t(3 * UPDATE_US)) next_us = esp_timer_get_time();
        esp_task_wdt_reset();
        if (!board.ready()) continue;  // the pulses are ahead of the program, so leave out one update

        char typed[256];
        const int count = usb_serial_jtag_read_bytes(typed, sizeof typed, 0);
        for (int i = 0; i < count; i++) console.take(typed[i]);
        joint.update(board.read(config));
        console.update(uint32_t(esp_timer_get_time() / 1000));
    }
}

extern "C" void app_main() {
    xTaskCreatePinnedToCore(run, "joint", 8192, nullptr, configMAX_PRIORITIES - 2, nullptr, 1);
}
