"""Change-block grouping shared by human-facing renderers."""

from __future__ import annotations

from .models import ChangeBlock, Hunk


def change_blocks(hunk: Hunk) -> list[ChangeBlock]:
    blocks: list[ChangeBlock] = []
    current: ChangeBlock | None = None

    for line in hunk.lines:
        if line.kind == "context":
            if current is not None:
                blocks.append(current)
                current = None
            continue
        if current is None:
            current = ChangeBlock()
        if line.kind == "deletion":
            current.deletions.append(line)
        elif line.kind == "addition":
            current.additions.append(line)
        else:
            current.metadata.append(line)

    if current is not None:
        blocks.append(current)
    return blocks


def file_change_blocks(hunks: list[Hunk]) -> list[ChangeBlock]:
    return [block for hunk in hunks for block in change_blocks(hunk)]
