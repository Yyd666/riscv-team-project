"""Independent Python reference for the EVAL-02 base58 program.

This file is registered and hashed by evaluation/external/corpus.json. It is
not used by the C runner; backend/tests/test_external_registry.py recomputes
the expected stdout from the registered stdin and checks the frozen .out file.
"""
import sys

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def encode(data: bytes) -> str:
    number = int.from_bytes(data, "big") if data else 0
    digits = []
    while number:
        number, remainder = divmod(number, 58)
        digits.append(ALPHABET[remainder])
    leading = 0
    for byte in data:
        if byte:
            break
        leading += 1
    return "1" * leading + "".join(reversed(digits))


def expected(stdin: bytes) -> bytes:
    tokens = stdin.decode("ascii").split()
    count = int(tokens[0])
    values = [int(token) for token in tokens[1:1 + count]]
    data = b"".join(value.to_bytes(4, "little") for value in values)
    return (encode(data) + "\n").encode("ascii")


if __name__ == "__main__":
    sys.stdout.buffer.write(expected(sys.stdin.buffer.read()))
