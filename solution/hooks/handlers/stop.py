"""Stop: keep the records of Claude's nsit block (see nsit.capture)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import capture, hook


def handle(data):
    project = hook.project_dir(data)
    return capture.stop(data, project, hook.git_user(project), hook.now())


if __name__ == "__main__":
    hook.run(handle)
