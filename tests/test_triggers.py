import datetime

import pytest

from nsit.triggers import (
    command_parts,
    glob_matches,
    hits,
    matches,
    prefix_matches,
    relative_path,
    until_met,
)

TODAY = datetime.date(2026, 12, 7)


def rec(trigger, **extra):
    base = {"id": "r1", "kind": "rule", "text": "x", "why": "y", "trigger": trigger, "source": "user"}
    base.update(extra)
    return base


NPM = {"tool": "Bash", "prefix": "npm install"}
LEGACY = {"tool": "Edit|Write", "glob": "src/legacy/**"}


@pytest.mark.parametrize("command, hit", [
    ("npm install", True),
    ("npm install lodash", True),
    ("  npm   install  lodash ", True),
    ("NODE_ENV=dev npm install", True),
    ("sudo npm install -g x", True),
    ("npm installer", False),
    ("npm ci", False),
    ("echo npm install", False),
    ("", False),
])
def test_bash_prefix_is_anchored_on_whole_words(tmp_path, command, hit):
    assert matches(rec(NPM), "Bash", {"command": command}, tmp_path) is hit


def test_prefix_matches():
    assert prefix_matches("pytest -x", "pytest") and not prefix_matches("pytest-cov", "pytest")


def test_command_parts_strips_noise():
    assert command_parts("A=1 B=2 time npm test") == ["npm test"]


@pytest.mark.parametrize("path, hit", [
    ("src/legacy/a.py", True),
    ("src/legacy/deep/b.py", True),
    ("src/legacy", True),
    ("src/legacyx/a.py", False),
    ("src/other.py", False),
])
def test_edit_glob(tmp_path, path, hit):
    for tool in ("Edit", "Write", "MultiEdit"):
        assert matches(rec(LEGACY), tool, {"file_path": str(tmp_path / path)}, tmp_path) is hit
    assert matches(rec(LEGACY), "Read", {"file_path": str(tmp_path / path)}, tmp_path) is False


def test_relative_paths(tmp_path):
    assert relative_path("src/a.py", tmp_path) == "src/a.py"
    assert relative_path(str(tmp_path / "src/../b.py"), tmp_path) == "b.py"
    assert relative_path("/elsewhere/a.py", tmp_path) is None
    assert relative_path(str(tmp_path / ".." / "x"), tmp_path) is None


def test_globs():
    assert glob_matches(".github/workflows/x.yml", ".github/**")
    assert glob_matches("a/b.py", "./a/*.py")
    assert glob_matches("web/app.tsx", "*.tsx")  # fnmatch: * crosses /
    assert not glob_matches("api/app.ts", "web/**")


def test_bash_trigger_ignores_edits_and_edit_trigger_ignores_bash(tmp_path):
    assert not matches(rec(NPM), "Write", {"file_path": "npm install"}, tmp_path)
    assert not matches(rec(LEGACY), "Bash", {"command": "rm src/legacy/a.py"}, tmp_path)


def test_until_met(tmp_path):
    (tmp_path / "here").write_text("")
    assert until_met({"date": "2026-12-06"}, tmp_path, TODAY)
    assert not until_met({"date": "2026-12-07"}, tmp_path, TODAY)  # ends after that day
    assert until_met({"exists": "here"}, tmp_path, TODAY)
    assert not until_met({"exists": "missing"}, tmp_path, TODAY)
    assert until_met({"gone": "missing"}, tmp_path, TODAY)
    assert not until_met({"merged": "redesign"}, tmp_path, TODAY)  # checked at SessionStart
    assert not until_met(None, tmp_path, TODAY)


def test_hits_skips_records_whose_until_is_met(tmp_path):
    memory = {"records": [rec(NPM, id="r1"), rec(NPM, id="r2", until={"date": "2026-01-01"}),
                          rec(LEGACY, id="r3")]}
    found = hits(memory, "Bash", {"command": "npm install"}, tmp_path, TODAY)
    assert [r["id"] for r in found] == ["r1"]


@pytest.mark.parametrize("command, parts", [
    ("cd web && npm install", ["cd web", "npm install"]),
    ("make lint || npm install; echo ok", ["make lint", "npm install", "echo ok"]),
    ("cat x | npm install", ["cat x", "npm install"]),
    ("sleep 1 & npm install", ["sleep 1", "npm install"]),
    ("(cd web && FOO=1 npm install)", ["cd web", "npm install"]),
    ("echo one\nnpm install", ["echo one", "npm install"]),
    ('echo "a && npm install"', ['echo "a && npm install"']),
    ("echo 'x; npm install'", ["echo 'x; npm install'"]),
    ('echo "say \\"hi\\" && npm install"', ['echo "say \\"hi\\" && npm install"']),
    (r"echo a\;b", [r"echo a\;b"]),
])
def test_command_parts_split_compound_commands(command, parts):
    assert command_parts(command) == parts


@pytest.mark.parametrize("command, hit", [
    ("cd web && npm install", True),
    ("pnpm test || npm install lodash", True),
    ("echo done; sudo npm install", True),
    ('git commit -m "never npm install again"', False),
    ("echo 'npm install'", False),
])
def test_compound_commands_match_any_part(tmp_path, command, hit):
    assert matches(rec(NPM), "Bash", {"command": command}, tmp_path) is hit
