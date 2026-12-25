"""Check when the setup hotspot scans and closes, the network lists and the compressed pages."""

import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]

TIMING = r'''
#include "setup_timing.h"
#include <cstdio>
#include <cstdlib>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

int main() {
    const int64_t s = 1000000, boot = 5 * s;

    // The router starts after the device: a minute with the hotspot, then back.
    SetupTiming t;
    t.Start(boot, false);
    CHECK(!t.ShouldReconnect(boot + 59 * s) && t.ShouldReconnect(boot + 60 * s));

    // Every attempt that fails doubles the time, to ten minutes at most.
    for (int minutes : {2, 4, 8, 10, 10}) {
        t.Reconnecting();
        t.Start(boot, false);
        CHECK(!t.ShouldReconnect(boot + minutes * 60 * s - 1) && t.ShouldReconnect(boot + minutes * 60 * s));
    }
    t.Connected();
    t.Start(boot, false);
    CHECK(t.ShouldReconnect(boot + 60 * s));

    // The user asked for setup while the network works.
    t.Start(boot, true);
    CHECK(!t.ShouldReconnect(boot + 599 * s) && t.ShouldReconnect(boot + 600 * s));

    // An open page keeps the hotspot. A phone that only joined delays it.
    t.Start(boot, false);
    t.ListRequested(boot + 50 * s);
    CHECK(!t.ShouldReconnect(boot + 109 * s) && t.ShouldReconnect(boot + 110 * s));
    t.PhoneJoined(boot + 100 * s);
    CHECK(!t.ShouldReconnect(boot + 159 * s) && t.ShouldReconnect(boot + 160 * s));
    t.NetworkSubmitted(boot + 160 * s);
    CHECK(!t.ShouldReconnect(boot + 219 * s) && t.ShouldReconnect(boot + 220 * s));

    // Scans: once a minute, at once when the page wants the list, and not while
    // a phone is joining.
    t.Start(boot, false);
    t.Scanned(boot);
    CHECK(!t.ShouldScan(boot + 45 * s) && t.ShouldScan(boot + 60 * s));
    t.PhoneJoined(boot + 55 * s);
    CHECK(!t.ShouldScan(boot + 114 * s) && t.ShouldScan(boot + 115 * s));
    t.ListRequested(boot + 58 * s);
    CHECK(t.ShouldScan(boot + 60 * s));
    t.Scanned(boot + 60 * s);
    CHECK(!t.ShouldScan(boot + 75 * s) && t.ShouldScan(boot + 120 * s));
}
'''

LISTS = r'''
#include "network_list.h"
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

struct Record { uint8_t ssid[33]; int8_t rssi; int authmode; };
struct Item { std::string ssid; };

int main() {
    std::vector<Record> records;
    std::vector<Item> items;
    for (const char* name : {"Nhà \"Vector\"", "back\\slash", "tab\there", "\x01\x1f", "\xff\xfe", "", "</script>",
                             "\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\"\""}) {
        Record record{{}, -70, 3};
        std::strcpy(reinterpret_cast<char*>(record.ssid), name);
        records.push_back(record);
        items.push_back({name});
    }
    puts(ScanListJson(records, false).c_str());
    puts(SavedListJson(items).c_str());
    puts(ScanListJson(std::vector<Record>(), true).c_str());
    puts(SavedListJson(std::vector<Item>()).c_str());
}
'''


@unittest.skipUnless(shutil.which("c++"), "requires a host compiler")
class SetupTests(unittest.TestCase):
    def run_cpp(self, code, *extra):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "main.cc"
            source.write_text(code, encoding="utf-8")
            binary = Path(temp) / "check"
            subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                            "-I", str(ROOT / "include"), *extra, str(source), "-o", str(binary)], check=True)
            return subprocess.run([str(binary)], check=True, capture_output=True).stdout

    def test_timing(self):
        self.run_cpp(TIMING)

    def test_lists_take_any_network_name(self):
        cjson = Path(os.environ.get("CJSON_DIR", "/nonexistent"))
        if not (cjson / "cJSON.c").exists():
            self.skipTest("requires CJSON_DIR pointing to the cJSON source")
        with tempfile.TemporaryDirectory() as temp:
            library = Path(temp) / "cjson.o"
            subprocess.run(["cc", "-c", str(cjson / "cJSON.c"), "-o", str(library)], check=True)
            output = self.run_cpp(LISTS, "-I", str(cjson), str(library))
        # As a browser does: bytes that are not UTF-8 become a replacement character.
        scan, saved, no_scan, no_saved = map(json.loads, output.decode("utf-8", "replace").splitlines())
        names = ['Nhà "Vector"', "back\\slash", "tab\there", "\x01\x1f", "\ufffd\ufffd", "", "</script>", '"' * 32]
        self.assertEqual([ap["ssid"] for ap in scan["aps"]], names)
        self.assertEqual(scan["aps"][0], {"ssid": names[0], "rssi": -70, "authmode": 3})
        self.assertIs(scan["support_5g"], False)
        self.assertEqual(saved, names)
        self.assertEqual(no_scan, {"support_5g": True, "aps": []})
        self.assertEqual(no_saved, [])


class CompressTests(unittest.TestCase):
    def test_pages(self):
        with tempfile.TemporaryDirectory() as temp:
            for page in ("wifi_configuration.html", "wifi_configuration_done.html", "wifi_config_group.js"):
                source, target = ROOT / "assets" / page, Path(temp) / f"{page}.gz"
                subprocess.run([sys.executable, str(ROOT / "tools/compress.py"), str(source), str(target)], check=True)
                self.assertEqual(gzip.decompress(target.read_bytes()), source.read_bytes())
                self.assertLess(target.stat().st_size, source.stat().st_size // 2)


if __name__ == "__main__":
    unittest.main()
