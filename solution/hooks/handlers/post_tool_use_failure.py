"""PostToolUseFailure: nudge for a lesson after a failed Bash command (see nsit.failure)."""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import failure, hook


def handle(data):
    return failure.post_tool_use_failure(data, hook.project_dir(data), datetime.date.today())


if __name__ == "__main__":
    hook.run(handle)
