# API reference

Everything public is in `punched_media_format`. Names starting with an underscore are
private and may change. Examples assume:

```python
import punched_media_format as pmf
```

## Functions

### `read(source) -> PunchedMedia`

Reads a path (`str` or `os.PathLike`) or a binary file object.

- Raises `InvalidFileError` if the file is invalid. No partial data is returned.
- Raises the usual `OSError`, such as `FileNotFoundError`, if it cannot be opened.
- Issues a `PMFWarning` for each problem that does not make the file invalid.

### `validate(source) -> Report`

Takes the same sources as `read`, but returns the problems instead of raising. It still
raises `OSError` if the file cannot be opened.

### `to_positions(frame) -> tuple[int, ...]`

Returns the punched positions of a frame in ascending order, counting from 1.

### `from_positions(positions) -> int`

Does the reverse. Order and repeats do not matter. Raises `ValueError` for a position
outside 1 to 65,535.

```python
assert pmf.to_positions(0x009) == (1, 4)
assert pmf.from_positions([1, 4]) == 0x009
```

## `PunchedMedia`

The contents of one file. It is immutable, and is checked when it is built, so any
instance can be written.

### Building

`PunchedMedia(*, bits_per_frame, frames=(), columns_per_card=0, metadata=())`

`PunchedMedia.from_cards(*, bits_per_frame, cards, columns_per_card=None, metadata=())`

`PunchedMedia.from_bytes(data)`, for the bytes of a whole file. It raises and warns as
`read` does.

- `frames` is any iterable of integers, including NumPy integers.
- `cards` is an iterable of cards, each an iterable of frames. All must be the same
  length. `columns_per_card` is only needed if there are no cards.
- `metadata` is a `Metadata`, a mapping, or an iterable of `(key, value)` pairs. Use
  pairs if a key repeats.
- `ValueError` is raised for values that the format cannot hold, and `TypeError` for
  the wrong Python types. A `bool` is not accepted as an integer, because a list of
  booleans is usually one frame's positions, not a list of frames.

### Attributes

| Name | Type | Meaning |
|---|---|---|
| `bits_per_frame` | `int` | Positions in every frame, 1 to 65,535 |
| `columns_per_card` | `int` | Frames in every card, or 0 for continuous media |
| `frames` | `tuple[int, ...]` | Every frame, across all cards |
| `cards` | `tuple[tuple[int, ...], ...]` | The frames of each card. Raises `ValueError` for continuous media |
| `metadata` | `Metadata` | The metadata entries |

### Writing

`write(target)` takes a path or a binary file object. An existing file at the path is
replaced. `to_bytes()` returns the bytes instead. Both issue a `PMFWarning` for each
metadata problem in the table of warnings below, but still write the value.

Files are always written as version 0.1, including any read from a later 0.x version.

### Changing

Make a changed copy with `dataclasses.replace`:

```python
import dataclasses

tape = pmf.read("tape.pmf")
tape = dataclasses.replace(tape, metadata=[*tape.metadata, ("notes", "Leader trimmed.")])
```

### Wide frames

Python integers have no size limit, so frames of up to 65,535 bits need no special
handling. However, Python will not convert integers of more than 4,300 digits to decimal,
so `print(frame)` and `str(frame)` raise `ValueError` for frames wider than about 14,000
bits. Use `hex(frame)` or `to_positions(frame)`:

```python
wide = pmf.PunchedMedia(bits_per_frame=65535, frames=[1 << 65534])
assert pmf.to_positions(wide.frames[0]) == (65535,)
```

## `Metadata`

An immutable, ordered sequence of `(key, value)` pairs of `str`. It supports `len`,
indexing, iteration and comparison.

- `get(key, default=None)` returns the first value with that key.
- `get_all(key)` returns every value with that key, as a tuple.

Iterating gives pairs, not keys, so use `get` to test for a key.

Values contain real line breaks and backslashes. The library escapes them in the file, so
do not escape them yourself. Keys may only contain `a-z`, `0-9` and `-`. The only control
character allowed in a value is `\n`, so convert `\r\n` line endings first.

```python
notes = pmf.Metadata([("notes", "Found in box 3.\nLabel is faded."), ("notes", "Torn.")])
assert notes.get("notes") == "Found in box 3.\nLabel is faded."
assert len(notes.get_all("notes")) == 2
```

`capture-date` stays a `str`, because it can hold values that `datetime` cannot, such as
leap seconds. Create one with a UTC offset:

```python
from datetime import datetime

now = datetime.now().astimezone().isoformat(timespec="seconds")
```

## Problems

`Report` has `errors` and `warnings`, both tuples of `Issue`, and `is_valid`, which is true
if there are no errors. `Issue` has a `code` and a `message`. Codes are stable; messages
may change.

`InvalidFileError` is a `ValueError`. Its `errors` are the same as those from `validate`.

```python
try:
    pmf.PunchedMedia.from_bytes(b"not a PMF file, but longer than a header")
except pmf.InvalidFileError as error:
    assert error.errors[0].code == "bad-signature"
```

### Errors

| Code | Meaning |
|---|---|
| `truncated-header` | Shorter than 32 bytes * |
| `bad-signature` | Not a PMF file, or damaged in transfer * |
| `unsupported-version` | The major version is not 0 * |
| `reserved-not-zero` | The reserved field is not 0 |
| `partial-card` | The frame count is not a multiple of the columns per card |
| `zero-bits-per-frame` | Bits per frame is 0 * |
| `wrong-size` | The file is not the size that its header describes * |
| `crc-mismatch` | The checksum is wrong |
| `bad-metadata` | A metadata line breaks the encoding rules. There may be several |
| `padding-not-zero` | The unused high bits of a frame are set |

\* Checking stops here, so later problems are not reported.

### Warnings

| Code | Meaning |
|---|---|
| `wrong-type` | `capture-date` is not an RFC 3339 date and time, or a one-line value has a line break |
| `not-nfc` | A value is not in Unicode Normalization Form C |

`PMFWarning` uses Python's `warnings` module. To treat these as errors, use
`warnings.simplefilter("error", pmf.PMFWarning)`. To silence them, use `"ignore"`.
