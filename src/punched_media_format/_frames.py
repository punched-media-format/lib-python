"""Conversion between frames, held as integers, and hole positions."""

import operator
from collections.abc import Iterable
from typing import SupportsIndex

MAX_BITS_PER_FRAME = 0xFFFF


def as_int(value: SupportsIndex, name: str) -> int:
    """Return an integer, including a NumPy one, as an int.

    A bool is refused, as it suggests that single positions were given as frames.
    """
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer, not bool")
    try:
        return operator.index(value)
    except TypeError:
        raise TypeError(f"{name} must be an integer, not {type(value).__name__}") from None


def to_positions(frame: int) -> tuple[int, ...]:
    """Return the punched positions of a frame in ascending order, counting from 1.

    >>> to_positions(0x009)
    (1, 4)
    """
    frame = as_int(frame, "frame")
    if frame < 0:
        raise ValueError("frame must not be negative")
    # Shifting out one bit at a time would take quadratic time on wide frames.
    return tuple(i for i, bit in enumerate(reversed(f"{frame:b}"), 1) if bit == "1")


def from_positions(positions: Iterable[int]) -> int:
    """Return the frame with holes at these positions, counting from 1.

    The order of the positions does not matter, and nor do repeats.

    >>> hex(from_positions([1, 4]))
    '0x9'
    """
    bits = bytearray()
    for value in positions:
        position = as_int(value, "position")
        if not 1 <= position <= MAX_BITS_PER_FRAME:
            raise ValueError(f"position must be from 1 to {MAX_BITS_PER_FRAME}")
        byte, bit = divmod(position - 1, 8)
        if byte >= len(bits):
            bits.extend(bytes(byte + 1 - len(bits)))
        bits[byte] |= 1 << bit
    return int.from_bytes(bits, "little")
