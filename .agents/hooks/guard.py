#!/usr/bin/env python3
"""Antigravity PreToolUse guard enforcing the repo's local safety rules.

Blocks pushing to `main`, bypassing git/pre-commit hooks (`--no-verify`, `-n`, `SKIP=`,
`-c core.hooksPath=...`), and reading `.env` files (except `.env.example`), `local/`, or
`captures/`. Returns `{"decision": "allow"}` for all other calls so Antigravity's default
policy applies.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SEPARATORS = {";", "&&", "||", "|", "&", "\n", "(", ")"}
SHELL_PREFIXES = {"{", "}", "!", "then", "do", "else", "elif", "time", "exec"}
ENV_VALUE_FLAGS = {"-u", "-C", "--unset", "--chdir"}
GIT_GLOBAL_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix"}
PUSH_VALUE_FLAGS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
COMMIT_LONG_VALUE_FLAGS = {
    "--message",
    "--file",
    "--reuse-message",
    "--reedit-message",
    "--fixup",
    "--squash",
    "--author",
    "--date",
    "--template",
    "--cleanup",
    "--trailer",
    "--pathspec-from-file",
}
COMMIT_SHORT_VALUE_LETTERS = set("mFCct")
COMMIT_SHORT_OPTIONAL_LETTERS = set("uS")
PROTECTED_BRANCHES = {"main", "refs/heads/main"}
FORBIDDEN_DIRS = {"local", "captures"}
PATH_ARG_KEYS = ("Path", "AbsolutePath", "TargetFile", "path", "file_path")


def deny(reason: str) -> dict[str, str]:
    return {"decision": "deny", "reason": reason}


def allow() -> dict[str, str]:
    return {"decision": "allow"}


def split_segments(command: str) -> list[list[str]]:
    """Split a shell command line into segments separated by shell control operators."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|\n()")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()

    segments: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        if token in SEPARATORS:
            if current:
                segments.append(current)
                current = []
        else:
            current.append(token)
    if current:
        segments.append(current)
    return segments


def check_git_push(args: list[str]) -> str | None:
    positionals: list[str] = []
    skip_next = False
    after_double_dash = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if after_double_dash:
            positionals.append(arg)
            continue
        if arg == "--":
            after_double_dash = True
            continue
        if arg == "--no-verify":
            return "Bypassing pre-push hooks with --no-verify is not allowed."
        if arg in ("--all", "--mirror"):
            return "Pushing all refs or mirroring can push main; push a feature branch instead."
        if arg in PUSH_VALUE_FLAGS:
            skip_next = True
            continue
        if arg.startswith("-"):
            continue
        positionals.append(arg)

    # positionals[0] is the remote when >= 2 positionals are present; refspecs follow.
    refspecs = positionals[1:] if len(positionals) >= 2 else positionals
    for spec in refspecs:
        cleaned = spec.lstrip("+")
        src, sep, dst = cleaned.partition(":")
        if sep:
            if src in PROTECTED_BRANCHES or dst in PROTECTED_BRANCHES:
                return "Pushing to main is not allowed; open a PR instead."
        elif cleaned in PROTECTED_BRANCHES:
            return "Pushing to main is not allowed; open a PR instead."
    return None


def check_git_commit(args: list[str]) -> str | None:
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg == "--":
            break
        if arg == "--no-verify":
            return "Bypassing pre-commit hooks with --no-verify is not allowed."
        if arg in COMMIT_LONG_VALUE_FLAGS:
            skip_next = True
            continue
        if arg.startswith("--"):
            continue
        if arg.startswith("-") and len(arg) > 1:
            letters = arg[1:]
            for idx, letter in enumerate(letters):
                if letter == "n":
                    return "Bypassing pre-commit hooks with -n is not allowed."
                if letter in COMMIT_SHORT_VALUE_LETTERS:
                    if idx == len(letters) - 1:
                        skip_next = True
                    break
                if letter in COMMIT_SHORT_OPTIONAL_LETTERS:
                    break
    return None


def check_segment(tokens: list[str]) -> str | None:
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in SHELL_PREFIXES:
            idx += 1
            continue
        if tok in ("env", "export", "command"):
            idx += 1
            while idx < len(tokens) and tokens[idx].startswith("-"):
                flag = tokens[idx]
                idx += 1
                if tok == "env" and flag in ENV_VALUE_FLAGS and idx < len(tokens):
                    idx += 1
            continue
        if ENV_ASSIGN.match(tok):
            if tok.startswith("SKIP="):
                return "Bypassing hooks with SKIP= is not allowed."
            idx += 1
            continue
        break

    if idx >= len(tokens) or Path(tokens[idx]).name != "git":
        return None

    idx += 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "-c" and idx + 1 < len(tokens):
            if tokens[idx + 1].lower().startswith("core.hookspath="):
                return "Overriding core.hooksPath to bypass hooks is not allowed."
            idx += 2
            continue
        if tok.startswith("-c") and tok[2:].lower().startswith("core.hookspath="):
            return "Overriding core.hooksPath to bypass hooks is not allowed."
        if tok in GIT_GLOBAL_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        break

    if idx >= len(tokens):
        return None
    subcommand = tokens[idx]
    rest = tokens[idx + 1 :]
    if subcommand == "push":
        return check_git_push(rest)
    if subcommand == "commit":
        return check_git_commit(rest)
    return None


def check_command(command: str) -> str | None:
    for segment in split_segments(command):
        if reason := check_segment(segment):
            return reason
    return None


def is_forbidden_path(raw_path: str, cwd: str | None) -> str | None:
    base = Path(cwd) if cwd else Path.cwd()
    raw = Path(raw_path).expanduser()
    joined = raw if raw.is_absolute() else base / raw

    norm_joined = Path(os.path.normpath(str(joined)))
    norm_base = Path(os.path.normpath(str(base)))
    pairs: list[tuple[Path, Path]] = [(norm_joined, norm_base)]
    with contextlib.suppress(OSError):
        pairs.append((joined.resolve(), base.resolve()))

    for candidate, base_dir in pairs:
        name = candidate.name.lower()
        if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
            return f"Reading {candidate.name} is forbidden by the repo's hard rules."
        try:
            parts_to_check = candidate.relative_to(base_dir).parts
        except ValueError:
            parts_to_check = candidate.parts
            if tuple(p.lower() for p in parts_to_check[:3]) == ("/", "usr", "local"):
                parts_to_check = parts_to_check[3:]
        if any(part.lower() in FORBIDDEN_DIRS for part in parts_to_check):
            return "Reading files under local/ or captures/ is forbidden by the repo's hard rules."
    return None


def resolve_base_dir(payload: dict[str, Any]) -> str | None:
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd:
        return cwd
    workspaces = payload.get("workspacePaths")
    if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str):
        return workspaces[0]
    return None


def evaluate(payload: dict[str, Any]) -> dict[str, str]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return allow()
    name = tool_call.get("name", "")
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return allow()

    if name == "run_command":
        command = args.get("CommandLine") or args.get("command") or ""
        if isinstance(command, str) and (reason := check_command(command)):
            return deny(reason)
    elif name in ("read_file", "view_file"):
        base_dir = resolve_base_dir(payload)
        for key in PATH_ARG_KEYS:
            value = args.get(key)
            if isinstance(value, str) and value and (reason := is_forbidden_path(value, base_dir)):
                return deny(reason)
    return allow()


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read())
    except json.JSONDecodeError:
        sys.stdout.write(json.dumps(deny("Guard hook received invalid JSON payload.")) + "\n")
        return 0
    if not isinstance(payload, dict):
        sys.stdout.write(json.dumps(deny("Guard hook expected a JSON object payload.")) + "\n")
        return 0
    sys.stdout.write(json.dumps(evaluate(payload)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
