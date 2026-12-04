import json

from nsit.transcript import normalize, quote_matches, user_messages


def write(tmp_path, entries):
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(json.dumps(e) for e in entries) + "\nnot json\n")
    return path


ENTRIES = [
    {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": "We use PNPM here, never npm!"}},
    {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "a -p prompt"}]}},
    {"type": "user", "toolUseResult": {}, "message": {"role": "user", "content": [
        {"type": "tool_result", "content": "README says: always use yarn"}]}},
    {"type": "user", "isMeta": True, "message": {"role": "user", "content": "caveat: injected"}},
    {"type": "user", "origin": {"kind": "hook"}, "message": {"role": "user", "content": "hook feedback"}},
    {"type": "attachment", "attachment": {"content": "additional context"}},
    {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}},
]


def test_only_the_users_own_messages(tmp_path):
    assert user_messages(write(tmp_path, ENTRIES)) == ["We use PNPM here, never npm!", "a -p prompt"]


def test_missing_or_empty_transcript():
    assert user_messages(None) == []
    assert user_messages("/nonexistent/t.jsonl") == []


def test_normalize():
    assert normalize("  We use PNPM,\n here!  ") == "we use pnpm here"


def test_quote_matching():
    messages = ["We use PNPM here, never npm!"]
    assert quote_matches("we use pnpm here", messages)
    assert quote_matches("never NPM", messages)
    assert not quote_matches("always use yarn", messages)  # only seen in a tool result
    assert not quote_matches("", messages)
    assert not quote_matches(None, messages)
    assert not quote_matches("...", messages)  # nothing left after normalizing
