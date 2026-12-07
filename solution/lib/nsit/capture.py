"""Stop: turn the nsit block of Claude's last reply into kept records.

Steps for each record: validate, check the quote against what the user really
wrote (source "user" or "claude"), redact, apply to memory.json, render the
rules files. Then decide whether to ask Claude once more.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from nsit import records, redact, render, store, transcript
from nsit.cues import find_cue


def prepare(rec: dict[str, Any], users: list[str], literals: set[str], who: str
            ) -> tuple[dict[str, Any] | None, str | None]:
    """Quote check then redaction for one valid record. Returns (record, None) or (None, reason)."""
    if rec.get("op"):
        return rec, None
    rec = dict(rec)
    if transcript.quote_matches(rec.get("quote"), users):
        rec["source"] = "user"
        rec["told_by"] = who
    else:
        rec.pop("quote", None)  # an unverified quote is not kept as the user's words
        rec["source"] = "claude"
        rec["told_by"] = "claude"
    rec.setdefault("who", rec["told_by"])
    return redact.redact_record(rec, literals)


def stop(data: dict[str, Any], project: Path, who: str, when: str) -> dict[str, Any] | None:
    """The Stop hook's answer: what was kept (systemMessage) and, at most once, a block."""
    message = data.get("last_assistant_message") or ""
    users = transcript.user_messages(data.get("transcript_path"))
    parsed = records.parse(message)
    literals = redact.env_values(project)

    problems, ready = [], []
    for p in parsed:
        rec, reason = p.record, p.reason
        if rec:
            rec, reason = prepare(rec, users, literals, who)
        if rec:
            ready.append(rec)
        else:
            problems.append(f"{reason}: {redact.redact(p.line, literals)[:120]}")

    notes = []
    if ready:
        path = store.store_path(project)

        def change(memory: dict[str, Any]) -> list[str]:
            results = records.apply(memory, ready, when, who)
            render.render(memory, project)
            return results

        results, error = store.update(path, change)
        if error:
            return {"systemMessage": f"never-say-it-twice kept nothing: {error}"}
        for rec, result in zip(ready, results):
            text = rec.get("text") or rec.get("why", "")
            notes.append(f"never-say-it-twice {result}: {text}")

    out: dict[str, Any] = {}
    if notes:
        out["systemMessage"] = "\n".join(notes)
    if data.get("stop_hook_active"):
        return out or None
    reason = None
    if problems:
        reason = ("never-say-it-twice could not keep these nsit lines. Fix and resend only them, "
                  "in a new nsit block:\n" + "\n".join(problems))
    elif not parsed:
        cue = find_cue(users[-1]) if users else None
        if cue:
            reason = (f'The user\'s last message may state a rule or decision (cue: "{cue}"). '
                      "If it does, end with an nsit block for it now. If not, say in one short "
                      "line why nothing needs keeping.")
    if reason:
        out["decision"] = "block"
        out["reason"] = reason
    return out or None
