#ifndef _NETWORK_LIST_H_
#define _NETWORK_LIST_H_

#include <memory>
#include <string>

#include <cJSON.h>

// A network can have any name, quotes and backslashes included.
inline std::string JsonString(const char* text) {
    std::unique_ptr<cJSON, decltype(&cJSON_Delete)> item(cJSON_CreateStringReference(text), cJSON_Delete);
    std::unique_ptr<char, decltype(&cJSON_free)> json(cJSON_PrintUnformatted(item.get()), cJSON_free);
    return json ? json.get() : "\"\"";
}

// The networks in range, for the setup page. Records are wifi_ap_record_t.
template <typename Records>
std::string ScanListJson(const Records& records, bool support_5g) {
    std::string json = std::string("{\"support_5g\":") + (support_5g ? "true" : "false") + ",\"aps\":[";
    bool first = true;
    for (const auto& record : records) {
        json += first ? "" : ",";
        json += "{\"ssid\":" + JsonString(reinterpret_cast<const char*>(record.ssid)) +
                ",\"rssi\":" + std::to_string(record.rssi) +
                ",\"authmode\":" + std::to_string(static_cast<int>(record.authmode)) + "}";
        first = false;
    }
    return json + "]}";
}

// The names of the saved networks, in order.
template <typename Items>
std::string SavedListJson(const Items& items) {
    std::string json = "[";
    for (const auto& item : items) {
        json += json.size() > 1 ? "," : "";
        json += JsonString(item.ssid.c_str());
    }
    return json + "]";
}

#endif // _NETWORK_LIST_H_
