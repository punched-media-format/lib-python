import struct
import zlib
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parent / "examples"


def build_file(reserved=0, bits=5, frames=0, meta=b"", data=b"", major=0, minor=1, columns=0):
    """Build a file from raw parts, valid or not, without using the library."""
    head = b"\x89PMF\r\n\x1a\n" + struct.pack(
        "<BBHHHQI", major, minor, reserved, bits, columns, frames, len(meta))
    crc = zlib.crc32(head + bytes(4) + meta + data)
    return head + struct.pack("<I", crc) + meta + data


@pytest.fixture
def build():
    return build_file


@pytest.fixture
def examples():
    return EXAMPLES
