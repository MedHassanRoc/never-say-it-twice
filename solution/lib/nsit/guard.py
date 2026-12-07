"""PreToolUse: bring a kept rule up at the moment a tool call touches it."""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

from nsit import store, triggers


def describe(record: dict[str, Any]) -> str:
    who = record.get("who") or record.get("told_by") or "user"
    return f"{record['id']} ({record['kind']}, from {who}): {record['text']} Why: {record['why']}"


def pre_tool_use(data: dict[str, Any], project: Path, today: datetime.date) -> dict[str, Any] | None:
    """additionalContext naming every kept rule this call touches. Never sets "allow":
    the user's own permission settings still decide."""
    memory, error = store.load(store.store_path(project))
    if error or not memory:
        return None
    found = triggers.hits(memory, data.get("tool_name", ""), data.get("tool_input") or {}, project, today)
    if not found:
        return None
    text = "never-say-it-twice: this call touches a kept rule.\n" + "\n".join(describe(r) for r in found)
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}
