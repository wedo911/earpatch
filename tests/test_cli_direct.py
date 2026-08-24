from io import StringIO
import os
from pathlib import Path
import subprocess
import sys

import pytest

from earpatch import cli


FIXTURE = Path(__file__).parent / "fixtures" / "sample.patch"


def test_main_reads_stdin_and_writes_text(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        sys, "stdin", StringIO(FIXTURE.read_text(encoding="utf-8"))
    )
    assert cli.main(["-"]) == 0
    assert "Patch: 3 files" in capsys.readouterr().out


def test_main_writes_html_output_file(tmp_path: Path) -> None:
    output = tmp_path / "review.html"
    assert cli.main([str(FIXTURE), "--format", "html", "--output", str(output)]) == 0
    assert "Content-Security-Policy" in output.read_text(encoding="utf-8")


def test_main_reports_source_and_output_errors(monkeypatch, tmp_path: Path, capsys) -> None:
    assert cli.main([str(tmp_path / "missing.patch")]) == 3
    assert "earpatch:" in capsys.readouterr().err

    monkeypatch.setattr(cli, "render_text", lambda *_args, **_kwargs: "result")
    directory = tmp_path / "directory"
    directory.mkdir()
    assert cli.main([str(FIXTURE), "--output", str(directory)]) == 4
    assert "earpatch:" in capsys.readouterr().err


def test_git_diff_disables_executable_helpers(monkeypatch) -> None:
    observed: dict[str, object] = {}

    def fake_run(command, **kwargs):
        observed["command"] = command
        observed["kwargs"] = kwargs
        kwargs["stdout"].write(b"patch")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    monkeypatch.setattr(cli, "_find_git", lambda: "/trusted/bin/git")
    assert cli._read_git_diff(staged=True, revision=None) == "patch"
    command = observed["command"]
    assert command[0] == "/trusted/bin/git"
    assert "--no-ext-diff" in command
    assert "--no-textconv" in command
    assert "--cached" in command
    assert observed["kwargs"]["shell"] is False


def test_git_diff_failure_and_revision_validation(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_find_git", lambda: "/trusted/bin/git")
    def failed_run(command, **kwargs):
        kwargs["stderr"].write(b"bad ref")
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(cli.subprocess, "run", failed_run)
    with pytest.raises(RuntimeError, match="bad ref"):
        cli._read_git_diff(staged=False, revision="main..topic")

    parser = cli._parser()
    with pytest.raises(SystemExit):
        cli._validate_revision(parser, "-unsafe")
    with pytest.raises(SystemExit):
        cli._validate_revision(parser, "bad\nref")


def test_find_git_does_not_use_current_directory(monkeypatch, tmp_path: Path) -> None:
    executable_name = "git.exe" if os.name == "nt" else "git"
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / ".git").mkdir()
    fake_git = repository / executable_name
    fake_git.write_text("not an executable", encoding="utf-8")
    trusted = tmp_path / "trusted"
    trusted.mkdir()
    trusted_git = trusted / executable_name
    trusted_git.write_text("trusted placeholder", encoding="utf-8")
    trusted_git.chmod(0o755)

    monkeypatch.chdir(repository)
    monkeypatch.setenv(
        "PATH", os.pathsep.join(("", ".", str(repository), str(trusted)))
    )

    assert Path(cli._find_git()) == trusted_git.resolve()


def test_main_enforces_input_limit_and_parse_limit(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "stdin", StringIO("four"))
    assert cli.main(["-", "--max-bytes", "3"]) == 3
    assert "input limit" in capsys.readouterr().err

    huge_number = "9" * 5_000
    patch = f"--- a/x\n+++ b/x\n@@ -{huge_number} +1 @@\n-old\n+new\n"
    monkeypatch.setattr(sys, "stdin", StringIO(patch))
    assert cli.main(["-"]) == 5
    assert "hunk number is too long" in capsys.readouterr().err


def test_output_is_exclusive_by_default_and_force_is_atomic(tmp_path: Path, capsys) -> None:
    output = tmp_path / "review.txt"
    output.write_text("keep", encoding="utf-8")

    assert cli.main([str(FIXTURE), "--output", str(output)]) == 4
    assert output.read_text(encoding="utf-8") == "keep"
    assert "earpatch:" in capsys.readouterr().err

    assert cli.main([str(FIXTURE), "--output", str(output), "--force"]) == 0
    assert "Patch: 3 files" in output.read_text(encoding="utf-8")


def test_git_timeout_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_find_git", lambda: "/trusted/bin/git")

    def timed_out(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(cli.subprocess, "run", timed_out)
    with pytest.raises(RuntimeError, match="timeout"):
        cli._read_git_diff(staged=False, revision=None, timeout=1)
