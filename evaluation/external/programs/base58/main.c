/*
 * EVAL-02 external program: Bitcoin libbase58 `b58enc`.
 *
 * Upstream: https://github.com/bitcoin/libbase58
 * Commit:   b1dd03fa8d1be4be076bb6152325c6b5cf64f678
 * File:     base58.c
 * License:  MIT (Copyright (c) 2014 Luke Dashjr), see
 *           evaluation/external/licenses/libbase58-COPYING
 *
 * Adaptation: only the `b58enc` function (renamed `kernel` with
 * __attribute__((noinline))) and a stdin/stdout `main` wrapper are copied
 * into this single translation unit. The base58 conversion loop is unchanged.
 */
#include <inttypes.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static const char b58digits_ordered[] =
    "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

__attribute__((noinline))
bool kernel(char *b58, size_t *b58sz, const void *data, size_t binsz)
{
    const uint8_t *bin = data;
    int carry;
    size_t i, j, high, zcount = 0;
    size_t size;

    while (zcount < binsz && !bin[zcount])
        ++zcount;

    size = (binsz - zcount) * 138 / 100 + 1;
    uint8_t buf[size];
    memset(buf, 0, size);

    for (i = zcount, high = size - 1; i < binsz; ++i, high = j) {
        for (carry = bin[i], j = size - 1; (j > high) || carry; --j) {
            carry += 256 * buf[j];
            buf[j] = carry % 58;
            carry /= 58;
            if (!j) {
                break;
            }
        }
    }

    for (j = 0; j < size && !buf[j]; ++j);

    if (*b58sz <= zcount + size - j) {
        *b58sz = zcount + size - j + 1;
        return false;
    }

    if (zcount)
        memset(b58, '1', zcount);
    for (i = zcount; j < size; ++i, ++j)
        b58[i] = b58digits_ordered[buf[j]];
    b58[i] = '\0';
    *b58sz = i + 1;

    return true;
}

int main(void)
{
    unsigned int count;
    uint32_t values[64] = {0};
    char encoded[512];

    if (scanf("%u", &count) != 1 || count > 64) {
        return 2;
    }
    for (unsigned int i = 0; i < count; ++i) {
        if (scanf("%" SCNu32, &values[i]) != 1) {
            return 2;
        }
    }

    size_t encoded_size = sizeof(encoded);
    if (!kernel(encoded, &encoded_size, values, (size_t)count * sizeof(values[0]))) {
        return 3;
    }
    printf("%s\n", encoded);
    return 0;
}
