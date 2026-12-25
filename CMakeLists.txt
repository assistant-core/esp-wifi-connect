message("78/esp_wifi_connect: IDF_VERSION_MAJOR is ${IDF_VERSION_MAJOR}")

if(IDF_VERSION_MAJOR GREATER_EQUAL 6)
    # v6
    message("78/esp_wifi_connect: idf_component_register for v6 used")

    idf_component_register(
        SRCS
            "wifi_manager.cc"
            "wifi_configuration_ap.cc"
            "wifi_station.cc"
            "ssid_manager.cc"
            "dns_server.cc"
            "wifi_config_group.cc"
        INCLUDE_DIRS
            "include"
        REQUIRES "esp_timer" "esp_http_server" "esp_wifi" "nvs_flash"
        PRIV_REQUIRES lwip
    )
else()
    # v5
    message("78/esp_wifi_connect: idf_component_register for v5 used")

    idf_component_register(
        SRCS
            "wifi_manager.cc"
            "wifi_configuration_ap.cc"
            "wifi_station.cc"
            "ssid_manager.cc"
            "dns_server.cc"
            "wifi_config_group.cc"
        INCLUDE_DIRS
            "include"
        REQUIRES "esp_timer" "esp_http_server" "esp_wifi" "nvs_flash" "json"
        PRIV_REQUIRES lwip
    )
endif()

target_compile_features(${COMPONENT_LIB} PUBLIC cxx_std_20)

# The pages go into the firmware compressed, a quarter of their size.
idf_build_get_property(python PYTHON)
foreach(page wifi_configuration.html wifi_configuration_done.html wifi_config_group.js)
    set(source "${CMAKE_CURRENT_SOURCE_DIR}/assets/${page}")
    set(compressed "${CMAKE_CURRENT_BINARY_DIR}/${page}.gz")
    set(compress "${CMAKE_CURRENT_SOURCE_DIR}/tools/compress.py")
    add_custom_command(OUTPUT "${compressed}"
        COMMAND ${python} "${compress}" "${source}" "${compressed}"
        DEPENDS "${source}" "${compress}"
        VERBATIM)
    target_add_binary_data(${COMPONENT_LIB} "${compressed}" BINARY)
endforeach()
