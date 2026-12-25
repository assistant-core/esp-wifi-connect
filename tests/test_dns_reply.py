"""Check the setup hotspot's DNS replies on the host."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]

MAIN = r'''
#include "dns_reply.h"
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
using Bytes = std::vector<uint8_t>;
const uint8_t kIp[4] = {4, 3, 2, 1};

Bytes Query(uint8_t type, bool edns = false) {
    Bytes q = {0xAB, 0xCD, 0x01, 0x20, 0, 1, 0, 0, 0, 0, 0, uint8_t(edns)};
    for (std::string label : {"captive", "apple", "com"}) {
        q.push_back(label.size());
        q.insert(q.end(), label.begin(), label.end());
    }
    q.insert(q.end(), {0, 0, type, 0, 1});
    if (edns) q.insert(q.end(), {0, 0, 41, 0x10, 0, 0, 0, 0, 0, 0, 0});
    return q;
}

// The exact capacity goes to the heap, so the sanitizer sees any step past it.
Bytes Reply(Bytes q, size_t capacity = 512) {
    const size_t length = q.size();
    q.resize(capacity);
    q.resize(MakeDnsReply(q.data(), length, capacity, kIp));
    return q;
}

int main() {
    const Bytes question = Query(1);
    const size_t end = question.size();
    for (bool edns : {false, true}) {
        const Bytes a = Reply(Query(1, edns));
        CHECK(a.size() == end + 16);
        CHECK((Bytes(a.begin(), a.begin() + 12) == Bytes{0xAB, 0xCD, 0x81, 0x80, 0, 1, 0, 1, 0, 0, 0, 0}));
        CHECK(Bytes(a.begin() + 12, a.begin() + end) == Bytes(question.begin() + 12, question.end()));
        CHECK((Bytes(a.begin() + end, a.end()) == Bytes{0xC0, 12, 0, 1, 0, 1, 0, 0, 0, 5, 0, 4, 4, 3, 2, 1}));
        for (uint8_t type : {28, 65, 16}) {  // AAAA, HTTPS, TXT: no such record, no error
            const Bytes none = Reply(Query(type, edns));
            CHECK(none.size() == end);
            CHECK((Bytes(none.begin(), none.begin() + 12) == Bytes{0xAB, 0xCD, 0x81, 0x80, 0, 1, 0, 0, 0, 0, 0, 0}));
        }
    }
    // Cut short anywhere, a query is ignored.
    for (size_t n = 0; n < end; n++) CHECK(Reply(Bytes(question.begin(), question.begin() + n)).empty());
    CHECK(Reply(question, end + 15).empty() && Reply(question, end + 16).size() == end + 16);
    Bytes q = question; q[2] |= 0x80; CHECK(Reply(q).empty());   // a reply
    q = question; q[2] |= 0x28; CHECK(Reply(q).empty());         // an update
    q = question; q[5] = 2; CHECK(Reply(q).empty());             // two questions
    q = question; q[12] = 0xC0; CHECK(Reply(q).empty());         // a pointer
    srand(1);
    for (int i = 0; i < 200000; i++) {
        Bytes r(rand() % 80);
        for (auto& b : r) b = rand() % 4 ? rand() % 8 : rand();
        if (r.size() > 5 && rand() % 2) { r[2] = 1; r[4] = 0; r[5] = 1; }
        const size_t n = r.size();
        Reply(r, n + rand() % 20);
    }
}
'''


@unittest.skipUnless(shutil.which("c++"), "requires a host C++ compiler")
class DnsReplyTests(unittest.TestCase):
    def test_replies(self):
        with tempfile.TemporaryDirectory() as temp:
            main = Path(temp) / "main.cc"
            main.write_text(MAIN, encoding="utf-8")
            binary = Path(temp) / "check"
            subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined",
                            "-I", str(ROOT / "include"), str(main), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    unittest.main()
