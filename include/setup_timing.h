#ifndef _SETUP_TIMING_H_
#define _SETUP_TIMING_H_

#include <algorithm>
#include <cstdint>

// When the setup hotspot scans for networks, and when it closes by itself
// because a saved network is back: after a power cut the router often starts
// later than the device. Times are in microseconds, as in esp_timer.
class SetupTiming {
public:
    // on_request: the user asked for setup, most likely to change a network
    // that still works, so give them time before going back to it.
    void Start(int64_t now, bool on_request) {
        on_request_ = on_request;
        page_us_ = now;
        joined_us_ = scan_us_ = -kMinute;
        list_requested_ = false;
    }
    void PhoneJoined(int64_t now) { joined_us_ = now; }
    // The page asks for the list every few seconds while it is open.
    void ListRequested(int64_t now) {
        page_us_ = now;
        list_requested_ = true;
    }
    void NetworkSubmitted(int64_t now) {
        page_us_ = now;
        retries_ = 0;
    }

    // A scan takes the radio off the hotspot's channel for seconds. It must not
    // hit a phone that is joining or loading the page.
    bool ShouldScan(int64_t now) const {
        return list_requested_ || (now - scan_us_ >= kMinute && now - joined_us_ >= kMinute);
    }
    void Scanned(int64_t now) {
        scan_us_ = now;
        list_requested_ = false;
    }

    // Whether to leave setup for a saved network in range. A phone on the
    // hotspot does not count, only an open page: phones join by themselves
    // hotspots they know, above all while the home network is down.
    bool ShouldReconnect(int64_t now) const {
        return now - page_us_ >= Hold() && now - joined_us_ >= kMinute;
    }
    // Each attempt that fails, say because the password changed, gives the user
    // more time with the hotspot.
    void Reconnecting() { retries_ = std::min(retries_ + 1, 4); }
    void Connected() { retries_ = 0; }

private:
    static constexpr int64_t kMinute = 60 * 1000000LL;
    static constexpr int64_t kLongest = 10 * kMinute;

    int64_t Hold() const { return on_request_ ? kLongest : std::min(kMinute << retries_, kLongest); }

    bool on_request_ = false;
    bool list_requested_ = false;
    int retries_ = 0;
    int64_t page_us_ = 0;
    int64_t joined_us_ = 0;
    int64_t scan_us_ = 0;
};

#endif // _SETUP_TIMING_H_
