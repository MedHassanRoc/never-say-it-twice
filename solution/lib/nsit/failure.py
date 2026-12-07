"""PostToolUseFailure on Bash: nudge Claude to keep a lesson once it finds the right way.

Nothing is stored here, and the command's output is never read or repeated:
the nudge names only a short command prefix to use as the lesson's trigger.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

from nsit import store, triggers


def suggested_prefix(command: str) -> str | None:
    """The tool and its subcommand (`npm test`, `make build`), or the tool alone when
    the next word is a flag or a path (`pytest`)."""
    parts = triggers.command_parts(command)
    if not parts:
        return None
    words = parts[-1].split()  # in `cd x && npm test` the last part is the one that ran last
    if len(words) > 1 and words[1][:1].isalpha() and "/" not in words[1] and "." not in words[1]:
        return " ".join(words[:2])
    return words[0]


def post_tool_use_failure(data: dict[str, Any], project: Path, today: datetime.date
                          ) -> dict[str, Any] | None:
    """additionalContext asking for a lesson, unless a kept record already covers the command."""
    if data.get("tool_name") != "Bash" or data.get("is_interrupt"):
        return None
    command = (data.get("tool_input") or {}).get("command", "")
    prefix = suggested_prefix(command)
    if not prefix:
        return None
    memory, error = store.load(store.store_path(project))
    if memory and not error and triggers.hits(memory, "Bash", {"command": command}, project, today):
        return None  # PreToolUse already showed the kept rule for this command
    text = ("never-say-it-twice: this command failed. Once you find how this project really does it, "
            "end your reply with an nsit lesson: what works, why, and "
            f'"trigger":{{"tool":"Bash","prefix":"{prefix}"}}, so the next session gets it '
            "before running this again. If it was a one-off (typo, flaky network), keep nothing.")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUseFailure", "additionalContext": text}}
