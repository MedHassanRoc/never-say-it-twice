"""Stale scan: instruction lines that point at things the code no longer has.

Looks at backticked spans in CLAUDE.md (and .claude/CLAUDE.md, CLAUDE.local.md)
and in the rendered rules files, for three kinds of reference:
- a relative path that doesn't exist, when its parent folder does (so example
  paths and other projects' paths are not reported);
- `npm|pnpm|yarn|bun run <script>` missing from package.json;
- `make <target>` missing from the Makefile (skipped if it uses include).
It only reports. Nothing is changed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from nsit.instructions import FILES
from nsit.render import RULES_DIR

_SPAN = re.compile(r"`([^`\n]+)`")
_SCRIPT = re.compile(r"^(?:npm|pnpm|yarn|bun) run (\S+)")
_MAKE = re.compile(r"^make ([A-Za-z0-9_.-]+)$")
_TARGET = re.compile(r"^([A-Za-z0-9_./ -]+?)\s*::?(?!=)", re.MULTILINE)
_NOT_A_PATH = re.compile(r"[\s*?\[\]{}<>$@:\"'|=]|^(?:/|~|\.\.|https?:)")


def _scripts(project: Path) -> set[str] | None:
    try:
        data = json.loads((project / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    scripts = data.get("scripts") if isinstance(data, dict) else None
    return set(scripts) if isinstance(scripts, dict) else set()


def _targets(project: Path) -> set[str] | None:
    for name in ("GNUmakefile", "makefile", "Makefile"):
        try:
            text = (project / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(r"^-?include\s", text, re.MULTILINE):
            return None  # targets may come from elsewhere: can't tell
        return {t for m in _TARGET.findall(text) for t in m.split()}
    return None


def _path_problem(span: str, project: Path) -> str | None:
    if "/" not in span or _NOT_A_PATH.search(re.sub(r":\d+(?::\d+)?$", "", span)):
        return None
    span = re.sub(r":\d+(?::\d+)?$", "", span).rstrip("/")
    if not span:
        return None
    path = project / span
    if path.exists() or not path.parent.is_dir():
        return None
    return f"`{span}` does not exist"


def problems(line: str, project: Path, scripts: set[str] | None, targets: set[str] | None
             ) -> list[str]:
    """What is stale in one line."""
    found = []
    for span in _SPAN.findall(line):
        span = " ".join(span.split())
        script = _SCRIPT.match(span)
        make = _MAKE.match(span)
        if script:
            if scripts is not None and script.group(1) not in scripts:
                found.append(f"`{span}`: no script {script.group(1)!r} in package.json")
        elif make:
            if targets is not None and make.group(1) not in targets:
                found.append(f"`{span}`: no target {make.group(1)!r} in the Makefile")
        else:
            problem = _path_problem(span, project)
            if problem:
                found.append(problem)
    return found


def scan(project: Path) -> list[str]:
    """One "file:line: problem" entry per stale reference, in file order."""
    files = [project / f for f in FILES]
    rules = project / RULES_DIR
    if rules.is_dir():
        files += sorted(rules.glob("*.md"))
    scripts, targets = _scripts(project), _targets(project)
    report = []
    for path in files:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        name = path.relative_to(project).as_posix()
        for number, line in enumerate(lines, 1):
            report += [f"{name}:{number}: {p}" for p in problems(line, project, scripts, targets)]
    return report
