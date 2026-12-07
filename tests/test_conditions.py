"""until conditions, with real git repos in temporary folders."""

import datetime
import os
import subprocess

import pytest

from nsit.conditions import branch_merged, expire_met, met

TODAY = datetime.date(2026, 12, 7)
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=ENV)


def commit(repo, name):
    (repo / name).write_text(name)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"add {name}")


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    commit(tmp_path, "a")
    return tmp_path


def test_no_ff_merge_counts(repo):
    git(repo, "checkout", "-q", "-b", "redesign")
    commit(repo, "b")
    assert not branch_merged(repo, "redesign")
    git(repo, "checkout", "-q", "main")
    assert not branch_merged(repo, "redesign")
    git(repo, "merge", "-q", "--no-ff", "redesign", "-m", "Merge branch 'redesign'")
    assert branch_merged(repo, "redesign")
    assert met({"merged": "redesign"}, repo, TODAY) == "merged redesign"


def test_branch_just_created_from_main_is_not_merged(repo):
    git(repo, "branch", "redesign")
    assert not branch_merged(repo, "redesign")


def test_fast_forward_counts_once_main_moves_on(repo):
    git(repo, "checkout", "-q", "-b", "redesign")
    commit(repo, "b")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "redesign")
    assert not branch_merged(repo, "redesign")  # same commit: can't tell from a fresh branch
    commit(repo, "c")
    assert branch_merged(repo, "redesign")


def test_branch_deleted_after_merge_still_counts(repo):
    git(repo, "checkout", "-q", "-b", "redesign")
    commit(repo, "b")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "redesign", "-m", "Merge pull request #12 from acme/redesign")
    git(repo, "branch", "-q", "-D", "redesign")
    assert branch_merged(repo, "redesign")
    assert not branch_merged(repo, "design")  # a name inside another name doesn't count


def test_branch_deleted_without_merge_does_not_count(repo):
    git(repo, "checkout", "-q", "-b", "redesign")
    commit(repo, "b")
    git(repo, "checkout", "-q", "main")
    git(repo, "branch", "-q", "-D", "redesign")
    assert not branch_merged(repo, "redesign")


def test_tag_glob(repo):
    assert met({"tag": "v2.*"}, repo, TODAY) is None
    git(repo, "tag", "v2.0.1")
    assert met({"tag": "v2.*"}, repo, TODAY) == "tag v2.*"


def test_without_git_merged_and_tag_stay_open(tmp_path):
    assert met({"merged": "redesign"}, tmp_path, TODAY) is None
    assert met({"tag": "v*"}, tmp_path, TODAY) is None


def test_git_checks_skipped_when_asked(repo):
    git(repo, "tag", "v1")
    assert met({"tag": "v*"}, repo, TODAY, git=False) is None


def test_file_and_date_conditions(tmp_path):
    (tmp_path / "new").mkdir()
    assert met({"exists": "new"}, tmp_path, TODAY) == "exists new"
    assert met({"gone": "legacy"}, tmp_path, TODAY) == "gone legacy"
    assert met({"gone": "new"}, tmp_path, TODAY) is None
    assert met({"date": "2026-12-06"}, tmp_path, TODAY) == "date 2026-12-06"
    assert met({"date": "2026-12-07"}, tmp_path, TODAY) is None
    assert met(None, tmp_path, TODAY) is None


def test_expire_met_builds_expire_ops(tmp_path):
    (tmp_path / "new").mkdir()
    memory = {"records": [{"id": "r1", "until": {"exists": "new"}}, {"id": "r2"},
                          {"id": "r3", "until": {"date": "2099-01-01"}}]}
    assert expire_met(memory, tmp_path, TODAY) == [
        {"op": "expire", "id": "r1", "why": "condition met: exists new"}]
