"""Metadata entries and their encoding: section 5 of the specification."""

import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from datetime import datetime
from typing import overload

from ._issues import Issue

_KEY = re.compile(r"[a-z0-9-]+")
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_CONTROL_EXCEPT_LF = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")
_ESCAPED = re.compile(r"(?:[^\\]|\\\\|\\n)*")
_ESCAPE = re.compile(r"\\(.)")

_STRING_KEYS = frozenset(
    {"title", "medium", "identifier", "capture-device", "capture-software"})
_DATETIME_KEYS = frozenset({"capture-date"})
_RFC3339 = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:)([0-9]{2})(?:\.[0-9]+)?"
    r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", re.IGNORECASE | re.ASCII)


class Metadata(Sequence[tuple[str, str]]):
    """An immutable, ordered sequence of ``(key, value)`` entries.

    Keys may repeat. Values are plain text with real line breaks and backslashes:
    escaping is only done in the file. Every value is a `str`, including dates.
    """

    __slots__ = ("_entries",)
    _entries: tuple[tuple[str, str], ...]

    def __init__(self, entries: Mapping[str, str] | Iterable[tuple[str, str]] = ()) -> None:
        """Take entries as pairs or a mapping.

        Raise ValueError if a key or value could not be stored in a valid file.
        """
        pairs = entries.items() if isinstance(entries, Mapping) else entries
        self._entries = tuple(_check_entry(entry) for entry in pairs)

    def get(self, key: str, default: str | None = None) -> str | None:
        """Return the first value with this key, or the default."""
        return next((v for k, v in self._entries if k == key), default)

    def get_all(self, key: str) -> tuple[str, ...]:
        """Return every value with this key, in order."""
        return tuple(v for k, v in self._entries if k == key)

    @overload
    def __getitem__(self, index: int) -> tuple[str, str]: ...
    @overload
    def __getitem__(self, index: slice) -> tuple[tuple[str, str], ...]: ...
    def __getitem__(
        self, index: int | slice
    ) -> tuple[str, str] | tuple[tuple[str, str], ...]:
        return self._entries[index]

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self) -> Iterator[tuple[str, str]]:
        return iter(self._entries)

    def __eq__(self, other: object) -> bool:
        return self._entries == other._entries if isinstance(other, Metadata) else NotImplemented

    def __hash__(self) -> int:
        return hash(self._entries)

    def __repr__(self) -> str:
        return f"Metadata({list(self._entries)!r})"


def _check_entry(entry: object) -> tuple[str, str]:
    if not isinstance(entry, Sequence) or isinstance(entry, (str, bytes)) or len(entry) != 2:
        raise TypeError("each metadata entry must be a (key, value) pair")
    key, value = entry
    if not isinstance(key, str) or not isinstance(value, str):
        raise TypeError("metadata keys and values must be str")
    if not _KEY.fullmatch(key):
        raise ValueError(f"metadata key {key!r} must be one or more of a-z, 0-9 and '-'")
    if _CONTROL_EXCEPT_LF.search(value):
        raise ValueError(f"metadata value for {key!r} has a control character other than \\n")
    try:
        value.encode()
    except UnicodeEncodeError:
        raise ValueError(f"metadata value for {key!r} cannot be encoded as UTF-8") from None
    return key, value


def encode(metadata: Metadata) -> bytes:
    """Return the metadata section of a file."""
    return "".join(
        "{}: {}\n".format(key, value.replace("\\", "\\\\").replace("\n", "\\n"))
        for key, value in metadata
    ).encode()


def decode(raw: bytes) -> tuple[Metadata, list[Issue]]:
    """Parse a metadata section into its entries and any errors."""
    try:
        text = raw.decode()
    except UnicodeDecodeError as error:
        return Metadata(), [_bad(f"metadata is not UTF-8 at byte {error.start} of the section")]
    *lines, rest = text.split("\n")
    entries, errors = [], []
    for number, line in enumerate(lines, 1):
        key, separator, value = line.partition(": ")
        if not separator:
            errors.append(_bad(f"metadata line {number} is not of the form 'key: value'"))
        elif not _KEY.fullmatch(key):
            errors.append(_bad(f"metadata line {number} has a key with characters "
                               "other than a-z, 0-9 and '-', or no key"))
        elif _CONTROL.search(value):
            errors.append(_bad(f"metadata line {number} has a control character"))
        elif not _ESCAPED.fullmatch(value):
            errors.append(_bad(f"metadata line {number} has a backslash that is not "
                               "part of '\\\\' or '\\n'"))
        else:
            entries.append((key, _ESCAPE.sub(_unescape, value)))
    if rest:
        errors.append(_bad("metadata does not end with a line feed"))
    return Metadata(entries), errors


def find_warnings(metadata: Metadata) -> list[Issue]:
    """Check what does not affect validity: value types, and Unicode normalization."""
    found = []
    for key, value in metadata:
        if key in _STRING_KEYS and "\n" in value:
            found.append(Issue("wrong-type", f"metadata value for '{key}' has a line break"))
        elif key in _DATETIME_KEYS and not _is_rfc3339(value):
            found.append(Issue("wrong-type", f"metadata value for '{key}' is not an RFC 3339 "
                               "date and time with a UTC offset"))
        if not unicodedata.is_normalized("NFC", value):
            found.append(Issue("not-nfc", f"metadata value for '{key}' is not in Unicode "
                               "Normalization Form C"))
    return found


def _bad(message: str) -> Issue:
    return Issue("bad-metadata", message)


def _unescape(match: re.Match[str]) -> str:
    return "\n" if match[1] == "n" else "\\"


def _is_rfc3339(value: str) -> bool:
    match = _RFC3339.fullmatch(value)
    if not match:
        return False
    start, seconds = match.groups()
    if seconds == "60":  # RFC 3339 allows leap seconds; datetime does not.
        seconds = "59"
    try:
        datetime.fromisoformat(start.upper() + seconds)
    except ValueError:
        return False
    return True
