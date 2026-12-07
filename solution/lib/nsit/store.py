"""memory.json: load and save under one lock, with atomic writes.

A memory.json that can't be read is never overwritten: update() returns an
error and leaves the file for a person to look at.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterator

from nsit.records import new_memory

STORE = Path(".claude") / "never-say-it-twice" / "memory.json"


def store_path(project: Path) -> Path:
    return project / STORE


def load(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Read memory.json. A missing file is an empty memory. Returns (memory, None) or (None, error)."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return new_memory(), None
    except OSError as exc:
        return None, f"cannot read {path}: {exc}"
    try:
        data = json.loads(raw)
    except ValueError as exc:
        return None, f"{path} is not valid JSON ({exc}); left as is"
    if not isinstance(data, dict) or not isinstance(data.get("records"), list):
        return None, f"{path} does not look like a never-say-it-twice memory; left as is"
    base = new_memory()
    base.update(data)
    return base, None


def save(path: Path, data: dict[str, Any]) -> None:
    """Write memory.json atomically (see write_text_atomic)."""
    write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_text_atomic(path: Path, text: str) -> None:
    """Write a file atomically: a temp file in the same folder, then os.replace.

    If anything fails before the rename, the old file is untouched and the temp file is removed.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix="." + path.stem + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, str(path))
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


GITIGNORE = "# Written by never-say-it-twice: local files, not shared.\nmemory.json.lock\n*.tmp\n"


@contextlib.contextmanager
def locked(path: Path) -> Iterator[None]:
    """Hold an exclusive lock on memory.json.lock while the block runs.

    The folder gets a .gitignore for the lock and temp files, so users don't have to.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    ignore = path.parent / ".gitignore"
    if not ignore.exists():
        with contextlib.suppress(OSError):
            ignore.write_text(GITIGNORE, encoding="utf-8")
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def update(path: Path, change: Callable[[dict[str, Any]], Any]) -> tuple[Any, str | None]:
    """Load, change and save memory.json under the lock. Returns (change's result, None) or (None, error).

    On a load error nothing is written.
    """
    with locked(path):
        data, error = load(path)
        if error:
            return None, error
        result = change(data)
        save(path, data)
        return result, None
