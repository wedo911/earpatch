from pathlib import Path

import pytest

from earpatch.parser import PatchParseError, parse_patch


FIXTURE = Path(__file__).parent / "fixtures" / "sample.patch"


def test_parse_modified_renamed_and_binary_files() -> None:
    patch = parse_patch(FIXTURE.read_text(encoding="utf-8"))

    assert len(patch.files) == 3
    modified, renamed, binary = patch.files

    assert modified.display_path == "src/app.py"
    assert modified.status == "modified"
    assert modified.additions == 4
    assert modified.deletions == 2
    assert modified.hunks[0].lines[1].old_line == 2
    assert modified.hunks[0].lines[1].new_line is None

    assert renamed.status == "renamed"
    assert renamed.old_path == "docs/old.md"
    assert renamed.new_path == "docs/new.md"

    assert binary.status == "added"
    assert binary.is_binary is True


def test_parse_hunk_with_omitted_counts_and_no_newline_marker() -> None:
    patch = parse_patch(
        """--- a/a.txt
+++ b/a.txt
@@ -1 +1 @@
-old
+new
\\ No newline at end of file
"""
    )

    hunk = patch.files[0].hunks[0]
    assert (hunk.old_start, hunk.old_count) == (1, 1)
    assert (hunk.new_start, hunk.new_count) == (1, 1)
    assert hunk.lines[-1].kind == "meta"


def test_patch_totals_are_derived_from_files() -> None:
    patch = parse_patch(FIXTURE.read_text(encoding="utf-8"))
    assert patch.additions == 4
    assert patch.deletions == 2


def test_rejects_unbounded_hunk_numbers() -> None:
    huge_number = "9" * 5_000
    with pytest.raises(PatchParseError, match="hunk number is too long"):
        parse_patch(f"--- a/x\n+++ b/x\n@@ -{huge_number} +1 @@\n-old\n+new\n")
