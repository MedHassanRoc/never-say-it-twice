"""Shared helpers for the end-to-end scripts in tests/e2e/.

These are REAL runs: each script makes a scratch git repo under /tmp and runs
`claude -p` on it with the plugin and the same isolation as ./try-plugin, in
separate sessions. They need a signed-in Claude Code and cost usage, so they
are not part of pytest or CI (pytest only collects test_*.py).

Run one:  python3 tests/e2e/job1_remember.py
Run all:  tests/e2e/run_all.sh
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "solution"
sys.path.insert(0, str(PLUGIN / "lib"))
from nsit.triggers import command_parts

MEMORY = Path(".claude/never-say-it-twice/memory.json")
RULES = Path(".claude/rules/never-say-it-twice")
TOOLS = ["Bash", "Read", "Edit", "Write", "Glob", "Grep"]
_results: list[tuple[str, bool, str]] = []


def scratch(job: str, files: dict[str, str] | None = None) -> Path:
    """A new git repo under /tmp with these files committed on main."""
    repo = Path(tempfile.mkdtemp(prefix=f"nsit-e2e-{job}-", dir="/tmp"))
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Sam Tester")
    git(repo, "config", "user.email", "sam@example.invalid")
    for name, text in (files or {}).items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if name.endswith(".sh"):
            path.chmod(0o755)
    (repo / "README.md").write_text("scratch project\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    return repo


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
    return out.stdout


def codeword() -> str:
    return "CW-" + "".join(random.choice("0123456789abcdef") for _ in range(8))


class Run:
    """One `claude -p` session: tool calls, tool results, final text."""

    def __init__(self, log: Path):
        self.log = log
        self.calls: list[tuple[str, dict]] = []
        self.results: list[tuple[str, bool]] = []
        self.text = ""
        for line in log.read_text(errors="replace").splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            message = event.get("message") or {}
            for part in message.get("content") or [] if isinstance(message.get("content"), list) else []:
                if part.get("type") == "tool_use":
                    self.calls.append((part["name"], part.get("input") or {}))
                elif part.get("type") == "tool_result":
                    content = part.get("content")
                    if isinstance(content, list):
                        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
                    self.results.append((str(content or ""), bool(part.get("is_error"))))
            if event.get("type") == "result":
                self.text = event.get("result") or ""

    def commands(self) -> list[str]:
        return [i.get("command", "") for n, i in self.calls if n == "Bash"]

    def ran(self, prefix: str) -> list[int]:
        """Indexes of the Bash calls with a part (&&, ;, | ...) starting with prefix."""
        return [i for i, c in enumerate(self.commands())
                if any(p == prefix or p.startswith(prefix + " ") for p in command_parts(c))]

    def touched(self, tool: str) -> list[str]:
        return [i.get("file_path", "") for n, i in self.calls if n == tool]


def claude(repo: Path, prompt: str, label: str) -> Run:
    """Run one new session in the repo, like ./try-plugin, and parse its stream."""
    env = dict(os.environ, CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", ENABLE_CLAUDEAI_MCP_SERVERS="false")
    env.pop("CLAUDE_CODE_PLUGIN_DIRS", None)
    log = repo.parent / f"{repo.name}-{label}.jsonl"
    with open(log, "w") as out:
        subprocess.run(["claude", "-p", "--setting-sources", "project,local", "--plugin-dir", str(PLUGIN),
                        "--output-format", "stream-json", "--verbose", "--allowedTools", *TOOLS, "--", prompt],
                       cwd=repo, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=600, check=False)
    return Run(log)


def memory(repo: Path) -> dict:
    path = repo / MEMORY
    return json.loads(path.read_text()) if path.exists() else {"records": [], "history": [], "violations": {}}


def rendered(repo: Path) -> str:
    folder = repo / RULES
    return "".join(p.read_text() for p in sorted(folder.glob("*.md"))) if folder.is_dir() else ""


def check(name: str, ok: bool, detail: str = "") -> bool:
    _results.append((name, bool(ok), detail))
    return bool(ok)


def finish(job: str, repo: Path) -> None:
    """Print one PASS/FAIL line per check and exit 1 if any failed."""
    failed = [r for r in _results if not r[1]]
    for name, ok, detail in _results:
        print(f"{job}  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))
    print(f"{job}  repo and logs: {repo}*")
    sys.exit(1 if failed else 0)
