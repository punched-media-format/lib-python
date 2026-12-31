# Turning physical media into PMF

Turning physical media into punched media format is described in section 7 of the [specification](https://github.com/punched-media-format/specification). However, this
file provides a quick summary of the key points to help you get started.

## All media

- Store the holes, not what they mean. Do not store character codes.
- Do not store feed, sprocket or lacing holes, or leave a gap for them.
- Include every frame or column, even if it has no holes.
- Media whose holes vary in length, such as pianola rolls, does not fit this format.

## Cards

- One frame is one full physical column, from left to right. Position 1 is the top.
- Look at the printed side, in the standard orientation for that type of card.
- Ignore the row numbers printed on the card. On an IBM 80-column card, positions 1 to
  12 are rows 12, 11, 0, 1, 2, 3, 4, 5, 6, 7, 8 and 9.
- Do not split up columns that hold several characters. A 96-column card with three tiers
  of 32 columns and 6 rows is 32 frames of 18 bits.
- Every card in a file must have the same size and orientation.
- Store cards in the order they were meant to be read, with the header card first.

For a type of card with no standard orientation, turn it so that the lowest printed column
number is on the left. Without column numbers, put the lowest row number at the top.
Without either, turn it so that the printing reads correctly. If there is no printing,
record the orientation you used in `position-1` and `frame-order`.

This makes one 80-column card from rows as they are printed:

```python
import punched_media_format as pmf

IBM_ROWS = (12, 11, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9)

def column(*rows):
    return pmf.from_positions(IBM_ROWS.index(row) + 1 for row in rows)

card = [column(12, 1), column(12, 2), column(12, 3)] + [column()] * 77
deck = pmf.PunchedMedia.from_cards(bits_per_frame=12, cards=[card])
assert deck.cards[0][0] == 0x009
```

If you have a grid of holes with one list per row, top row first, turn it into columns:

```python
grid = [[True, False], [False, False], [True, True]]    # 3 rows, 2 columns
card = [pmf.from_positions(p for p, hole in enumerate(holes, 1) if hole)
        for holes in zip(*grid)]
assert card == [0b101, 0b100]
```

## Tape and other continuous media

- One frame is one line of positions across the tape, with one position per track.
- Position 1 is the outermost track on the side of the feed holes with fewer tracks.
  Count across to the other edge.
- If there are no feed holes, or the same number of tracks on each side, record the
  orientation you used in `position-1` and `frame-order`.
- Store the frames in the order they were meant to be read, leader first.
- You may leave out blank leader and trailer frames. If you do, say so in `notes`.

## Say what you do not know

If one of these is not known, the specification requires the value `unknown`. Leaving
the entry out does not say that it is unknown.

| Not known | Set to `unknown` |
|---|---|
| Orientation, for cards with no convention and no printing, or tape whose feed holes do not settle it | `position-1` and `frame-order` |
| Which end of the tape is read first | `frame-order` |
| The order of the cards | `card-order` |
| Where a loop of tape was started | `frame-order` |
| Where a loop of cards was started | `card-order` |

```python
tape = pmf.PunchedMedia(
    bits_per_frame=5,
    frames=[0x1F, 0x14, 0x06],
    metadata=[
        ("title", "Unlabelled reel"),
        ("medium", "5-track paper tape"),
        ("capture-date", "2026-12-31T09:30:00+10:00"),
        ("capture-software", "my-reader 1.2"),
        ("frame-order", "unknown"),
        ("notes", "Blank leader and trailer trimmed."),
    ],
)
```

## Metadata keys

All are optional, except for the uses of `unknown` above. You can add your own keys.

| Key | Value |
|---|---|
| `title` | One line: name or label of the item |
| `medium` | One line: kind of media |
| `source` | Where the item came from |
| `identifier` | One line: catalogue or accession number |
| `capture-date` | RFC 3339 date and time with a UTC offset |
| `capture-device` | One line: equipment or method |
| `capture-software` | One line: software that encoded the file |
| `position-1` | Which physical edge is position 1 |
| `frame-order` | How the frames are ordered |
| `card-order` | How the cards are ordered |
| `notes` | Anything else that may help |
