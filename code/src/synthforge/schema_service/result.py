"""What an importer returns: the schema plus a report of everything it guessed or left out."""

from __future__ import annotations

from dataclasses import dataclass, field

from synthforge.model import Schema


@dataclass
class ImportReport:
    guesses: list[str] = field(default_factory=list)   # things inferred, shown to the user to confirm
    skipped: list[str] = field(default_factory=list)   # things SQL could not carry, to add by hand

    def guess(self, message: str) -> None:
        self.guesses.append(message)

    def skip(self, message: str) -> None:
        self.skipped.append(message)


@dataclass
class ImportResult:
    schema: Schema
    report: ImportReport = field(default_factory=ImportReport)
