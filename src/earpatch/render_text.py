"""Plain-text narration designed for linear screen-reader navigation."""

from __future__ import annotations

from typing import Literal

from .changes import file_change_blocks
from .models import ChangeBlock, DiffLine, Patch
from .visible import visible_text


Verbosity = Literal["summary", "changes", "full"]


def _count(value: int, singular: str, plural: str | None = None) -> str:
    return f"{value} {singular if value == 1 else (plural or singular + 's')}"


def _totals(additions: int, deletions: int) -> str:
    return f"{_count(additions, 'addition')} and {_count(deletions, 'deletion')}"


def _status_label(status: str) -> str:
    return status.capitalize()


def _line(lines: list[str], label: str, item: DiffLine) -> None:
    lines.append(f"{label} {visible_text(item.content)}")


def _render_block(lines: list[str], block: ChangeBlock, number: int, total: int) -> None:
    lines.append(f"Change {number} of {total}.")
    if block.deletions and block.additions:
        for index, item in enumerate(block.deletions):
            label = "Changed from old line" if index == 0 else "Old line"
            _line(lines, f"{label} {item.old_line}:", item)
        for index, item in enumerate(block.additions):
            label = "To new line" if index == 0 else "New line"
            _line(lines, f"{label} {item.new_line}:", item)
    elif block.deletions:
        for item in block.deletions:
            _line(lines, f"Removed old line {item.old_line}:", item)
    else:
        for item in block.additions:
            _line(lines, f"Added at new line {item.new_line}:", item)
    for item in block.metadata:
        lines.append(f"Note: {visible_text(item.content)}.")


def _render_full(lines: list[str], patch: Patch) -> None:
    for file_index, file in enumerate(patch.files, start=1):
        if not file.hunks:
            continue
        lines.append(f"Full line view for file {file_index}.")
        for hunk_index, hunk in enumerate(file.hunks, start=1):
            lines.append(f"Hunk {hunk_index} of {len(file.hunks)}.")
            for item in hunk.lines:
                if item.kind == "context":
                    _line(lines, f"Unchanged at new line {item.new_line}:", item)
                elif item.kind == "deletion":
                    _line(lines, f"Removed old line {item.old_line}:", item)
                elif item.kind == "addition":
                    _line(lines, f"Added at new line {item.new_line}:", item)
                else:
                    lines.append(f"Note: {visible_text(item.content)}.")


def render_text(patch: Patch, verbosity: Verbosity = "changes") -> str:
    lines = [
        f"Patch: {_count(len(patch.files), 'file')}. "
        f"{_totals(patch.additions, patch.deletions)}."
    ]

    if not patch.files:
        lines.append("No changes found.")
        return "\n".join(lines) + "\n"

    for index, file in enumerate(patch.files, start=1):
        lines.append("")
        lines.append(
            f"File {index} of {len(patch.files)}: {visible_text(file.display_path)}. "
            f"{_status_label(file.status)}. {_totals(file.additions, file.deletions)}."
        )
        if file.status == "renamed":
            lines.append(
                f"Renamed from {visible_text(file.old_path or '')} to "
                f"{visible_text(file.new_path or '')}."
            )
        if file.is_binary:
            lines.append("Binary content changed. No text lines are available.")

        if verbosity == "summary":
            continue
        blocks = file_change_blocks(file.hunks)
        for block_index, block in enumerate(blocks, start=1):
            _render_block(lines, block, block_index, len(blocks))

    if verbosity == "full":
        lines.append("")
        _render_full(lines, patch)
    return "\n".join(lines) + "\n"
