"""Shared plumbing for the hook handlers: read the hook JSON, run, print, fail open.

Any exception in a handler ends in exit 0 with no output: a bug in this plugin
must never block a session. A one-line note goes to stderr, which Claude Code
shows only in debug output.
"""

from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable


def run(handler: Callable[[dict[str, Any]], dict[str, Any] | None]) -> None:
    """Call handler with the hook input and print what it returns, as JSON."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        out = handler(data if isinstance(data, dict) else {})
        if out:
            sys.stdout.write(json.dumps(out))
    except Exception as exc:  # noqa: BLE001 - fail open, by design
        sys.stderr.write(f"never-say-it-twice: {type(exc).__name__}: {exc}\n")
    sys.exit(0)


def project_dir(data: dict[str, Any]) -> Path:
    """The project root: CLAUDE_PROJECT_DIR if Claude Code set it, else the hook's cwd."""
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())


def git_user(project: Path) -> str:
    """git user.name for the project, or "user"."""
    try:
        out = subprocess.run(["git", "-C", str(project), "config", "user.name"],
                             capture_output=True, text=True, timeout=2, check=False)
        return out.stdout.strip() or "user"
    except (OSError, subprocess.SubprocessError):
        return "user"


def now() -> str:
    """UTC time, to the second: 2026-12-04T18:30:00Z."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def context(event: str, text: str) -> dict[str, Any]:
    """Hook output that adds text to Claude's context."""
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
