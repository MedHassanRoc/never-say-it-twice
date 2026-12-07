import json

import pytest

from nsit.records import apply, new_memory, parse, record_hash, validate


def block(*records):
    return "Done.\n\n```nsit\n" + "\n".join(json.dumps(r) for r in records) + "\n```\n"


RULE = {"kind": "rule", "text": "Use pnpm, not npm.", "why": "The lockfile is pnpm.",
        "quote": "we use pnpm here", "scope": ["frontend/**"],
        "trigger": {"tool": "Bash", "prefix": "npm install"}, "until": {"merged": "redesign"}}


def valid(records):
    return [p.record for p in parse(block(*records)) if p.record]


def test_valid_add_gets_id_who_when():
    memory = new_memory()
    assert apply(memory, valid([RULE]), "2026-12-04T18:00:00Z", who="Ann") == ["added r1"]
    stored = memory["records"][0]
    assert stored["id"] == "r1" and stored["who"] == "Ann" and stored["when"] == "2026-12-04T18:00:00Z"
    assert stored["text"] == "Use pnpm, not npm." and stored["scope"] == ["frontend/**"]
    assert memory["next_id"] == 2


def test_claude_cannot_set_hook_fields():
    memory = new_memory()
    forged = dict(RULE, when="1999-01-01", id="r99", source="user", told_by="CEO")
    apply(memory, valid([forged]), "2026-12-04T18:00:00Z", who="Ann")
    rec = memory["records"][0]
    assert rec["when"] == "2026-12-04T18:00:00Z" and rec["id"] == "r1"
    assert rec["told_by"] == "Ann" and "source" not in rec


def test_who_is_kept_apart_from_told_by():
    memory = new_memory()
    apply(memory, valid([dict(RULE, who="Julia")]), "t1", who="MH")
    rec = memory["records"][0]
    assert rec["who"] == "Julia" and rec["told_by"] == "MH"


def test_duplicate_with_other_case_spacing_and_why_is_skipped():
    memory = new_memory()
    apply(memory, valid([RULE]), "t1")
    again = dict(RULE, text="  use PNPM,   not npm ", why="other words", quote="again")
    assert apply(memory, valid([again]), "t2") == ["duplicate of r1"]
    assert len(memory["records"]) == 1


def test_replaying_the_same_block_adds_nothing():
    memory = new_memory()
    msg = block(RULE, {"kind": "decision", "text": "Ship on Fridays", "why": "QA is free"})
    apply(memory, [p.record for p in parse(msg)], "t1")
    before = json.dumps(memory, sort_keys=True)
    assert apply(memory, [p.record for p in parse(msg)], "t2") == ["duplicate of r1", "duplicate of r2"]
    assert json.dumps(memory, sort_keys=True) == before


def test_different_scope_is_not_a_duplicate():
    assert record_hash(RULE) != record_hash(dict(RULE, scope=["backend/**"]))


def test_expire_moves_record_to_history():
    memory = new_memory()
    apply(memory, valid([RULE]), "t1")
    out = apply(memory, valid([{"op": "expire", "id": "r1", "why": "redesign merged"}]), "t2")
    assert out == ["expired r1"]
    assert memory["records"] == []
    assert memory["history"][0]["id"] == "r1" and memory["history"][0]["why"] == "redesign merged"
    assert apply(memory, valid([{"op": "expire", "id": "r1", "why": "x"}]), "t3") == ["no active record r1"]


def test_lines_outside_the_nsit_block_are_ignored():
    msg = "```json\n" + json.dumps(RULE) + "\n```\n" + block(RULE)
    assert len(parse(msg)) == 1
    assert parse("no block here") == []


def test_invalid_json_line_comes_back_with_a_reason():
    (p,) = parse("```nsit\n{not json\n```")
    assert p.record is None and p.reason == "not valid JSON"


@pytest.mark.parametrize("record, reason", [
    ([1, 2], "a record must be a JSON object"),
    ({"kind": "wish", "text": "x", "why": "y"}, "kind must be one of"),
    ({"kind": "rule", "why": "y"}, "text is required"),
    ({"kind": "rule", "text": "   ", "why": "y"}, "text is required"),
    ({"kind": "rule", "text": "x"}, "why is required"),
    ({"kind": "rule", "text": 3, "why": "y"}, "text must be a string"),
    ({"kind": "rule", "text": "a\nb", "why": "y"}, "text must be one line"),
    ({"kind": "rule", "text": "x" * 301, "why": "y"}, "longer than 300"),
    ({"kind": "rule", "text": "x", "why": "y", "untill": {"date": "2026-01-01"}}, "unknown field: untill"),
    ({"kind": "rule", "text": "x", "why": "y", "scope": ["/etc/**"]}, "scope globs"),
    ({"kind": "rule", "text": "x", "why": "y", "scope": ["../up"]}, "scope globs"),
    ({"kind": "rule", "text": "x", "why": "y", "scope": []}, "scope must be"),
    ({"kind": "rule", "text": "x", "why": "y", "trigger": {"tool": "Bash", "regex": ".*"}}, "trigger must be"),
    ({"kind": "rule", "text": "x", "why": "y", "trigger": {"tool": "Read", "glob": "a"}}, "trigger must be"),
    ({"kind": "rule", "text": "x", "why": "y", "until": {"when": "the release ships"}}, "until must have"),
    ({"kind": "rule", "text": "x", "why": "y", "until": {"date": "2026-1-1", "tag": "v*"}}, "until must have"),
    ({"kind": "rule", "text": "x", "why": "y", "until": {"date": "next week"}}, "YYYY-MM-DD"),
    ({"op": "expire", "id": "3", "why": "x"}, "id must look like"),
    ({"op": "expire", "id": "r3"}, 'expire takes exactly'),
    ({"op": "delete", "id": "r3", "why": "x"}, "unknown op"),
])
def test_invalid_record_reason(record, reason):
    result, why = validate(record)
    assert result is None
    assert reason in why


def test_scope_defaults_to_project_and_until_keys_are_accepted():
    for key, arg in [("merged", "redesign"), ("tag", "v2.*"), ("exists", "src/new"),
                     ("gone", "legacy/"), ("date", "2026-12-31")]:
        record, reason = validate({"kind": "rule", "text": "x", "why": "y", "until": {key: arg}})
        assert reason is None and record["until"] == {key: arg} and record["scope"] == "project"


def test_overlap():
    from nsit.records import overlap
    assert overlap("Use pnpm, not npm", "use PNPM -- not npm!") == 1.0
    assert overlap("Use pnpm, not npm", "Use pnpm not npm for installs") == 0.8
    assert overlap("Use pnpm, not npm", "Use npm, not pnpm") == 1.0  # same words: order isn't seen
    assert overlap("Deploy on Fridays", "Never deploy on Fridays") < 0.8
    assert overlap("", "x") == 0.0


def add(memory, **fields):
    rec, reason = validate(dict({"kind": "rule", "why": "y"}, **fields))
    assert reason is None
    return apply(memory, [rec], "t", lines=[("CLAUDE.md line 4", "Run make test before every push")])


def test_near_duplicate_of_a_kept_record_is_skipped():
    memory = new_memory()
    assert add(memory, text="Use pnpm, not npm") == ["added r1"]
    assert add(memory, text="Use pnpm not npm for installs") == ["duplicate of r1"]
    assert add(memory, text="Never deploy on Fridays") == ["added r2"]
    assert len(memory["records"]) == 2


def test_near_duplicate_with_its_own_trigger_is_kept():
    memory = new_memory()
    add(memory, text="Use pnpm, not npm")
    out = add(memory, text="Use pnpm, not npm!", trigger={"tool": "Bash", "prefix": "npm install"})
    assert out == ["added r2"]


def test_near_duplicate_of_a_claude_md_line():
    memory = new_memory()
    assert add(memory, text="Run `make test` before every push.") == ["duplicate of CLAUDE.md line 4"]
    assert add(memory, text="Run make test before each push") == ["added r1"]  # overlap 5/7 < 0.8
    assert add(memory, text="Run `make test` before every push", scope=["web/**"]) == ["added r2"]
    replacing = add(memory, text="Run make test before every push!",
                    replaces="- Run make test before every push")
    assert replacing == ["added r3"]  # the line it replaces doesn't count
