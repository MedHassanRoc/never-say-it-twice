"""Simulated hook calls: hook JSON piped into run.sh on a temporary project.

These are not real Claude Code sessions: the transcript and the hook input are
written by the test, in the shape Claude Code uses.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "solution"
RUN_SH = ROOT / "hooks" / "run.sh"
RULES = Path(".claude/rules/never-say-it-twice")
MEMORY = Path(".claude/never-say-it-twice/memory.json")


@pytest.fixture
def project(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    subprocess.run(["git", "init", "-q", str(proj)], check=True)
    subprocess.run(["git", "-C", str(proj), "config", "user.name", "Ann Dev"], check=True)
    (proj / ".env").write_text("STRIPE_KEY=rk_live_Zq81x\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(sys.executable)
    return proj


def hook(project, handler, data, raw=None):
    env = {"PATH": f"{project.parent / 'bin'}{os.pathsep}{os.environ['PATH']}",
           "CLAUDE_PLUGIN_ROOT": str(ROOT), "CLAUDE_PROJECT_DIR": str(project), "HOME": str(project)}
    result = subprocess.run(["bash", str(RUN_SH), handler], input=raw or json.dumps(data),
                            capture_output=True, text=True, env=env, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else None


def transcript(project, *user_texts):
    path = project / "transcript.jsonl"
    entries = [{"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": t}}
               for t in user_texts]
    path.write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    return str(path)


def nsit(*records):
    return "Noted.\n\n```nsit\n" + "\n".join(json.dumps(r) for r in records) + "\n```"


def stop(project, message, users, active=False):
    return hook(project, "stop", {"hook_event_name": "Stop", "stop_hook_active": active,
                                  "last_assistant_message": message,
                                  "transcript_path": transcript(project, *users)})


def memory(project):
    return json.loads((project / MEMORY).read_text())


DECISION = {"kind": "decision", "text": "Use pnpm, not npm", "why": "the lockfile is pnpm",
            "quote": "we use pnpm here, never npm"}
USER = "From now on: we use PNPM here, never npm."


def test_session_start_injects_protocol_and_renders(project):
    stop(project, nsit(DECISION), [USER])
    (project / RULES / "project.md").unlink()
    out = hook(project, "session_start", {"hook_event_name": "SessionStart", "source": "startup"})
    assert "nsit" in out["hookSpecificOutput"]["additionalContext"]
    assert (project / RULES / "project.md").exists()


def test_user_prompt_submit_nudges_only_on_cues(project):
    out = hook(project, "user_prompt_submit", {"prompt": "never deploy on Fridays"})
    assert '"never"' in out["hookSpecificOutput"]["additionalContext"]
    assert hook(project, "user_prompt_submit", {"prompt": "fix the login test"}) is None


def test_stop_keeps_a_decision_with_who_when_source(project):
    out = stop(project, nsit(DECISION), [USER])
    assert out == {"systemMessage": "never-say-it-twice added r1: Use pnpm, not npm"}
    (rec,) = memory(project)["records"]
    assert rec["id"] == "r1" and rec["source"] == "user"
    assert rec["who"] == "Ann Dev" and rec["told_by"] == "Ann Dev"
    assert rec["quote"] == "we use pnpm here, never npm" and rec["when"].endswith("Z")
    text = (project / RULES / "project.md").read_text()
    assert "- r1 decision: Use pnpm, not npm Why: the lockfile is pnpm (Ann Dev, " in text


def test_named_decider_is_who_and_git_user_is_told_by(project):
    said = "Julia decided: never deploy on Fridays"
    rec_in = {"kind": "decision", "text": "No deploys on Fridays", "why": "no one on call",
              "quote": said, "who": "Julia"}
    stop(project, nsit(rec_in), [said])
    (rec,) = memory(project)["records"]
    assert rec["who"] == "Julia" and rec["told_by"] == "Ann Dev" and rec["source"] == "user"
    assert "(Julia, told by Ann Dev, " in (project / RULES / "project.md").read_text()


def test_cue_inside_a_path_does_not_block(project):
    assert stop(project, "Done.", ["I tried ./try-plugin ~/dev/never-say-it-twice on it"]) is None


def test_replaying_the_same_stop_changes_nothing(project):
    stop(project, nsit(DECISION), [USER])
    before = (project / MEMORY).read_text()
    out = stop(project, nsit(DECISION), [USER])
    assert out == {"systemMessage": "never-say-it-twice duplicate of r1: Use pnpm, not npm"}
    assert (project / MEMORY).read_text() == before


def test_unverified_quote_is_dropped_and_source_is_claude(project):
    stop(project, nsit(dict(DECISION, quote="words the user never said")), ["fix the build"])
    (rec,) = memory(project)["records"]
    assert rec["source"] == "claude" and rec["told_by"] == "claude" and rec["who"] == "claude"
    assert "quote" not in rec


def test_scoped_record_goes_to_a_paths_file(project):
    stop(project, nsit(dict(DECISION, scope=["web/**"])), [USER])
    (scoped,) = [p for p in (project / RULES).iterdir() if p.name.startswith("scope-")]
    assert scoped.read_text().startswith('---\npaths:\n  - "web/**"\n---')
    assert not (project / RULES / "project.md").exists()


def test_expire_removes_the_rendered_line(project):
    stop(project, nsit(DECISION), [USER])
    out = stop(project, nsit({"op": "expire", "id": "r1", "why": "moved to bun"}), ["we moved to bun"])
    assert out == {"systemMessage": "never-say-it-twice expired r1: moved to bun"}
    assert memory(project)["records"] == []
    assert not (project / RULES / "project.md").exists()


def test_invalid_record_blocks_once(project):
    bad = nsit({"kind": "rule", "text": "x"})
    out = stop(project, bad, [USER])
    assert out["decision"] == "block" and "why is required" in out["reason"]
    assert stop(project, bad, [USER], active=True) is None
    assert not (project / MEMORY).exists()


def test_cue_without_block_blocks_once(project):
    out = stop(project, "Sure, done.", [USER])
    assert out["decision"] == "block" and '"from now on"' in out["reason"]
    assert stop(project, "Sure, done.", [USER], active=True) is None
    assert stop(project, "Sure, done.", ["fix the login test"]) is None


def test_secret_never_reaches_disk(project):
    leaky = [dict(DECISION, text="Pay with key rk_live_Zq81x"),
             {"kind": "rule", "text": "Use the vault", "why": "ghp_" + "a" * 36,
              "quote": "my token is API_TOKEN=abc123"}]
    out = stop(project, nsit(*leaky), [USER, "my token is API_TOKEN=abc123"])
    assert out["decision"] == "block" and "text held a secret" in out["reason"]
    assert "rk_live_Zq81x" not in json.dumps(out)
    on_disk = (project / MEMORY).read_text() + "".join(p.read_text() for p in (project / RULES).iterdir())
    for secret in ("rk_live_Zq81x", "ghp_", "abc123"):
        assert secret not in on_disk
    assert "Use the vault" in on_disk


def test_corrupt_memory_fails_open_and_keeps_the_file(project):
    (project / MEMORY).parent.mkdir(parents=True)
    (project / MEMORY).write_text("{oops")
    out = stop(project, nsit(DECISION), [USER])
    assert out["systemMessage"].startswith("never-say-it-twice kept nothing:")
    assert (project / MEMORY).read_text() == "{oops"


@pytest.mark.parametrize("handler", ["session_start", "user_prompt_submit", "stop"])
def test_bad_input_fails_open(project, handler):
    assert hook(project, handler, None, raw="not json") is None


def pre_tool(project, tool, tool_input):
    return hook(project, "pre_tool_use", {"hook_event_name": "PreToolUse", "tool_name": tool,
                                          "tool_input": tool_input})


NPM_RULE = dict(DECISION, trigger={"tool": "Bash", "prefix": "npm install"})


def test_pre_tool_use_adds_the_rule_only_when_the_trigger_matches(project):
    stop(project, nsit(NPM_RULE), [USER])
    out = pre_tool(project, "Bash", {"command": "npm install left-pad"})
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "r1" in ctx and "Use pnpm, not npm" in ctx and "the lockfile is pnpm" in ctx
    assert "permissionDecision" not in out["hookSpecificOutput"]
    assert "Next time this is blocked" in ctx
    assert pre_tool(project, "Bash", {"command": "pnpm install"}) is None
    assert pre_tool(project, "Read", {"file_path": "package.json"}) is None


def test_pre_tool_use_edit_glob(project):
    legacy = {"kind": "rule", "text": "Leave src/legacy alone", "why": "being replaced",
              "quote": "we use pnpm here", "trigger": {"tool": "Edit|Write", "glob": "src/legacy/**"}}
    stop(project, nsit(legacy), [USER])
    out = pre_tool(project, "Edit", {"file_path": str(project / "src/legacy/a.py")})
    assert "Leave src/legacy alone" in out["hookSpecificOutput"]["additionalContext"]
    assert pre_tool(project, "Edit", {"file_path": str(project / "src/new.py")}) is None


def test_pre_tool_use_skips_expired_records(project):
    stop(project, nsit(NPM_RULE), [USER])
    stop(project, nsit({"op": "expire", "id": "r1", "why": "done"}), ["done"])
    assert pre_tool(project, "Bash", {"command": "npm install"}) is None
    stop(project, nsit(dict(NPM_RULE, text="old rule", until={"date": "2020-01-01"})), [USER])
    assert pre_tool(project, "Bash", {"command": "npm install"}) is None


def test_pre_tool_use_without_memory_and_with_bad_input(project):
    assert pre_tool(project, "Bash", {"command": "npm install"}) is None
    assert hook(project, "pre_tool_use", None, raw="not json") is None


def test_user_rule_is_allowed_once_then_denied(project):
    stop(project, nsit(NPM_RULE), [USER])
    first = pre_tool(project, "Bash", {"command": "npm install"})["hookSpecificOutput"]
    assert "permissionDecision" not in first
    second_full = pre_tool(project, "Bash", {"command": "npm install left-pad"})
    second = second_full["hookSpecificOutput"]
    assert second["permissionDecision"] == "deny"
    reason = second["permissionDecisionReason"]
    assert "Use pnpm, not npm" in reason and "the lockfile is pnpm" in reason
    assert '{"op":"expire","id":"r1","why":"..."}' in reason and '"id":"..."' not in reason
    assert second_full["systemMessage"].startswith("never-say-it-twice blocked this call: it breaks r1 again")
    third = pre_tool(project, "Bash", {"command": "npm install"})["hookSpecificOutput"]
    assert third["permissionDecision"] == "deny" and "Already broken 2 time(s)" in third["permissionDecisionReason"]
    log = memory(project)["violations"]
    assert list(log) == ["r1"] and len(log["r1"]) == 3
    assert all(set(t) <= set("0123456789-T:Z") for t in log["r1"])  # times only, no command
    assert "left-pad" not in (project / MEMORY).read_text()


def test_lessons_and_claude_records_never_deny(project):
    lesson = {"kind": "lesson", "text": "Run tests with make test", "why": "fixtures",
              "trigger": {"tool": "Bash", "prefix": "pytest"}}
    unverified = dict(NPM_RULE, quote="words never said")
    stop(project, nsit(lesson, unverified), ["fix the build"])
    for _ in range(3):
        for command in ("pytest -x", "npm install"):
            out = pre_tool(project, "Bash", {"command": command})["hookSpecificOutput"]
            assert "permissionDecision" not in out and "additionalContext" in out
            assert "Next time this is blocked" not in out["additionalContext"]
    assert memory(project)["violations"] == {}


def test_expired_rule_stops_blocking_at_once(project):
    stop(project, nsit(NPM_RULE), [USER])
    pre_tool(project, "Bash", {"command": "npm install"})
    assert pre_tool(project, "Bash", {"command": "npm install"})["hookSpecificOutput"]["permissionDecision"] == "deny"
    stop(project, nsit({"op": "expire", "id": "r1", "why": "we moved back to npm"}), ["we moved back"])
    assert pre_tool(project, "Bash", {"command": "npm install"}) is None


def test_claude_md_ban_is_allowed_once_then_denied(project):
    (project / "CLAUDE.md").write_text("# Project\n\n- Never run `npm install`, use `pnpm install`.\n")
    first = pre_tool(project, "Bash", {"command": "npm install"})["hookSpecificOutput"]
    assert "permissionDecision" not in first and "Never run `npm install`" in first["additionalContext"]
    second = pre_tool(project, "Bash", {"command": "npm install"})["hookSpecificOutput"]
    assert second["permissionDecision"] == "deny"
    assert "change that line of CLAUDE.md" in second["permissionDecisionReason"]
    assert pre_tool(project, "Bash", {"command": "pnpm install"}) is None


def test_compound_command_is_denied_on_the_second_break(project):
    stop(project, nsit(NPM_RULE), [USER])
    assert "permissionDecision" not in pre_tool(project, "Bash", {"command": "cd web && npm install"})["hookSpecificOutput"]
    out = pre_tool(project, "Bash", {"command": "git pull; npm install && npm test"})["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    assert pre_tool(project, "Bash", {"command": 'git commit -m "no npm install"'}) is None


def failed(project, command, error="Exit code 1\nsecret-ish output TOKEN=abc123"):
    return hook(project, "post_tool_use_failure", {
        "hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
        "tool_input": {"command": command}, "error": error})


def test_failure_nudges_for_a_lesson_without_the_output(project):
    out = failed(project, "pytest -x tests/")
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUseFailure"
    assert '"trigger":{"tool":"Bash","prefix":"pytest"}' in ctx
    assert "abc123" not in ctx and "secret-ish" not in ctx
    assert not (project / ".claude").exists()  # nothing stored


def test_failure_on_other_tools_or_interrupts_is_ignored(project):
    assert hook(project, "post_tool_use_failure", {"tool_name": "Edit", "tool_input": {}, "error": "x"}) is None
    assert hook(project, "post_tool_use_failure", {"tool_name": "Bash", "is_interrupt": True,
                                                   "tool_input": {"command": "pytest"}}) is None


def test_lesson_from_a_failure_comes_back_before_the_command_next_time(project):
    assert failed(project, "pytest -x") is not None
    lesson = {"kind": "lesson", "text": "Run tests with make test, not pytest",
              "why": "pytest alone skips the DB fixtures", "trigger": {"tool": "Bash", "prefix": "pytest"}}
    stop(project, "Fixed: use make test.\n\n" + nsit(lesson).split("\n\n", 1)[1], ["the tests fail, fix it"])
    # a later session: a new hook process, only memory.json carries over
    out = pre_tool(project, "Bash", {"command": "pytest tests/test_api.py"})["hookSpecificOutput"]
    assert "Run tests with make test" in out["additionalContext"] and "permissionDecision" not in out
    assert failed(project, "pytest -x") is None  # covered: no second nudge


def session_start(project):
    return hook(project, "session_start", {"hook_event_name": "SessionStart", "source": "startup"})


def test_session_start_expires_records_whose_until_is_met(project):
    stop(project, nsit(dict(NPM_RULE, until={"exists": "pnpm-lock.yaml"}),
                       {"kind": "rule", "text": "Keep it", "why": "y"}), [USER])
    assert session_start(project).get("systemMessage") is None  # nothing met yet
    (project / "pnpm-lock.yaml").write_text("")
    out = session_start(project)
    assert out["systemMessage"] == ("never-say-it-twice expired r1: Use pnpm, not npm "
                                    "(condition met: exists pnpm-lock.yaml)")
    assert "expired r1" in out["hookSpecificOutput"]["additionalContext"]
    m = memory(project)
    assert [r["id"] for r in m["records"]] == ["r2"]
    assert m["history"][0]["why"] == "condition met: exists pnpm-lock.yaml"
    assert "r1" not in (project / RULES / "project.md").read_text()
    assert session_start(project).get("systemMessage") is None  # replay: nothing more


def test_session_start_keeps_merged_open_while_the_branch_is_not_merged(project):
    stop(project, nsit(dict(NPM_RULE, until={"merged": "redesign"})), [USER])
    assert session_start(project).get("systemMessage") is None
    assert [r["id"] for r in memory(project)["records"]] == ["r1"]


def test_session_start_reports_stale_lines_without_changing_them(project):
    (project / "src").mkdir()
    claude_md = "# Project\n\n- Entry point: `src/main.py`\n- Build with `make build`\n"
    (project / "CLAUDE.md").write_text(claude_md)
    (project / "Makefile").write_text("test:\n\tpytest\n")
    out = session_start(project)
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "CLAUDE.md:3: `src/main.py` does not exist" in ctx
    assert "CLAUDE.md:4: `make build`: no target 'build' in the Makefile" in ctx
    assert out["systemMessage"] == ("never-say-it-twice: 2 instruction line(s) may be stale: "
                                    "CLAUDE.md:3, CLAUDE.md:4")
    assert (project / "CLAUDE.md").read_text() == claude_md


OLD_LINE = "- Run `npm install` before the tests"
NEW_RULE = dict(DECISION, replaces=OLD_LINE)


def test_replaced_line_still_there_blocks_once(project):
    (project / "CLAUDE.md").write_text(f"# Project\n\n{OLD_LINE}\n")
    out = stop(project, nsit(NEW_RULE), [USER])
    assert out["decision"] == "block"
    assert "CLAUDE.md:3 still has the line" in out["reason"] and "Edit tool" in out["reason"]
    assert "added r1" in out["systemMessage"]
    assert stop(project, nsit(NEW_RULE), [USER], active=True).get("decision") is None
    assert not [h for h in memory(project)["history"] if h["event"] == "replaced"]


def test_replaced_line_gone_is_logged_in_history(project):
    (project / "CLAUDE.md").write_text("# Project\n\n- Run `pnpm install` before the tests\n")
    out = stop(project, nsit(NEW_RULE), [USER])
    assert "decision" not in out
    (h,) = memory(project)["history"]
    assert h["event"] == "replaced" and h["line"] == "Run `npm install` before the tests"
    assert h["by"] == "r1" and h["who"] == "Ann Dev" and h["told_by"] == "Ann Dev"
    assert h["why"] == "the lockfile is pnpm" and h["when"].endswith("Z")
    stop(project, nsit(NEW_RULE), [USER])  # replay: logged once
    assert len(memory(project)["history"]) == 1
    # the rule lives in CLAUDE.md now: kept in memory.json, not rendered a second time
    (rec,) = memory(project)["records"]
    assert rec["in_instructions"] is True and rec["why"] == "the lockfile is pnpm"
    assert not (project / RULES / "project.md").exists()


def test_replacement_that_lands_after_the_block_is_not_rendered_either(project):
    (project / "CLAUDE.md").write_text(f"# Project\n\n{OLD_LINE}\n")
    stop(project, nsit(NEW_RULE), [USER])  # blocked: the old line is still there
    assert "r1" in (project / RULES / "project.md").read_text()
    (project / "CLAUDE.md").write_text("# Project\n\n- Use pnpm (the lockfile is pnpm)\n")
    out = stop(project, nsit(NEW_RULE), [USER], active=True)
    assert "duplicate of" in out["systemMessage"]
    assert memory(project)["records"][0]["in_instructions"] is True
    assert not (project / RULES / "project.md").exists()


def test_store_folder_ignores_its_lock_and_temp_files(project):
    stop(project, nsit(DECISION), [USER])
    ignore = (project / MEMORY).parent / ".gitignore"
    assert "memory.json.lock" in ignore.read_text() and "*.tmp" in ignore.read_text()
    subprocess.run(["git", "-C", str(project), "add", "-A"], check=True)
    tracked = subprocess.run(["git", "-C", str(project), "ls-files"], check=True, capture_output=True, text=True).stdout
    assert ".claude/never-say-it-twice/memory.json\n" in tracked and "memory.json.lock" not in tracked


def test_near_duplicate_of_claude_md_is_not_kept(project):
    (project / "CLAUDE.md").write_text("# Project\n\n- We use pnpm, not npm.\n")
    out = stop(project, nsit(dict(DECISION, text="We use pnpm not npm")), [USER])
    assert out["systemMessage"] == "never-say-it-twice duplicate of CLAUDE.md line 3: We use pnpm not npm"
    assert not (project / MEMORY).exists() or memory(project)["records"] == []
