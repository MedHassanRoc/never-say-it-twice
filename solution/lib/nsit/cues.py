"""Cues: does a user prompt look like it states a rule or a decision?

Soft signal only: a hit adds a nudge, and at most one Stop block. Words inside
code (fenced or `inline`) don't count.
"""

from __future__ import annotations

import re

CUES = re.compile(
    r"(?i)\b(always|never|from now on|we(?:'ve| have)? decided|until|instead of)\b")
_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def find_cue(prompt: str) -> str | None:
    """The first cue in the prompt outside code, lowercased, or None."""
    match = CUES.search(_CODE.sub(" ", prompt or ""))
    return match.group(1).lower() if match else None
