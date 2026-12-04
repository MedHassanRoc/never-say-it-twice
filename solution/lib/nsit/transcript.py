"""Transcript: what the user really wrote this session, to check a record's quote.

Claude Code's transcript is JSON lines. A user's own message is a "user" entry
whose content is a string or text parts; tool results, meta entries and entries
from another origin are not the user's words. Hook context is stored as
separate "attachment" entries, so it never counts.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_NON_WORD = re.compile(r"[\W_]+")


def normalize(text: str) -> str:
    """Case, punctuation and spacing ignored: 'We use PNPM, here!' -> 'we use pnpm here'."""
    return _NON_WORD.sub(" ", (text or "").casefold()).strip()


def _user_text(entry: dict) -> str | None:
    if entry.get("type") != "user" or entry.get("isMeta") or "toolUseResult" in entry:
        return None
    origin = entry.get("origin")
    if isinstance(origin, dict) and origin.get("kind") != "human":
        return None
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text"]
        return "\n".join(parts) if parts else None
    return None


def user_messages(path: str | Path | None) -> list[str]:
    """The user's own messages in the transcript, oldest first. Unreadable lines are skipped."""
    if not path:
        return []
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    messages = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        text = _user_text(entry) if isinstance(entry, dict) else None
        if text:
            messages.append(text)
    return messages


def quote_matches(quote: str | None, messages: list[str]) -> bool:
    """True if the normalized quote is part of one of the normalized messages."""
    q = normalize(quote or "")
    return bool(q) and any(q in normalize(m) for m in messages)
