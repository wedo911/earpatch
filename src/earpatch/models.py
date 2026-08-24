"""Core data model shared by every EarPatch renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


LineKind = Literal["context", "addition", "deletion", "meta"]
FileStatus = Literal["modified", "added", "deleted", "renamed"]


@dataclass(slots=True)
class DiffLine:
    kind: LineKind
    content: str
    old_line: int | None = None
    new_line: int | None = None


@dataclass(slots=True)
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    section: str = ""
    lines: list[DiffLine] = field(default_factory=list)

    @property
    def additions(self) -> int:
        return sum(line.kind == "addition" for line in self.lines)

    @property
    def deletions(self) -> int:
        return sum(line.kind == "deletion" for line in self.lines)


@dataclass(slots=True)
class FileDiff:
    old_path: str | None
    new_path: str | None
    status: FileStatus = "modified"
    hunks: list[Hunk] = field(default_factory=list)
    metadata: list[str] = field(default_factory=list)
    is_binary: bool = False

    @property
    def display_path(self) -> str:
        return self.new_path or self.old_path or "unknown file"

    @property
    def additions(self) -> int:
        return sum(hunk.additions for hunk in self.hunks)

    @property
    def deletions(self) -> int:
        return sum(hunk.deletions for hunk in self.hunks)


@dataclass(slots=True)
class Patch:
    files: list[FileDiff] = field(default_factory=list)

    @property
    def additions(self) -> int:
        return sum(file.additions for file in self.files)

    @property
    def deletions(self) -> int:
        return sum(file.deletions for file in self.files)


@dataclass(slots=True)
class ChangeBlock:
    deletions: list[DiffLine] = field(default_factory=list)
    additions: list[DiffLine] = field(default_factory=list)
    metadata: list[DiffLine] = field(default_factory=list)
