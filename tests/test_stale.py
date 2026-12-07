import json

from nsit.stale import scan


def project_with(tmp_path, claude_md, makefile=None, scripts=None):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("")
    (tmp_path / "CLAUDE.md").write_text(claude_md)
    if makefile is not None:
        (tmp_path / "Makefile").write_text(makefile)
    if scripts is not None:
        (tmp_path / "package.json").write_text(json.dumps({"scripts": scripts}))
    return tmp_path


def test_missing_path_with_existing_parent_is_reported(tmp_path):
    p = project_with(tmp_path, "Entry point is `src/main.py`.\nApp is `src/app.py:12`.\n"
                               "See `docs/guide.md` and `other-repo/x.py`.\n")
    assert scan(p) == ["CLAUDE.md:1: `src/main.py` does not exist"]


def test_top_level_folder_that_is_gone(tmp_path):
    p = project_with(tmp_path, "Old code lives in `legacy/`.\n")
    assert scan(p) == ["CLAUDE.md:1: `legacy` does not exist"]


def test_not_paths_are_ignored(tmp_path):
    p = project_with(tmp_path, "Run `npm i src/x` or `src/*.py` or `/etc/hosts` or `~/x/y` "
                               "or `https://a.b/c` or `$HOME/x` or `@org/pkg` or `../up/x`.\n")
    assert scan(p) == []


def test_scripts(tmp_path):
    p = project_with(tmp_path, "Use `pnpm run build` and `npm run lint:fix -- --x`.\n",
                     scripts={"build": "vite build"})
    assert scan(p) == ["CLAUDE.md:1: `npm run lint:fix -- --x`: no script 'lint:fix' in package.json"]


def test_scripts_skipped_without_package_json(tmp_path):
    p = project_with(tmp_path, "Use `npm run build`.\n")
    assert scan(p) == []


def test_make_targets(tmp_path):
    p = project_with(tmp_path, "Use `make test`, `make build` and `make deploy`.\n",
                     makefile="VAR := 1\n.PHONY: test build\ntest build: deps\n\tpytest\ndeps:\n\ttrue\n")
    assert scan(p) == ["CLAUDE.md:1: `make deploy`: no target 'deploy' in the Makefile"]


def test_make_skipped_with_include_or_without_makefile(tmp_path):
    assert scan(project_with(tmp_path, "Use `make deploy`.\n", makefile="include common.mk\n")) == []


def test_rendered_rules_are_scanned_too(tmp_path):
    p = project_with(tmp_path, "nothing here\n")
    rules = p / ".claude/rules/never-say-it-twice"
    rules.mkdir(parents=True)
    (rules / "project.md").write_text("- r1 rule: Edit `src/old.py` only. Why: x\n")
    assert scan(p) == [".claude/rules/never-say-it-twice/project.md:1: `src/old.py` does not exist"]


def test_no_instruction_files(tmp_path):
    assert scan(tmp_path) == []
