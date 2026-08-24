import json
import os
import subprocess
import sys
from pathlib import Path


FIXTURE = Path(__file__).parent / "fixtures" / "sample.patch"
PROJECT_ROOT = Path(__file__).parents[1]


def run_cli(*args: str, cwd: Path | None = None, stdin: str | None = None):
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "earpatch", *args],
        cwd=cwd,
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
        env=environment,
    )


def test_cli_reads_patch_file_as_json() -> None:
    result = run_cli(str(FIXTURE), "--format", "json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["summary"]["files"] == 3


def test_cli_reads_stdin() -> None:
    result = run_cli("-", stdin=FIXTURE.read_text(encoding="utf-8"))
    assert result.returncode == 0, result.stderr
    assert "Patch: 3 files" in result.stdout


def test_cli_reads_local_git_diff_without_shell(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "EarPatch test"],
        cwd=tmp_path,
        check=True,
    )
    tracked = tmp_path / "note.txt"
    tracked.write_text("before\n", encoding="utf-8")
    subprocess.run(["git", "add", "note.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=tmp_path, check=True)
    tracked.write_text("after\n", encoding="utf-8")

    result = run_cli("--trust-repository", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "note.txt" in result.stdout
    assert "Changed from old line 1" in result.stdout


def test_cli_rejects_option_like_revision() -> None:
    result = run_cli("--revision=-pwn")
    assert result.returncode == 2
    assert "revision must not start with a hyphen" in result.stderr
