"""PreToolUse: bring a kept rule up at the moment a tool call touches it, and block
a user's rule the second time it is broken.

Only rules and decisions whose quote was verified (source "user") can block.
Lessons and Claude's own records are context only. The violation log keeps the
record id and the time, never the command.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

from nsit import instructions, store, triggers

ENFORCED_KINDS = ("rule", "decision")


def describe(record: dict[str, Any]) -> str:
    who = record.get("who") or record.get("told_by") or "user"
    return f"{record['id']} ({record['kind']}, from {who}): {record['text']} Why: {record['why']}"


def enforced(record: dict[str, Any]) -> bool:
    return record.get("source") == "user" and record.get("kind") in ENFORCED_KINDS


def _output(**fields: Any) -> dict[str, Any]:
    return {"hookSpecificOutput": dict(hookEventName="PreToolUse", **fields)}


def decide(found: list[dict[str, Any]], violations: dict[str, list[str]], when: str) -> dict[str, Any]:
    """Log a violation for each enforced record hit, then allow with context or deny.

    Never sets "allow": the user's own permission settings still decide.
    """
    broken_before = [r for r in found if enforced(r) and violations.get(r["id"])]
    for r in found:
        if enforced(r):
            violations.setdefault(r["id"], []).append(when)
    if broken_before:
        lines = [f"{describe(r)} Already broken {len(violations[r['id']]) - 1} time(s)."
                 for r in broken_before]
        ends = []
        for r in broken_before:
            if r["id"].startswith("md-"):
                ends.append(f"for {r['id']}, ask the user to change that line of {r['who']}")
            else:
                ends.append(f'for {r["id"]}, ask the user, then end it with an nsit line '
                            f'{{"op":"expire","id":"{r["id"]}","why":"..."}}')
        reason = ("Blocked by never-say-it-twice: this breaks a rule the user set.\n" + "\n".join(lines)
                  + "\nDo it the way the rule says instead. If the rule no longer applies: "
                  + "; ".join(ends) + ".")
        ids = ", ".join(r["id"] for r in broken_before)
        out = _output(permissionDecision="deny", permissionDecisionReason=reason)
        # Claude Code labels any PreToolUse block "hook error"; this line tells the user why.
        out["systemMessage"] = (f"never-say-it-twice blocked this call: it breaks {ids} again "
                                f"({broken_before[0]['text']})")
        return out
    notes = [describe(r) + (" Next time this is blocked." if enforced(r) else "") for r in found]
    return _output(additionalContext="never-say-it-twice: this call touches a kept rule.\n" + "\n".join(notes))


def pre_tool_use(data: dict[str, Any], project: Path, today: datetime.date, when: str
                 ) -> dict[str, Any] | None:
    """The PreToolUse answer for one tool call, or None if no kept rule is touched."""
    path = store.store_path(project)
    memory, error = store.load(path)
    if error or not memory:
        return None
    tool, tool_input = data.get("tool_name", ""), data.get("tool_input") or {}
    def everything(m: dict[str, Any]) -> dict[str, Any]:
        return {"records": instructions.with_claude_md(m.get("records", []), project)}

    found = triggers.hits(everything(memory), tool, tool_input, project, today)
    if not found:
        return None
    if not any(enforced(r) for r in found):
        return decide(found, {}, when)

    def change(fresh: dict[str, Any]) -> dict[str, Any]:
        # Read the counts again under the lock: parallel tool calls may run at once.
        again = triggers.hits(everything(fresh), tool, tool_input, project, today)
        return decide(again, fresh.setdefault("violations", {}), when)

    out, error = store.update(path, change)
    return out if not error else decide(found, {}, when)
