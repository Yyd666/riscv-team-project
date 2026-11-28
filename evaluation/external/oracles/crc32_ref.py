"""Independent Python reference for the EVAL-02 CRC-32 program.

The bitwise implementation follows the CRC-32/ISO-HDLC definition
(polynomial 0xEDB88320, init 0xffffffff, xorout 0xffffffff); it does not call
zlib and does not execute the C program.
"""
import sys

POLY = 0xEDB88320


def crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ POLY if crc & 1 else crc >> 1
    return crc ^ 0xFFFFFFFF


def expected(stdin: bytes) -> bytes:
    tokens = stdin.decode("ascii").split()
    count = int(tokens[0])
    values = [int(token) for token in tokens[1:1 + count]]
    data = b"".join(value.to_bytes(4, "little") for value in values)
    return (str(crc32(data)) + "\n").encode("ascii")


if __name__ == "__main__":
    sys.stdout.buffer.write(expected(sys.stdin.buffer.read()))
