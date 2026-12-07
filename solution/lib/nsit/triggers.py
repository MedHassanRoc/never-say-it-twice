"""Triggers: does a tool call touch a kept rule?

A trigger is either an anchored Bash command prefix ({"tool":"Bash","prefix":"npm install"})
or a path glob for file edits ({"tool":"Edit|Write","glob":"src/legacy/**"}).
A record whose `until` is already met never matches.
"""

from __future__ import annotations

import datetime
import fnmatch
import os
import re
from pathlib import Path
from typing import Any

EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# Words in front of the real command that don't change what it is.
_NOISE = re.compile(r"^(?:(?:[A-Za-z_][A-Za-z0-9_]*=\S*|sudo|command|exec|time)\s+)+")


def until_met(until: dict[str, str] | None, project: Path, today: datetime.date) -> bool:
    """True if the record's end condition is met. Only the cheap ones are checked here
    (date, exists, gone); merged and tag are git checks, left to SessionStart."""
    if not until:
        return False
    (key, arg), = until.items()
    if key == "date":
        try:
            return today > datetime.datetime.strptime(arg, "%Y-%m-%d").date()
        except ValueError:
            return False
    if key == "exists":
        return (project / arg).exists()
    if key == "gone":
        return not (project / arg).exists()
    return False


def split_command(command: str) -> list[str]:
    """Split on && || ; | & and newlines outside quotes. Text in quotes stays whole,
    so `echo "a && npm install"` is one part."""
    parts, current, quote, i = [], [], None, 0
    text = command or ""
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < len(text):
                current.append(text[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
            current.append(c)
        elif c == "\\" and i + 1 < len(text):
            current.append(text[i:i + 2])
            i += 1
        elif c in "'\"":
            quote = c
            current.append(c)
        elif c in ";|&\n":
            parts.append("".join(current))
            current = []
            if text[i:i + 2] in ("&&", "||"):
                i += 1
        else:
            current.append(c)
        i += 1
    parts.append("".join(current))
    return parts


def command_parts(command: str) -> list[str]:
    """Each simple command, whitespace collapsed, without ( { ) } around it and without
    leading VAR=x / sudo / command / exec / time."""
    out = []
    for part in split_command(command):
        part = " ".join(part.split()).lstrip("({ ").rstrip(")} ")
        part = _NOISE.sub("", part)
        if part:
            out.append(part)
    return out


def prefix_matches(part: str, prefix: str) -> bool:
    """Anchored, whole words: "npm install" matches "npm install x", not "npm installer"."""
    return part == prefix or part.startswith(prefix + " ")


def relative_path(path: str, project: Path) -> str | None:
    """The path relative to the project, with / separators, or None if outside it."""
    if not path:
        return None
    full = Path(path) if os.path.isabs(path) else project / path
    try:
        rel = os.path.relpath(os.path.normpath(str(full)), os.path.normpath(str(project)))
    except ValueError:
        return None
    if rel == ".." or rel.startswith(".." + os.sep):
        return None
    return rel.replace(os.sep, "/")


def glob_matches(rel: str, glob: str) -> bool:
    """fnmatch, where "dir/**" also matches anything below dir."""
    if glob.startswith("./"):
        glob = glob[2:]
    if fnmatch.fnmatchcase(rel, glob):
        return True
    return glob.endswith("/**") and (rel == glob[:-3] or rel.startswith(glob[:-2]))


def matches(record: dict[str, Any], tool: str, tool_input: dict[str, Any], project: Path) -> bool:
    """True if this tool call hits the record's trigger."""
    trigger = record.get("trigger")
    if not trigger:
        return False
    if trigger["tool"] == "Bash" and tool == "Bash":
        return any(prefix_matches(p, trigger["prefix"])
                   for p in command_parts(tool_input.get("command", "")))
    if trigger["tool"] == "Edit|Write" and tool in EDIT_TOOLS:
        rel = relative_path(tool_input.get("file_path") or tool_input.get("notebook_path") or "", project)
        return rel is not None and glob_matches(rel, trigger["glob"])
    return False


def hits(memory: dict[str, Any], tool: str, tool_input: dict[str, Any], project: Path,
         today: datetime.date) -> list[dict[str, Any]]:
    """Active records whose trigger this tool call hits."""
    return [r for r in memory.get("records", [])
            if not until_met(r.get("until"), project, today) and matches(r, tool, tool_input, project)]
