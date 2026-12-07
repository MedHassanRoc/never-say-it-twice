"""Rules a person wrote by hand in CLAUDE.md, such as "Never run `npm install`, use `pnpm`".

A line with never / don't / do not followed by a backticked command becomes a
user rule with a Bash trigger on that command: the first backticked span after
the negation, so "use `pnpm` instead" later on the line is left alone. Lines
like "never forget to run `make lint`" are not bans and are skipped, and so are
backticked paths.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")
_NEGATION = re.compile(r"(?i)(?<![\w-])(never|don't|dont|do not)(?![\w-])")
_NOT_A_BAN = re.compile(r"(?i)^\W*(?:\w+\W+){0,2}?(forget|skip|omit|miss|neglect|fail)\b")
_SPAN = re.compile(r"`([^`\n]+)`")
_LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _command(line: str) -> str | None:
    """The banned command on a line, or None."""
    neg = _NEGATION.search(line)
    if not neg:
        return None
    after = line[neg.end():]
    if _NOT_A_BAN.match(after):
        return None
    span = _SPAN.search(after)
    if not span:
        return None
    command = " ".join(span.group(1).split())
    if not command or (" " not in command and "/" in command):
        return None  # a path, not a command
    return command


def claude_md_rules(project: Path) -> list[dict[str, Any]]:
    """User rules from the project's CLAUDE.md files, with stable ids md-xxxxxx."""
    rules = []
    for name in FILES:
        try:
            lines = (project / name).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for raw in lines:
            command = _command(raw)
            if not command:
                continue
            text = _LIST_MARK.sub("", raw).strip()
            digest = hashlib.sha256(f"{name}\n{text}".encode()).hexdigest()[:6]
            rules.append({"id": f"md-{digest}", "kind": "rule", "text": text,
                          "why": f"written in {name}", "who": name, "told_by": name,
                          "source": "user", "trigger": {"tool": "Bash", "prefix": command}})
    return rules


def with_claude_md(records: list[dict[str, Any]], project: Path) -> list[dict[str, Any]]:
    """Kept records plus CLAUDE.md rules whose command no kept record already covers."""
    covered = {(r.get("trigger") or {}).get("prefix") for r in records}
    return records + [r for r in claude_md_rules(project) if r["trigger"]["prefix"] not in covered]


def clean(line: str) -> str:
    """A line without its list marker, whitespace collapsed: how lines are compared."""
    return " ".join(_LIST_MARK.sub("", line).split())


def instruction_lines(project: Path) -> list[tuple[str, int, str]]:
    """(file, line number, cleaned text) for every non-empty, non-heading line of the
    project's CLAUDE.md files."""
    out = []
    for name in FILES:
        try:
            lines = (project / name).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for number, raw in enumerate(lines, 1):
            text = clean(raw)
            if text and not text.startswith("#"):
                out.append((name, number, text))
    return out


def find_line(project: Path, line: str) -> tuple[str, int] | None:
    """Where a line still is in the CLAUDE.md files, or None if it's gone."""
    wanted = clean(line)
    for name, number, text in instruction_lines(project):
        if text == wanted:
            return name, number
    return None
