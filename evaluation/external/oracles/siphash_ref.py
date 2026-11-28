"""Independent Python reference for the EVAL-02 SipHash-2-4 program.

Implements SipHash-2-4 directly from the specification. The fixed key and
32-bit little-endian input conversion are the EVAL-02 adapter contract.
"""
import sys

MASK = (1 << 64) - 1


def rotl(value: int, shift: int) -> int:
    return ((value << shift) | (value >> (64 - shift))) & MASK


def sipround(v0, v1, v2, v3):
    v0 = (v0 + v1) & MASK
    v1 = rotl(v1, 13) ^ v0
    v0 = rotl(v0, 32)
    v2 = (v2 + v3) & MASK
    v3 = rotl(v3, 16) ^ v2
    v0 = (v0 + v3) & MASK
    v3 = rotl(v3, 21) ^ v0
    v2 = (v2 + v1) & MASK
    v1 = rotl(v1, 17) ^ v2
    v2 = rotl(v2, 32)
    return v0, v1, v2, v3


def siphash24(data: bytes, key: bytes) -> bytes:
    k0 = int.from_bytes(key[0:8], "little")
    k1 = int.from_bytes(key[8:16], "little")
    v0 = 0x736F6D6570736575 ^ k0
    v1 = 0x646F72616E646F6D ^ k1
    v2 = 0x6C7967656E657261 ^ k0
    v3 = 0x7465646279746573 ^ k1
    length = len(data)
    end = length - length % 8
    for offset in range(0, end, 8):
        message = int.from_bytes(data[offset:offset + 8], "little")
        v3 ^= message
        for _ in range(2):
            v0, v1, v2, v3 = sipround(v0, v1, v2, v3)
        v0 ^= message
    tail = (length & 0xFF) << 56
    for index, byte in enumerate(data[end:]):
        tail |= byte << (8 * index)
    v3 ^= tail
    for _ in range(2):
        v0, v1, v2, v3 = sipround(v0, v1, v2, v3)
    v0 ^= tail
    v2 ^= 0xFF
    for _ in range(4):
        v0, v1, v2, v3 = sipround(v0, v1, v2, v3)
    return ((v0 ^ v1 ^ v2 ^ v3) & MASK).to_bytes(8, "little")


def expected(stdin: bytes) -> bytes:
    tokens = stdin.decode("ascii").split()
    count = int(tokens[0])
    values = [int(token) for token in tokens[1:1 + count]]
    data = b"".join(value.to_bytes(4, "little") for value in values)
    key = bytes(range(16))
    return (siphash24(data, key).hex() + "\n").encode("ascii")


if __name__ == "__main__":
    sys.stdout.buffer.write(expected(sys.stdin.buffer.read()))
