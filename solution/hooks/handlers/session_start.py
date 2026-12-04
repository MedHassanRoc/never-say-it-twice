"""SessionStart: tell Claude how to record, and bring the rules files up to date."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import hook, render, store

PROTOCOL = Path(__file__).resolve().parents[2] / "prompts" / "protocol.md"


def handle(data):
    project = hook.project_dir(data)
    memory, error = store.load(store.store_path(project))
    if memory and memory["records"]:
        render.render(memory, project)
    text = PROTOCOL.read_text(encoding="utf-8")
    if error:
        text += f"\nnever-say-it-twice: {error}"
    return hook.context("SessionStart", text)


if __name__ == "__main__":
    hook.run(handle)
