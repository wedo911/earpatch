"""Command-line interface for EarPatch."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .parser import PatchParseError, parse_patch
from .render_html import render_html
from .render_json import render_json
from .render_text import render_text
from .visible import visible_text


DEFAULT_MAX_BYTES = 10_000_000
DEFAULT_GIT_TIMEOUT = 30


class InputLimitError(RuntimeError):
    """Raised when an input exceeds a configured resource limit."""


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="earpatch",
        description="Narrate a Git or unified diff for screen-reader review.",
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="Patch file to read, or - for standard input.",
    )
    parser.add_argument(
        "--format", choices=("text", "html", "json"), default="text"
    )
    parser.add_argument(
        "--verbosity",
        choices=("summary", "changes", "full"),
        default="changes",
        help="Detail level for text output.",
    )
    git_group = parser.add_mutually_exclusive_group()
    git_group.add_argument("--staged", action="store_true", help="Read staged changes.")
    git_group.add_argument(
        "--revision", help="Read changes for a Git revision or revision range."
    )
    parser.add_argument(
        "--trust-repository",
        action="store_true",
        help="Allow Git mode for a trusted repository and its local Git config.",
    )
    parser.add_argument(
        "--max-bytes",
        type=_positive_int,
        default=DEFAULT_MAX_BYTES,
        help=f"Maximum input size. Default: {DEFAULT_MAX_BYTES} bytes.",
    )
    parser.add_argument(
        "--git-timeout",
        type=_positive_int,
        default=DEFAULT_GIT_TIMEOUT,
        help=f"Git timeout in seconds. Default: {DEFAULT_GIT_TIMEOUT}.",
    )
    parser.add_argument("--output", type=Path, help="Write output to this file.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Atomically replace an existing output file. Requires --output.",
    )
    parser.add_argument("--version", action="version", version="EarPatch 0.1.0")
    return parser


def _validate_revision(parser: argparse.ArgumentParser, revision: str) -> None:
    if revision.startswith("-"):
        parser.error("revision must not start with a hyphen")
    if any(ord(character) < 32 for character in revision):
        parser.error("revision must not contain control characters")


def _find_git() -> str:
    """Resolve Git from absolute PATH entries without searching the repository.

    On Windows, CreateProcess can search the current directory before PATH for
    a relative executable name. A repository containing a malicious git.exe
    must therefore never influence executable resolution.
    """

    current_directory = Path.cwd().resolve()
    repository_boundary = current_directory
    for directory in (current_directory, *current_directory.parents):
        if (directory / ".git").exists():
            repository_boundary = directory
            break
    executable_names = ("git.exe",) if os.name == "nt" else ("git",)
    for raw_directory in os.environ.get("PATH", "").split(os.pathsep):
        if not raw_directory:
            continue
        directory = Path(raw_directory)
        if not directory.is_absolute():
            continue
        try:
            resolved_directory = directory.resolve(strict=True)
        except OSError:
            continue
        if resolved_directory.is_relative_to(repository_boundary):
            continue
        for executable_name in executable_names:
            candidate = resolved_directory / executable_name
            if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
                return str(candidate.resolve())
    raise RuntimeError("could not find Git in a trusted absolute PATH directory")


def _read_git_diff(
    staged: bool,
    revision: str | None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    timeout: int = DEFAULT_GIT_TIMEOUT,
) -> str:
    command = [
        _find_git(),
        "-c",
        "core.fsmonitor=false",
        "diff",
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
    ]
    if staged:
        command.append("--cached")
    if revision:
        command.append(revision)
    environment = os.environ.copy()
    environment["GIT_PAGER"] = "cat"
    environment["GIT_OPTIONAL_LOCKS"] = "0"
    environment["GIT_CONFIG_NOSYSTEM"] = "1"
    environment["GIT_CONFIG_GLOBAL"] = os.devnull
    with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
        try:
            completed = subprocess.run(
                command,
                stdout=stdout_file,
                stderr=stderr_file,
                timeout=timeout,
                check=False,
                shell=False,
                env=environment,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(f"git diff exceeded the {timeout}-second timeout") from error

        stdout_file.seek(0, os.SEEK_END)
        output_size = stdout_file.tell()
        if output_size > max_bytes:
            raise InputLimitError(
                f"git diff exceeds the {max_bytes}-byte input limit"
            )
        if completed.returncode != 0:
            stderr_file.seek(0)
            message = stderr_file.read(65_536).decode("utf-8", errors="replace").strip()
            raise RuntimeError(message or "git diff failed")
        stdout_file.seek(0)
        return stdout_file.read(max_bytes + 1).decode("utf-8", errors="replace")


def _decode_limited(data: bytes, max_bytes: int, label: str) -> str:
    if len(data) > max_bytes:
        raise InputLimitError(f"{label} exceeds the {max_bytes}-byte input limit")
    return data.decode("utf-8", errors="replace")


def _read_stdin(max_bytes: int) -> str:
    binary_stream = getattr(sys.stdin, "buffer", None)
    if binary_stream is not None:
        return _decode_limited(binary_stream.read(max_bytes + 1), max_bytes, "stdin")
    text = sys.stdin.read(max_bytes + 1)
    if len(text.encode("utf-8")) > max_bytes:
        raise InputLimitError(f"stdin exceeds the {max_bytes}-byte input limit")
    return text


def _read_file(path: Path, max_bytes: int) -> str:
    with path.open("rb") as source_file:
        data = source_file.read(max_bytes + 1)
    return _decode_limited(data, max_bytes, str(path))


def _read_source(args: argparse.Namespace) -> str:
    if args.source == "-":
        return _read_stdin(args.max_bytes)
    if args.source:
        return _read_file(Path(args.source), args.max_bytes)
    return _read_git_diff(
        args.staged,
        args.revision,
        max_bytes=args.max_bytes,
        timeout=args.git_timeout,
    )


def _write_output(path: Path, output: str, force: bool) -> None:
    if not force:
        with path.open("x", encoding="utf-8", newline="") as output_file:
            output_file.write(output)
        return

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as output_file:
            temporary_path = Path(output_file.name)
            output_file.write(output)
            output_file.flush()
            os.fsync(output_file.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.revision:
        _validate_revision(parser, args.revision)
    if args.source and (args.staged or args.revision):
        parser.error("source cannot be combined with --staged or --revision")
    if args.source and args.trust_repository:
        parser.error("--trust-repository applies only to Git mode")
    if not args.source and not args.trust_repository:
        parser.error(
            "Git mode can run repository-configured filters; pass "
            "--trust-repository only for a repository you trust"
        )
    if args.force and not args.output:
        parser.error("--force requires --output")
    try:
        source = _read_source(args)
    except (OSError, RuntimeError) as error:
        print(f"earpatch: {visible_text(str(error))}", file=sys.stderr)
        return 3

    try:
        patch = parse_patch(source)
    except PatchParseError as error:
        print(f"earpatch: {visible_text(str(error))}", file=sys.stderr)
        return 5
    if args.format == "json":
        output = render_json(patch)
    elif args.format == "html":
        output = render_html(patch)
    else:
        output = render_text(patch, verbosity=args.verbosity)

    try:
        if args.output:
            _write_output(args.output, output, args.force)
        else:
            sys.stdout.write(output)
    except OSError as error:
        print(f"earpatch: {visible_text(str(error))}", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
