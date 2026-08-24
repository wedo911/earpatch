"""A dependency-free parser for ordinary Git and unified diff output."""

from __future__ import annotations

from io import StringIO
import re
import shlex

from .models import DiffLine, FileDiff, Hunk, Patch


HUNK_HEADER = re.compile(
    r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: ?(.*))?$"
)
MAX_PATCH_CHARS = 10_000_000
MAX_LINES = 250_000
MAX_LINE_CHARS = 1_000_000
MAX_FILES = 10_000
MAX_HUNKS = 100_000
MAX_HUNK_NUMBER = 1_000_000_000


class PatchParseError(ValueError):
    """Raised when a patch exceeds safe limits or has unsafe numeric fields."""


def _hunk_number(value: str | None, default: int) -> int:
    if value is None:
        return default
    if len(value) > 10:
        raise PatchParseError("hunk number is too long")
    number = int(value)
    if number > MAX_HUNK_NUMBER:
        raise PatchParseError("hunk number exceeds the supported limit")
    return number


def _strip_prefix(path: str, prefix: str) -> str:
    return path[len(prefix) :] if path.startswith(prefix) else path


def _header_path(value: str, prefix: str) -> str | None:
    value = value.split("\t", 1)[0].strip()
    if value == "/dev/null":
        return None
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            value = shlex.split(value)[0]
        except ValueError:
            value = value[1:-1]
    return _strip_prefix(value, prefix)


def _paths_from_git_header(line: str) -> tuple[str | None, str | None]:
    try:
        parts = shlex.split(line)
    except ValueError:
        parts = line.split()
    if len(parts) < 4:
        return None, None
    return _strip_prefix(parts[2], "a/"), _strip_prefix(parts[3], "b/")


def _finalize_status(file: FileDiff) -> None:
    metadata = "\n".join(file.metadata)
    if "rename from " in metadata or "rename to " in metadata:
        file.status = "renamed"
    elif "new file mode " in metadata or file.old_path is None:
        file.status = "added"
    elif "deleted file mode " in metadata or file.new_path is None:
        file.status = "deleted"
    else:
        file.status = "modified"


def parse_patch(text: str) -> Patch:
    """Parse *text* into the canonical EarPatch patch model.

    Unknown file metadata is preserved instead of rejected. Malformed hunk
    headers are treated as metadata, which keeps the parser useful for partial
    patches while avoiding invented line numbers.
    """

    if len(text) > MAX_PATCH_CHARS:
        raise PatchParseError(
            f"patch exceeds the {MAX_PATCH_CHARS}-character parser limit"
        )

    patch = Patch()
    current_file: FileDiff | None = None
    current_hunk: Hunk | None = None
    old_line = 0
    new_line = 0
    hunk_count = 0

    def flush_file() -> None:
        nonlocal current_file, current_hunk
        if current_file is not None:
            if len(patch.files) >= MAX_FILES:
                raise PatchParseError(f"patch exceeds the {MAX_FILES}-file limit")
            _finalize_status(current_file)
            patch.files.append(current_file)
        current_file = None
        current_hunk = None

    for line_number, source_line in enumerate(StringIO(text), start=1):
        if line_number > MAX_LINES:
            raise PatchParseError(f"patch exceeds the {MAX_LINES}-line limit")
        raw_line = source_line.rstrip("\r\n")
        if len(raw_line) > MAX_LINE_CHARS:
            raise PatchParseError(
                f"patch line {line_number} exceeds the {MAX_LINE_CHARS}-character limit"
            )
        if raw_line.startswith("diff --git "):
            flush_file()
            old_path, new_path = _paths_from_git_header(raw_line)
            current_file = FileDiff(old_path=old_path, new_path=new_path)
            continue

        if raw_line.startswith("--- ") and current_hunk is None:
            if current_file is None:
                current_file = FileDiff(old_path=None, new_path=None)
            current_file.old_path = _header_path(raw_line[4:], "a/")
            continue

        if raw_line.startswith("+++ ") and current_hunk is None:
            if current_file is None:
                current_file = FileDiff(old_path=None, new_path=None)
            current_file.new_path = _header_path(raw_line[4:], "b/")
            continue

        header_match = HUNK_HEADER.match(raw_line)
        if header_match:
            hunk_count += 1
            if hunk_count > MAX_HUNKS:
                raise PatchParseError(f"patch exceeds the {MAX_HUNKS}-hunk limit")
            if current_file is None:
                current_file = FileDiff(old_path=None, new_path=None)
            old_start, old_count, new_start, new_count, section = header_match.groups()
            current_hunk = Hunk(
                old_start=_hunk_number(old_start, 0),
                old_count=_hunk_number(old_count, 1),
                new_start=_hunk_number(new_start, 0),
                new_count=_hunk_number(new_count, 1),
                section=section or "",
            )
            current_file.hunks.append(current_hunk)
            old_line = current_hunk.old_start
            new_line = current_hunk.new_start
            continue

        if current_hunk is not None:
            if raw_line.startswith("+"):
                current_hunk.lines.append(
                    DiffLine("addition", raw_line[1:], new_line=new_line)
                )
                new_line += 1
                continue
            if raw_line.startswith("-"):
                current_hunk.lines.append(
                    DiffLine("deletion", raw_line[1:], old_line=old_line)
                )
                old_line += 1
                continue
            if raw_line.startswith(" "):
                current_hunk.lines.append(
                    DiffLine(
                        "context",
                        raw_line[1:],
                        old_line=old_line,
                        new_line=new_line,
                    )
                )
                old_line += 1
                new_line += 1
                continue
            if raw_line.startswith("\\"):
                current_hunk.lines.append(DiffLine("meta", raw_line[1:].strip()))
                continue

            # A non-diff line ends a partial hunk. Preserve it as file metadata.
            current_hunk = None

        if current_file is None:
            # Ignore mail headers and other material before the first file.
            continue

        current_file.metadata.append(raw_line)
        if raw_line.startswith("rename from "):
            current_file.old_path = raw_line[len("rename from ") :]
        elif raw_line.startswith("rename to "):
            current_file.new_path = raw_line[len("rename to ") :]
        elif raw_line.startswith("Binary files ") or raw_line.startswith(
            "GIT binary patch"
        ):
            current_file.is_binary = True

    flush_file()
    return patch
