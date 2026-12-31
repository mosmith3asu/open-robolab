idf_component_register(
    SRCS "main.cpp" "../core/joint.cpp" "../core/steps.cpp" "../core/console.cpp"
    INCLUDE_DIRS "../core"
    REQUIRES esp_driver_rmt esp_driver_gpio esp_driver_i2c esp_driver_usb_serial_jtag esp_adc nvs_flash esp_timer)
