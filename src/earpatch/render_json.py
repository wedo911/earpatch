"""Stable JSON projection of the canonical patch model."""

from __future__ import annotations

import json

from .models import Patch
from .visible import escape_json_presentation_controls


def render_json(patch: Patch) -> str:
    files = []
    for file in patch.files:
        hunks = []
        for hunk in file.hunks:
            hunks.append(
                {
                    "old_start": hunk.old_start,
                    "old_count": hunk.old_count,
                    "new_start": hunk.new_start,
                    "new_count": hunk.new_count,
                    "section": hunk.section,
                    "lines": [
                        {
                            "kind": line.kind,
                            "content": line.content,
                            "old_line": line.old_line,
                            "new_line": line.new_line,
                        }
                        for line in hunk.lines
                    ],
                }
            )
        files.append(
            {
                "old_path": file.old_path,
                "new_path": file.new_path,
                "display_path": file.display_path,
                "status": file.status,
                "binary": file.is_binary,
                "additions": file.additions,
                "deletions": file.deletions,
                "metadata": file.metadata,
                "hunks": hunks,
            }
        )
    payload = {
        "schema": "earpatch.patch.v1",
        "summary": {
            "files": len(patch.files),
            "additions": patch.additions,
            "deletions": patch.deletions,
        },
        "files": files,
    }
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return escape_json_presentation_controls(serialized)
