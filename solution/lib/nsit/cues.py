"""Cues: does a user prompt look like it states a rule or a decision?

Soft signal only: a hit adds a nudge, and at most one Stop block. Only whole
words count: not inside code (fenced or `inline`), paths, file names or
hyphenated names (never-say-it-twice, src/never/, always.py, until_done).
"""

from __future__ import annotations

import re

CUES = re.compile(
    r"(?i)(?<![\w./\\~-])"
    r"(always|never|from now on|we(?:'ve| have)? decided|until|instead of)"
    r"(?![\w/\\-])(?!\.\w)")
_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def find_cue(prompt: str) -> str | None:
    """The first cue in the prompt outside code, lowercased, or None."""
    match = CUES.search(_CODE.sub(" ", prompt or ""))
    return match.group(1).lower() if match else None
