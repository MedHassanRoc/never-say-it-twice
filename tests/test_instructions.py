import pytest

from nsit.instructions import claude_md_rules, with_claude_md


@pytest.mark.parametrize("line, command", [
    ("- Never run `npm install`, use `pnpm install`.", "npm install"),
    ("Don't use `git push --force` on main", "git push --force"),
    ("* do not run `make   deploy` by hand", "make deploy"),
    ("1. NEVER `rm -rf build`", "rm -rf build"),
    ("dont call `curl` in tests", "curl"),
])
def test_bans_become_bash_rules(tmp_path, line, command):
    (tmp_path / "CLAUDE.md").write_text(f"# Rules\n\n{line}\n")
    (rule,) = claude_md_rules(tmp_path)
    assert rule["trigger"] == {"tool": "Bash", "prefix": command}
    assert rule["source"] == "user" and rule["kind"] == "rule" and rule["id"].startswith("md-")
    assert rule["text"] in line and not rule["text"].startswith(("-", "*", "1."))


@pytest.mark.parametrize("line", [
    "Always run `make lint` before committing.",
    "Never forget to run `make lint`.",
    "Don't skip `pytest -x` before pushing.",
    "Never edit `src/legacy/x.py`.",
    "Never commit secrets.",
    "Use `pnpm`, it's never slow.",  # backtick before the negation
    "the never-say-it-twice plugin uses `make test`",
])
def test_not_bans(tmp_path, line):
    (tmp_path / "CLAUDE.md").write_text(line + "\n")
    assert claude_md_rules(tmp_path) == []


def test_ids_are_stable_and_all_files_are_read(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / "CLAUDE.md").write_text("Never run `npm install`.\n")
    (tmp_path / ".claude/CLAUDE.md").write_text("Never run `yarn`.\n")
    (tmp_path / "CLAUDE.local.md").write_text("Never run `docker compose down -v`.\n")
    first = claude_md_rules(tmp_path)
    assert [r["trigger"]["prefix"] for r in first] == ["npm install", "yarn", "docker compose down -v"]
    assert [r["id"] for r in claude_md_rules(tmp_path)] == [r["id"] for r in first]


def test_kept_record_with_same_command_wins(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("Never run `npm install`.\nNever run `yarn`.\n")
    kept = [{"id": "r1", "trigger": {"tool": "Bash", "prefix": "npm install"}}]
    merged = with_claude_md(kept, tmp_path)
    assert [r["id"][:3] for r in merged] == ["r1", "md-"]
    assert [r["trigger"]["prefix"] for r in merged] == ["npm install", "yarn"]


def test_no_claude_md(tmp_path):
    assert claude_md_rules(tmp_path) == []
