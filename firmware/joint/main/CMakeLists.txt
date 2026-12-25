idf_component_register(
    SRCS "main.cpp" "../core/joint.cpp" "../core/mks_driver.cpp" "../core/console.cpp"
    INCLUDE_DIRS "../core"
    REQUIRES esp_driver_twai esp_driver_i2c esp_driver_usb_serial_jtag nvs_flash esp_timer)
