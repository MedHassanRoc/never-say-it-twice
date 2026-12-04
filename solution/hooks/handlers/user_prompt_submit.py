"""UserPromptSubmit: a soft nudge when the prompt looks like a rule or decision."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import hook
from nsit.cues import find_cue


def handle(data):
    cue = find_cue(data.get("prompt") or "")
    if not cue:
        return None
    return hook.context(
        "UserPromptSubmit",
        f'never-say-it-twice: this message may state a rule or decision (cue: "{cue}"). '
        "If it does, end your reply with an nsit block for it. If not, ignore this note.")


if __name__ == "__main__":
    hook.run(handle)
