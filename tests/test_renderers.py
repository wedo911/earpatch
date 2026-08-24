import json
from pathlib import Path

from earpatch.parser import parse_patch
from earpatch.render_html import render_html
from earpatch.render_json import render_json
from earpatch.render_text import render_text


FIXTURE = Path(__file__).parent / "fixtures" / "sample.patch"


def _patch():
    return parse_patch(FIXTURE.read_text(encoding="utf-8"))


def test_text_narrates_replacement_without_visual_only_markers() -> None:
    output = render_text(_patch(), verbosity="changes")

    assert "Patch: 3 files" in output
    assert "File 1 of 3: src/app.py. Modified." in output
    assert "Changed from old line 2:" in output
    assert "To new line 2:" in output
    assert "Renamed from docs/old.md to docs/new.md" in output
    assert "Binary content changed" in output


def test_summary_verbosity_omits_code_lines() -> None:
    output = render_text(_patch(), verbosity="summary")
    assert 'return "Hello"' not in output
    assert "4 additions and 2 deletions" in output


def test_html_has_landmarks_heading_order_and_escaped_code() -> None:
    patch = parse_patch(
        """--- a/x.html
+++ b/x.html
@@ -0,0 +1 @@
+<button aria-label="Save">&</button>
"""
    )
    output = render_html(patch)

    assert '<a class="skip-link" href="#patch">Skip to patch</a>' in output
    assert '<main id="patch">' in output
    assert "Content-Security-Policy" in output
    assert output.index("<h1>") < output.index("<h2") < output.index("<h3")
    assert "&lt;button aria-label=&quot;Save&quot;&gt;&amp;&lt;/button&gt;" in output
    assert '<span class="line-label">Added at new line 1:</span>' in output


def test_json_is_stable_and_totals_match() -> None:
    payload = json.loads(render_json(_patch()))

    assert payload["schema"] == "earpatch.patch.v1"
    assert payload["summary"] == {
        "files": 3,
        "additions": 4,
        "deletions": 2,
    }
    assert payload["files"][0]["hunks"][0]["lines"][0]["kind"] == "context"


def test_full_text_announces_context_pure_addition_and_pure_deletion() -> None:
    patch = parse_patch(
        """--- a/items.txt
+++ b/items.txt
@@ -1,2 +1,2 @@
 keep
-remove
+add
"""
    )
    output = render_text(patch, verbosity="full")
    assert "Full line view for file 1" in output
    assert "Unchanged at new line 1: keep" in output
    assert "Removed old line 2: remove" in output
    assert "Added at new line 2: add" in output

    addition = render_text(
        parse_patch("--- /dev/null\n+++ b/new.txt\n@@ -0,0 +1 @@\n+new\n")
    )
    assert "Added at new line 1: new" in addition

    deletion = render_text(
        parse_patch("--- a/old.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n")
    )
    assert "Removed old line 1: old" in deletion


def test_empty_patch_and_mixed_html_have_explicit_statuses() -> None:
    assert "No changes found" in render_text(parse_patch(""))
    assert "No changes found" in render_html(parse_patch(""))

    output = render_html(_patch())
    assert "Renamed from <bdi>docs/old.md</bdi> to <bdi>docs/new.md</bdi>" in output
    assert "Binary content changed" in output
    assert "Changed from old line 2:" in output


def test_terminal_and_bidi_controls_are_visible_and_isolated() -> None:
    patch = parse_patch(
        "--- a/safe.txt\n+++ b/safe.txt\n@@ -0,0 +1 @@\n"
        "+normal\x1b]52;c;payload\u202ereversed\n"
    )

    text_output = render_text(patch)
    assert "\x1b" not in text_output
    assert "\u202e" not in text_output
    assert "U+001B" in text_output
    assert "U+202E" in text_output

    html_output = render_html(patch)
    assert "\x1b" not in html_output
    assert "\u202e" not in html_output
    assert "U+001B" in html_output
    assert "U+202E" in html_output
    assert "<bdi><code>" in html_output

    json_output = render_json(patch)
    assert "\u202e" not in json_output
    assert "\\u202e" in json_output
    assert json.loads(json_output)["files"][0]["hunks"][0]["lines"][0][
        "content"
    ].endswith("\u202ereversed")
