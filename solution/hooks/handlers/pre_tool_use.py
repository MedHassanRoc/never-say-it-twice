"""PreToolUse: kept rules whose trigger this tool call hits (see nsit.guard)."""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import guard, hook


def handle(data):
    return guard.pre_tool_use(data, hook.project_dir(data), datetime.date.today(), hook.now())


if __name__ == "__main__":
    hook.run(handle)
