"""Shared pieces for writers: a file sink that hashes as it writes, and FileInfo."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import BinaryIO, TypedDict


class FileInfo(TypedDict, total=False):
    path: str            # as given to the writer; the pack makes it relative
    format: str
    entity: str | None   # None for files holding several entities (SQL)
    records: int
    bytes: int
    sha256: str
    unknown_keys: list[str]   # row keys a flat format had no column for (sorted)
    load: dict                # database outputs: {entity: {"inserted": n, "rejected": n}}
    foreign_key_violations: dict   # database outputs: {constraint: orphan rows}
    notes: list[str]          # schema parts that could not become a constraint, and similar


class HashingSink:
    """Text sink: encodes UTF-8, writes to disk, keeps SHA-256 and byte count.

    Usable as the file argument of csv.writer. Always '\\n' line endings, no BOM.
    """

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._fh: BinaryIO = open(path, "wb")
        self._hash = hashlib.sha256()
        self.bytes = 0

    def write(self, text: str) -> int:
        data = text.encode("utf-8")
        self._fh.write(data)
        self._hash.update(data)
        self.bytes += len(data)
        return len(text)

    def close(self) -> str:
        self._fh.close()
        return self._hash.hexdigest()

    def __enter__(self) -> "HashingSink":
        return self

    def __exit__(self, *exc: object) -> None:
        if not self._fh.closed:
            self._fh.close()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()
