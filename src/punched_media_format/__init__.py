"""Read, write and validate Punched Media Format (.pmf) files.

    import punched_media_format as pmf

    deck = pmf.read("cards.pmf")
    deck.cards[0][0]             # one column, as an integer: bit 0 is position 1
    pmf.to_positions(0x009)      # (1, 4)
    deck.write("copy.pmf")
    pmf.validate("cards.pmf")    # reports errors and warnings without raising

Follows draft 0.1 of the specification, revision 016aad2:
https://github.com/punched-media-format/specification
"""

from ._frames import from_positions, to_positions
from ._issues import InvalidFileError, Issue, PMFWarning, Report
from ._media import PunchedMedia, read, validate
from ._metadata import Metadata

__all__ = [
    "InvalidFileError",
    "Issue",
    "Metadata",
    "PMFWarning",
    "PunchedMedia",
    "Report",
    "from_positions",
    "read",
    "to_positions",
    "validate",
]
