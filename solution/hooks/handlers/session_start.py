"""SessionStart: tell Claude how to record, end records whose until is met, render the
rules files, and report instruction lines that look stale."""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from nsit import conditions, hook, records, render, store

PROTOCOL = Path(__file__).resolve().parents[2] / "prompts" / "protocol.md"


def expire_and_render(project):
    """Expire records whose until is met and re-render. Returns (notes, error)."""
    path = store.store_path(project)
    memory, error = store.load(path)
    if error or not memory["records"]:
        return [], error
    today = datetime.date.today()
    if not conditions.expire_met(memory, project, today):
        render.render(memory, project)
        return [], None

    def change(fresh):
        ops = conditions.expire_met(fresh, project, today)
        texts = {r["id"]: r["text"] for r in fresh["records"]}
        results = records.apply(fresh, ops, hook.now())
        render.render(fresh, project)
        return [f"never-say-it-twice {res}: {texts.get(op['id'], '')} ({op['why']})"
                for op, res in zip(ops, results)]

    return store.update(path, change)


def handle(data):
    project = hook.project_dir(data)
    text = PROTOCOL.read_text(encoding="utf-8")
    out = {}
    try:
        notes, error = expire_and_render(project)
    except Exception as exc:  # noqa: BLE001 - the protocol still goes out
        notes, error = [], f"{type(exc).__name__}: {exc}"
    if error:
        text += f"\nnever-say-it-twice: {error}"
    if notes:
        text += "\n" + "\n".join(notes)
        out["systemMessage"] = "\n".join(notes)
    out.update(hook.context("SessionStart", text))
    return out


if __name__ == "__main__":
    hook.run(handle)
