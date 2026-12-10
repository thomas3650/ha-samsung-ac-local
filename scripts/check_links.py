# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Check the links, `@path` imports and anchors in the repo's Markdown docs.

Usage: `uv run --script scripts/check_links.py [ROOT]`, from the repo root; `scripts/check` runs it.

Reads `AGENTS.md`, `CLAUDE.md`, `README.md`, every `docs/**/*.md` except `docs/superpowers/`, and
the repo's skills (`skills/**/*.md`, `.agents/skills/**/*.md`, `.claude/skills/**/*.md`). Specs and
plans are snapshots, never edited after merge, so a link a later rename breaks there stays as it
was. It fails on a relative link or an `@<path>` line whose target does not exist, on a `#fragment`
that matches no heading (GitHub's slugs) and no `<a id="…">` in the target Markdown file, and on an
`<a id="…">` defined twice in one file. Links with a scheme (`https:`, `mailto:` …) and anything in
a fenced code block or an inline code span are skipped. Prints each problem as `path:line: message`
and exits 1 if there is one.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote

FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
CODE_SPAN = re.compile(r"`[^`]*`")
LINK = re.compile(r"\]\(\s*(?:<([^>]+)>|([^)\s]+))(?:\s+\"[^\"]*\")?\s*\)")
IMPORT = re.compile(r"^@([^\[\s]\S*)$")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
ANCHOR = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"")
MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
TAG = re.compile(r"<[^>]+>")


def markdown_files(root: Path) -> list[Path]:
    """Return the Markdown files to check."""
    files = [root / "AGENTS.md", root / "CLAUDE.md", root / "README.md"]
    docs = root / "docs"
    files += sorted(p for p in docs.rglob("*.md") if p.relative_to(docs).parts[0] != "superpowers")
    for skills in (root / "skills", root / ".agents" / "skills", root / ".claude" / "skills"):
        files += sorted(skills.rglob("*.md"))
    return [path for path in files if path.is_file()]


def closes(match: re.Match[str], opened: str) -> bool:
    """Whether a fence line closes the fence that `opened` began."""
    marks = match.group(1)
    return marks[0] == opened[0] and len(marks) >= len(opened) and not match.group(2).strip()


def lines_outside_fences(text: str) -> Iterator[tuple[int, str]]:
    """Yield (line number, line) for each line outside a fenced code block."""
    opened = ""  # the fence's marks while inside one
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if not opened:
            if match:
                opened = match.group(1)
            else:
                yield number, line
        # Only the same mark, at least as long and with nothing after it, closes the fence.
        elif match and closes(match, opened):
            opened = ""


def slug(heading: str) -> str:
    """GitHub's anchor for a heading: lowercase, punctuation dropped, spaces to hyphens."""
    # Code spans are kept as they are; outside them, a link is its text and HTML tags go.
    parts = re.split(r"(`[^`]*`)", heading)
    text = "".join(
        part.strip("`") if part.startswith("`") else TAG.sub("", MD_LINK.sub(r"\1", part))
        for part in parts
    )
    text = text.strip().lower()
    return "".join(c for c in text if c.isalnum() or c in " -_").replace(" ", "-")


def exists(path: Path, root: Path | None = None) -> bool:
    """Whether the path exists with this exact case, as on Linux CI and GitHub, also on macOS."""
    current = Path(os.path.abspath(path))
    if not current.exists():
        return False
    start = Path(os.path.abspath(root)) if root is not None else None
    if start is not None and current.is_relative_to(start):
        walked = start
        parts = current.relative_to(start).parts
    else:
        walked = Path(current.anchor)
        parts = current.parts[1:]
    for part in parts:
        try:
            names = os.listdir(walked)
        except OSError:
            return False
        if part not in names:
            return False
        walked /= part
    return True


def anchors(text: str) -> tuple[set[str], list[tuple[int, str]]]:
    """Return a file's anchors, and each `<a id>` it defines a second time, with its line."""
    found: set[str] = set()
    seen_slugs: dict[str, int] = {}
    ids: set[str] = set()
    twice: list[tuple[int, str]] = []
    for number, line in lines_outside_fences(text):
        if match := HEADING.match(line):
            base = slug(match.group(1))
            count = seen_slugs.get(base, 0)
            seen_slugs[base] = count + 1
            found.add(base if count == 0 else f"{base}-{count}")
        for anchor in ANCHOR.findall(CODE_SPAN.sub("", line)):
            if anchor in ids:
                twice.append((number, anchor))
            ids.add(anchor)
            found.add(anchor)
    return found, twice


def targets(text: str) -> Iterator[tuple[int, str]]:
    """Yield (line number, target) for each link and import outside code."""
    for number, line in lines_outside_fences(text):
        if match := IMPORT.match(line.strip()):
            yield number, match.group(1)
            continue
        for link in LINK.finditer(CODE_SPAN.sub("", line)):
            yield number, unquote(link.group(1) or link.group(2))


def problems_in(path: Path, root: Path, cache: dict[Path, set[str]]) -> Iterator[str]:
    """Yield a message for each problem in one file."""
    text = path.read_text(encoding="utf-8")
    name = path.relative_to(root).as_posix()
    own, twice = anchors(text)
    cache[path.resolve()] = own
    for number, anchor in twice:
        yield f"{name}:{number}: anchor {anchor} is defined twice"
    for number, target in targets(text):
        if SCHEME.match(target):
            continue
        relative, _, fragment = target.partition("#")
        written = path.parent / relative if relative else path
        if not exists(written, root):
            yield f"{name}:{number}: {relative} does not exist"
            continue
        file = written.resolve()
        if not fragment or file.suffix != ".md" or not file.is_file():
            continue
        if file not in cache:
            cache[file] = anchors(file.read_text(encoding="utf-8"))[0]
        if fragment not in cache[file]:
            yield f"{name}:{number}: no anchor #{fragment} in {relative or name}"


def check(root: Path) -> list[str]:
    """Return every problem in the repo's docs, in file and line order."""
    cache: dict[Path, set[str]] = {}
    return [problem for path in markdown_files(root) for problem in problems_in(path, root, cache)]


def main(argv: list[str]) -> int:
    """Check every file; return 1 if there is a problem."""
    problems = check(Path(argv[1]) if len(argv) > 1 else Path())
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
