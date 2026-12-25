#ifndef _DNS_REPLY_H_
#define _DNS_REPLY_H_

#include <cstddef>
#include <cstdint>
#include <cstring>

// Turns the DNS query in `buffer` into its reply, in place: every name has the
// IPv4 address `ip`. Any other type, such as AAAA or HTTPS, gets an empty reply,
// so the phone goes on with IPv4 at once. Returns the length of the reply, or 0
// for a packet to ignore.
inline size_t MakeDnsReply(uint8_t* buffer, size_t length, size_t capacity, const uint8_t ip[4]) {
    constexpr size_t kHeader = 12;
    constexpr size_t kTypeAndClass = 4;
    // Not a plain query, or not exactly one question.
    if (length < kHeader || (buffer[2] & 0xF8) != 0 || buffer[4] != 0 || buffer[5] != 1) {
        return 0;
    }
    size_t end = kHeader;
    while (end < length && buffer[end] != 0) {
        if (buffer[end] > 63) {
            return 0;  // a compressed name: not in a question
        }
        end += buffer[end] + 1;
    }
    end += 1 + kTypeAndClass;
    if (end > length) {
        return 0;
    }
    const uint8_t* type = &buffer[end - kTypeAndClass];
    const bool wants_ipv4 = type[0] == 0 && type[1] == 1 && type[2] == 0 && type[3] == 1;

    // Kept 5 s: the phone must not take these answers to its next network.
    const uint8_t answer[] = {0xC0, kHeader, 0, 1,     0,     1,     0,    0,
                              0,    5,       0, 4,     ip[0], ip[1], ip[2], ip[3]};
    if (wants_ipv4 && end + sizeof(answer) > capacity) {
        return 0;
    }
    buffer[2] = 0x80 | (buffer[2] & 0x01);  // a reply; recursion desired as asked
    buffer[3] = 0x80;                       // recursion available, no error
    // One question and its answer. Extra records of the query, such as EDNS, are
    // cut off: the answer has to follow the question.
    memset(&buffer[6], 0, 6);
    if (!wants_ipv4) {
        return end;
    }
    buffer[7] = 1;
    memcpy(&buffer[end], answer, sizeof(answer));
    return end + sizeof(answer);
}

#endif // _DNS_REPLY_H_
