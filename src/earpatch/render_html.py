"""A self-contained, semantic HTML diff document."""

from __future__ import annotations

from html import escape

from .changes import file_change_blocks
from .models import ChangeBlock, DiffLine, Patch
from .visible import visible_text


STYLE = """
body { font-family: system-ui, sans-serif; line-height: 1.55; margin: 0; }
main { max-width: 72rem; margin: auto; padding: 1.5rem; }
.skip-link { position: absolute; left: 0; top: -4rem; padding: .75rem; }
.skip-link:focus { top: 0; background: Canvas; color: CanvasText; }
a:focus, summary:focus { outline: .2rem solid currentColor; outline-offset: .2rem; }
article { border-top: .15rem solid currentColor; margin-top: 2rem; }
.change { border-inline-start: .3rem solid currentColor; padding-inline-start: 1rem; }
.line { margin: .25rem 0; }
.line-label { display: block; font-weight: 700; }
code { white-space: pre-wrap; overflow-wrap: anywhere; }
@media (prefers-contrast: more) { .change { border-inline-start-width: .5rem; } }
""".strip()


def _line_html(label: str, item: DiffLine, css_class: str) -> str:
    return (
        f'<p class="line {css_class}"><span class="line-label">'
        f"{escape(label)}</span> <bdi><code>"
        f"{escape(visible_text(item.content))}</code></bdi></p>"
    )


def _block_html(block: ChangeBlock, number: int, total: int) -> str:
    parts = [
        '<section class="change">',
        f"<h3>Change {number} of {total}</h3>",
    ]
    if block.deletions and block.additions:
        for index, item in enumerate(block.deletions):
            prefix = "Changed from old line" if index == 0 else "Old line"
            parts.append(_line_html(f"{prefix} {item.old_line}:", item, "removed"))
        for index, item in enumerate(block.additions):
            prefix = "To new line" if index == 0 else "New line"
            parts.append(_line_html(f"{prefix} {item.new_line}:", item, "added"))
    elif block.deletions:
        for item in block.deletions:
            parts.append(
                _line_html(f"Removed old line {item.old_line}:", item, "removed")
            )
    else:
        for item in block.additions:
            parts.append(
                _line_html(f"Added at new line {item.new_line}:", item, "added")
            )
    for item in block.metadata:
        parts.append(
            f"<p><strong>Note:</strong> "
            f"<bdi>{escape(visible_text(item.content))}</bdi>.</p>"
        )
    parts.append("</section>")
    return "\n".join(parts)


def render_html(patch: Patch) -> str:
    title = f"Patch with {len(patch.files)} files"
    parts = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; style-src \'unsafe-inline\'">',
        f"<title>{title}</title>",
        f"<style>{STYLE}</style>",
        "</head>",
        "<body>",
        '<a class="skip-link" href="#patch">Skip to patch</a>',
        '<main id="patch">',
        f"<h1>{title}</h1>",
        (
            f"<p>{patch.additions} additions and {patch.deletions} deletions."
            " Output describes the patch and does not judge correctness.</p>"
        ),
    ]
    if not patch.files:
        parts.append("<p>No changes found.</p>")

    for index, file in enumerate(patch.files, start=1):
        heading_id = f"file-{index}"
        parts.extend(
            [
                f'<article aria-labelledby="{heading_id}">',
                f'<h2 id="{heading_id}">File {index} of {len(patch.files)}: '
                f"<bdi>{escape(visible_text(file.display_path))}</bdi></h2>",
                f"<p><strong>Status:</strong> {escape(file.status)}. "
                f"{file.additions} additions and {file.deletions} deletions.</p>",
            ]
        )
        if file.status == "renamed":
            parts.append(
                f"<p>Renamed from <bdi>{escape(visible_text(file.old_path or ''))}"
                f"</bdi> to <bdi>{escape(visible_text(file.new_path or ''))}</bdi>."
                "</p>"
            )
        if file.is_binary:
            parts.append("<p>Binary content changed. No text lines are available.</p>")
        blocks = file_change_blocks(file.hunks)
        for block_index, block in enumerate(blocks, start=1):
            parts.append(_block_html(block, block_index, len(blocks)))
        parts.append("</article>")

    parts.extend(["</main>", "</body>", "</html>"])
    return "\n".join(parts) + "\n"
