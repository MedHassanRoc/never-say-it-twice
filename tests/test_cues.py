import pytest

from nsit.cues import find_cue


@pytest.mark.parametrize("prompt, cue", [
    ("Always run the linter before committing", "always"),
    ("never touch the legacy folder", "never"),
    ("From now on we use pnpm", "from now on"),
    ("We decided to drop Python 2", "we decided"),
    ("we've decided on Postgres", "we've decided"),
    ("Leave checkout alone until the redesign ships", "until"),
    ("use httpx instead of requests", "instead of"),
])
def test_cues_found(prompt, cue):
    assert find_cue(prompt) == cue


@pytest.mark.parametrize("prompt", [
    "fix the failing test in utils.py",
    "what does `never_retry` do?",
    "run this:\n```\nwhile true; do echo always; done\n```",
    "the unwavering endeavour",
    "",
])
def test_no_cue(prompt):
    assert find_cue(prompt) is None
