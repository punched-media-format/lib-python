# lib-python

Python Library for reading and writing the [Punched Media Format](https://github.com/punched-media-format/specification).

A `.pmf` file records which hole positions are punched in one roll of tape or one deck of
cards. This library reads, writes and validates them. It does not decode holes into
characters, or recover data from damaged files.

> **Draft.** The library follows draft 0.1 of the specification, at revision `016aad2`.
> The format may change without a new version number, and files made with one draft may
> not be valid in the next.

## Install

Python 3.11 or later is needed. There are no other dependencies.

```bash
pip install git+https://github.com/punched-media-format/lib-python
```

## Read

```python
import punched_media_format as pmf

deck = pmf.read("cards.pmf")
deck.bits_per_frame            # 12
deck.columns_per_card          # 3, or 0 for tape and other continuous media
deck.metadata.get("title")     # "Example cards"

for card in deck.cards:
    for column in card:
        print(pmf.to_positions(column))    # (1, 4), then (1, 5), ...

tape = pmf.read("tape.pmf")
tape.frames                    # every frame in order; also works for cards
```

Each frame, which is one row of tape or one card column, is an `int`. Position 1 is the
lowest bit, so holes at positions 1 and 4 are `0b1001`, or `0x009`.

## Write

```python
tape = pmf.PunchedMedia(
    bits_per_frame=5,
    frames=[0x00, 0x1F, pmf.from_positions([3, 5])],
    metadata=[("title", "Example"), ("medium", "5-track paper tape")],
)
tape.write("new-tape.pmf")

deck = pmf.PunchedMedia.from_cards(bits_per_frame=12, cards=[[0x009, 0x011], [0x800, 0]])
deck.write("new-cards.pmf")
```

The library makes sure that the file is valid, but not that it describes the media
correctly. Read [WRITING-FILES.md](https://github.com/punched-media-format/lib-python/blob/main/WRITING-FILES.md) first: it explains which hole is
position 1, which card comes first, and what to record when you do not know.

## Validate

```python
report = pmf.validate("cards.pmf")
report.is_valid                # True
for problem in report.errors + report.warnings:
    print(problem.code, problem.message)
```

`read` raises `InvalidFileError` for the same errors, and issues a `PMFWarning` for the
same warnings.

## More

- [API.md](https://github.com/punched-media-format/lib-python/blob/main/API.md): every function, class, error and warning.
- [WRITING-FILES.md](https://github.com/punched-media-format/lib-python/blob/main/WRITING-FILES.md): how to turn physical media into frames.
- [llms.txt](https://github.com/punched-media-format/lib-python/blob/main/llms.txt): a summary for AI agents that use the library.
- [AGENTS.md](https://github.com/punched-media-format/lib-python/blob/main/AGENTS.md): how to work on the library, for people and AI agents.

## Licence

[MIT](https://github.com/punched-media-format/lib-python/blob/main/LICENSE). The example files in `tests/examples` are from the specification, and are
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
