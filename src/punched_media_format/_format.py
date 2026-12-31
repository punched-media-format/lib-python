"""The binary layout of a file: sections 3, 4, 6 and 8 of the specification."""

import struct
import zlib
from typing import NamedTuple

from . import _metadata
from ._issues import Issue
from ._metadata import Metadata

SIGNATURE = b"\x89PMF\r\n\x1a\n"
MAJOR_VERSION, MINOR_VERSION = 0, 1
MAX_METADATA_SIZE = 0xFFFFFFFF

_HEADER = struct.Struct("<8sBBHHHQII")
_CRC_OFFSET = 28


class Contents(NamedTuple):
    bits_per_frame: int
    columns_per_card: int
    frames: tuple[int, ...]
    metadata: Metadata


def bytes_per_frame(bits_per_frame: int) -> int:
    return (bits_per_frame + 7) // 8


def encode(contents: Contents) -> bytes:
    """Return the bytes of a file. The contents must already have been checked."""
    bits, columns, frames, entries = contents
    metadata = _metadata.encode(entries)
    size = bytes_per_frame(bits)
    data = b"".join(frame.to_bytes(size, "little") for frame in frames)
    header = _HEADER.pack(SIGNATURE, MAJOR_VERSION, MINOR_VERSION, 0, bits, columns,
                          len(frames), len(metadata), 0)
    crc = zlib.crc32(data, zlib.crc32(metadata, zlib.crc32(header)))
    return header[:_CRC_OFFSET] + struct.pack("<I", crc) + metadata + data


def decode(raw: bytes) -> tuple[Contents | None, list[Issue], list[Issue]]:
    """Return the contents, errors and warnings. There are contents only if no errors.

    This is the only place that decides whether a file is valid.
    """
    errors: list[Issue] = []

    def error(code: str, message: str) -> None:
        errors.append(Issue(code, message))

    # Without these, nothing says where the rest of the file is.
    if len(raw) < _HEADER.size:
        error("truncated-header",
              f"file is {len(raw)} bytes, which is shorter than the {_HEADER.size}-byte header")
        return None, errors, []
    signature, major, minor, reserved, bits, columns, count, metadata_size, crc = (
        _HEADER.unpack_from(raw))
    if signature != SIGNATURE:
        error("bad-signature", "file does not start with the PMF signature")
        return None, errors, []
    if major != MAJOR_VERSION:
        error("unsupported-version", f"format version {major}.{minor} is not supported; "
              f"only {MAJOR_VERSION}.x is")
        return None, errors, []

    if reserved:
        error("reserved-not-zero", "reserved field of the header is not 0")
    if columns and count % columns:
        error("partial-card", f"frame count of {count} is not a multiple of the "
              f"{columns} columns per card")
    if not bits:
        error("zero-bits-per-frame", "bits per frame is 0")
        return None, errors, []
    size = bytes_per_frame(bits)
    data_start = _HEADER.size + metadata_size
    expected = data_start + count * size
    if len(raw) != expected:
        error("wrong-size", f"file is {len(raw)} bytes, but its header describes {expected}")
        return None, errors, []

    # The sizes match the file from here on, so they are safe to loop over.
    view = memoryview(raw)
    actual = zlib.crc32(view[_HEADER.size:], zlib.crc32(raw[:_CRC_OFFSET] + bytes(4)))
    if actual != crc:
        error("crc-mismatch", f"CRC-32 is {actual:08x}, but the header gives {crc:08x}")
    metadata, metadata_errors = _metadata.decode(raw[_HEADER.size:data_start])
    errors += metadata_errors
    if bits % 8:
        limit = 1 << bits % 8
        high_bytes = raw[data_start + size - 1::size]
        if high_bytes and max(high_bytes) >= limit:
            first = next(i for i, byte in enumerate(high_bytes, 1) if byte >= limit)
            error("padding-not-zero", f"unused bits of frame {first} are not 0")
    warnings = _metadata.find_warnings(metadata)
    if errors:
        return None, errors, warnings

    frames = tuple(int.from_bytes(view[start:start + size], "little")
                   for start in range(data_start, expected, size))
    return Contents(bits, columns, frames, metadata), errors, warnings
