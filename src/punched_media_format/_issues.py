"""How problems with a file are described and reported."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Issue:
    """One problem with a file."""

    code: str
    """A stable identifier, such as ``"crc-mismatch"``. API.md lists them all."""

    message: str
    """An explanation for people. The wording may change between releases."""

    def __str__(self) -> str:
        return self.message


@dataclass(frozen=True)
class Report:
    """The result of :func:`validate`."""

    errors: tuple[Issue, ...] = ()
    """What makes the file invalid. Empty if it is valid."""

    warnings: tuple[Issue, ...] = ()
    """Problems that do not make the file invalid."""

    @property
    def is_valid(self) -> bool:
        """Whether there are no errors. There may still be warnings."""
        return not self.errors


class InvalidFileError(ValueError):
    """The data is not a valid PMF file."""

    errors: tuple[Issue, ...]
    """The same errors as :func:`validate` reports. Never empty."""

    def __init__(self, errors: Iterable[Issue]) -> None:
        self.errors = tuple(errors)
        super().__init__(self.errors)

    def __str__(self) -> str:
        return "; ".join(error.message for error in self.errors)


class PMFWarning(UserWarning):
    """A valid file breaks a rule or recommendation of the specification."""
