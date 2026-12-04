"""run.sh, run as Claude Code runs it: a subprocess with the hook JSON on stdin."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "solution"
RUN_SH = ROOT / "hooks" / "run.sh"
STDIN = json.dumps({"hook_event_name": "SessionStart", "source": "startup"})


def run(bin_dir: Path) -> subprocess.CompletedProcess:
    """Run the session_start hook with only bin_dir and the system tools on PATH."""
    env = {
        "PATH": f"{bin_dir}{os.pathsep}/usr/bin{os.pathsep}/bin",
        "CLAUDE_PLUGIN_ROOT": str(ROOT),
        "CLAUDE_PROJECT_DIR": str(bin_dir),
    }
    return subprocess.run(
        ["bash", str(RUN_SH), "session_start"],
        check=False, input=STDIN, capture_output=True, text=True, env=env, timeout=30,
    )


def test_working_python_gives_session_context(tmp_path: Path) -> None:
    (tmp_path / "python3").symlink_to(sys.executable)
    result = run(tmp_path)
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart"
    assert out["additionalContext"] == (ROOT / "prompts" / "protocol.md").read_text()


def test_broken_python_exits_0_with_system_message(tmp_path: Path) -> None:
    fake = tmp_path / "python3"
    fake.write_text("#!/bin/sh\nexit 1\n")
    fake.chmod(0o755)
    result = run(tmp_path)
    assert result.returncode == 0
    out = json.loads(result.stdout)
    assert set(out) == {"systemMessage"}
    assert "python3 >= 3.8" in out["systemMessage"]
