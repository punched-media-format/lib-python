"""The public object for a file's contents, and functions on files."""

import os
import warnings
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import BinaryIO, Self

from . import _format, _metadata
from ._frames import MAX_BITS_PER_FRAME, as_int
from ._issues import InvalidFileError, Issue, PMFWarning, Report
from ._metadata import Metadata

MAX_COLUMNS_PER_CARD = 0xFFFF


@dataclass(frozen=True, init=False, repr=False)
class PunchedMedia:
    """The contents of one file: a roll of continuous media, or a deck of cards.

    Instances are immutable and checked when built, so any instance can be written.
    Use `dataclasses.replace` to make a changed copy.
    """

    bits_per_frame: int
    """Positions in every frame, from 1 to 65535."""

    columns_per_card: int
    """Frames in every card, from 1 to 65535, or 0 for continuous media."""

    frames: tuple[int, ...]
    """Every frame in order, across all cards. Position ``p`` is bit ``p - 1``."""

    metadata: Metadata
    """Entries describing the media and its capture."""

    def __init__(
        self,
        *,
        bits_per_frame: int,
        frames: Iterable[int] = (),
        columns_per_card: int = 0,
        metadata: Metadata | Mapping[str, str] | Iterable[tuple[str, str]] = (),
    ) -> None:
        """Build media from integer frames; see `from_positions` to make them from holes.

        Raise ValueError if the result could not be stored in a valid file.
        """
        bits = as_int(bits_per_frame, "bits_per_frame")
        if not 1 <= bits <= MAX_BITS_PER_FRAME:
            raise ValueError(f"bits_per_frame must be from 1 to {MAX_BITS_PER_FRAME}")
        columns = as_int(columns_per_card, "columns_per_card")
        if not 0 <= columns <= MAX_COLUMNS_PER_CARD:
            raise ValueError(f"columns_per_card must be from 0 to {MAX_COLUMNS_PER_CARD}")
        checked = tuple(as_int(frame, "frame") for frame in frames)
        for number, frame in enumerate(checked, 1):
            if frame < 0 or frame.bit_length() > bits:
                # The value is left out: Python cannot print very large integers.
                raise ValueError(f"frame {number} is negative or has more than {bits} bits")
        if columns and len(checked) % columns:
            raise ValueError(f"number of frames ({len(checked)}) must be a multiple of "
                             f"columns_per_card ({columns})")
        entries = metadata if isinstance(metadata, Metadata) else Metadata(metadata)
        if len(_metadata.encode(entries)) > _format.MAX_METADATA_SIZE:
            raise ValueError("metadata is too large to store")
        object.__setattr__(self, "bits_per_frame", bits)
        object.__setattr__(self, "columns_per_card", columns)
        object.__setattr__(self, "frames", checked)
        object.__setattr__(self, "metadata", entries)

    @classmethod
    def from_cards(
        cls,
        *,
        bits_per_frame: int,
        cards: Iterable[Iterable[int]],
        columns_per_card: int | None = None,
        metadata: Metadata | Mapping[str, str] | Iterable[tuple[str, str]] = (),
    ) -> Self:
        """Build a deck from cards, each given as its frames from left to right.

        Every card must have the same number of columns. `columns_per_card` is only
        needed for an empty deck.
        """
        deck = [tuple(card) for card in cards]
        if columns_per_card is None:
            if not deck:
                raise ValueError("columns_per_card is required for a deck with no cards")
            columns_per_card = len(deck[0])
        if columns_per_card == 0:
            raise ValueError("cards must have at least one column")
        for number, card in enumerate(deck, 1):
            if len(card) != columns_per_card:
                raise ValueError(f"card {number} has {len(card)} columns, "
                                 f"not {columns_per_card}")
        return cls(bits_per_frame=bits_per_frame, columns_per_card=columns_per_card,
                   frames=(frame for card in deck for frame in card), metadata=metadata)

    @cached_property
    def cards(self) -> tuple[tuple[int, ...], ...]:
        """The frames of each card. Raise ValueError for continuous media."""
        columns = self.columns_per_card
        if not columns:
            raise ValueError("continuous media has no cards; use frames")
        return tuple(self.frames[start:start + columns]
                     for start in range(0, len(self.frames), columns))

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> Self:
        """Read the bytes of a whole file.

        Raise InvalidFileError if they are invalid. Issue PMFWarning for lesser problems.
        """
        return cls._decode(memoryview(data).tobytes(), stacklevel=3)

    def to_bytes(self) -> bytes:
        """Return the bytes of a file. Issue PMFWarning for metadata of the wrong type."""
        return self._encode(stacklevel=3)

    def write(self, target: str | os.PathLike[str] | BinaryIO) -> None:
        """Write a file to a path, replacing any existing file, or to a binary file object.

        Issue PMFWarning for metadata of the wrong type.
        """
        if not hasattr(target, "write"):
            _check_path(target)
        data = self._encode(stacklevel=3)
        if isinstance(target, (str, os.PathLike)):
            with open(target, "wb") as file:
                file.write(data)
            return
        written = target.write(data)
        if written is not None and written != len(data):
            raise OSError(f"only {written} of {len(data)} bytes were written")

    def __repr__(self) -> str:
        entries = _count(len(self.metadata), "metadata entry", "metadata entries")
        if self.columns_per_card:
            cards = _count(len(self.frames) // self.columns_per_card, "card")
            columns = _count(self.columns_per_card, "column")
            bits = _count(self.bits_per_frame, "bit")
            return f"<PunchedMedia: {cards} of {columns}, {bits} per frame, {entries}>"
        frames, bits = _count(len(self.frames), "frame"), _count(self.bits_per_frame, "bit")
        return f"<PunchedMedia: {frames} of {bits}, {entries}>"

    @classmethod
    def _decode(cls, data: bytes, stacklevel: int) -> Self:
        contents, errors, found = _format.decode(data)
        if contents is None:
            raise InvalidFileError(errors)
        _warn(found, stacklevel + 1)
        return cls(**contents._asdict())

    def _encode(self, stacklevel: int) -> bytes:
        _warn(_metadata.find_warnings(self.metadata), stacklevel + 1)
        return _format.encode(_format.Contents(
            self.bits_per_frame, self.columns_per_card, self.frames, self.metadata))


def read(source: str | os.PathLike[str] | BinaryIO) -> PunchedMedia:
    """Read a file from a path or a binary file object.

    Raise InvalidFileError if it is invalid, or OSError if it cannot be opened. Issue
    PMFWarning for problems that do not make it invalid.
    """
    return PunchedMedia._decode(_load(source), stacklevel=3)


def validate(source: str | os.PathLike[str] | BinaryIO) -> Report:
    """Check a file from a path or a binary file object, and report what is wrong.

    An invalid file is reported, not raised. Raise OSError if it cannot be opened.
    """
    _, errors, found = _format.decode(_load(source))
    return Report(tuple(errors), tuple(found))


def _load(source: str | os.PathLike[str] | BinaryIO) -> bytes:
    if not hasattr(source, "read"):
        _check_path(source)
    if isinstance(source, (str, os.PathLike)):
        with open(source, "rb") as file:
            return file.read()
    data = source.read()
    if not isinstance(data, bytes):
        raise TypeError("file object must be opened in binary mode")
    return data


def _check_path(path: object) -> None:
    """Refuse bytes, which are likely to be file contents, and integer descriptors."""
    if not isinstance(path, (str, os.PathLike)):
        raise TypeError("expected a path or a binary file object, not "
                        f"{type(path).__name__}; for bytes, use PunchedMedia.from_bytes")


def _warn(issues: Iterable[Issue], stacklevel: int) -> None:
    for issue in issues:
        warnings.warn(issue.message, PMFWarning, stacklevel=stacklevel)


def _count(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"
