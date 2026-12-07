"""`until` conditions: has a record's end condition been met?

date, exists and gone are file and clock checks. merged and tag ask git; without
git (or when git can't answer) they stay open, so a rule never ends by mistake.
"""

from __future__ import annotations

import datetime
import re
import subprocess
from pathlib import Path


def _git(project: Path, *args: str) -> str | None:
    """stdout of a git command in the project, or None if git is missing or fails."""
    try:
        out = subprocess.run(["git", "-C", str(project), *args], capture_output=True,
                             text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def _ref(project: Path, name: str) -> str | None:
    """A ref for a branch name: local first, then origin."""
    for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"):
        if _git(project, "rev-parse", "--verify", "--quiet", ref) is not None:
            return ref
    return None


def default_branch(project: Path) -> str | None:
    """origin's default branch if known, else main, else master."""
    head = _git(project, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if head:
        return head
    for name in ("main", "master"):
        ref = _ref(project, name)
        if ref:
            return ref
    return None


def branch_merged(project: Path, branch: str) -> bool:
    """True if `branch` is merged into the default branch.

    Merged means: its tip is in the default branch and the default branch has moved
    past it (so a branch just created from main doesn't count), or a merge commit on
    the default branch names it, which also covers a branch deleted after its merge.
    Squash merges that don't name the branch are not detected.
    """
    base = default_branch(project)
    if not base or base.endswith("/" + branch):
        return False
    ref = _ref(project, branch)
    if ref:
        in_base = _git(project, "merge-base", "--is-ancestor", ref, base) is not None
        moved_past = bool(_git(project, "rev-list", "-n1", f"{ref}..{base}"))
        if in_base and moved_past:
            return True
    subjects = _git(project, "log", base, "--merges", "-n", "500", "--format=%s") or ""
    named = re.compile(r"(Merge branch '|Merge pull request #\d+ from \S+/|Merge remote-tracking branch '\S+/)"
                       + re.escape(branch) + r"(['\s]|$)")
    return any(named.search(s) for s in subjects.splitlines())


def met(until: dict[str, str] | None, project: Path, today: datetime.date, git: bool = True
        ) -> str | None:
    """A short description if the condition is met ("merged redesign"), else None.

    With git=False, merged and tag are not checked (PreToolUse, which must stay fast).
    """
    if not until:
        return None
    (key, arg), = until.items()
    done = False
    if key == "date":
        try:
            done = today > datetime.datetime.strptime(arg, "%Y-%m-%d").date()
        except ValueError:
            done = False
    elif key == "exists":
        done = (project / arg).exists()
    elif key == "gone":
        done = not (project / arg).exists()
    elif key == "tag" and git:
        done = bool(_git(project, "tag", "--list", arg))
    elif key == "merged" and git:
        done = branch_merged(project, arg)
    return f"{key} {arg}" if done else None


def expire_met(memory: dict, project: Path, today: datetime.date) -> list[dict[str, str]]:
    """Expire ops for every active record whose until is met (git checks included)."""
    ops = []
    for rec in memory.get("records", []):
        why = met(rec.get("until"), project, today)
        if why:
            ops.append({"op": "expire", "id": rec["id"], "why": f"condition met: {why}"})
    return ops
