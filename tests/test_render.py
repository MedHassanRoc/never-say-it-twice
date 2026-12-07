from nsit.records import new_memory
from nsit.render import HEADER, RULES_DIR, documents, line, render, scope_file


def rec(id_, text, scope="project", **extra):
    base = {"id": id_, "kind": "rule", "text": text, "why": "because", "who": "Ann",
            "when": "2026-12-04T18:00:00Z", "source": "user", "scope": scope}
    base.update(extra)
    return base


def memory(*records):
    m = new_memory()
    m["records"] = list(records)
    return m


def test_line_has_id_text_why_who_date_source():
    assert line(rec("r1", "Use pnpm.")) == "- r1 rule: Use pnpm. Why: because (Ann, 2026-12-04, user)."


def test_line_shows_told_by_only_when_different():
    assert "(Julia, told by MH, 2026-12-04, user)" in line(rec("r1", "x", who="Julia", told_by="MH"))
    assert "(Ann, 2026-12-04, user)" in line(rec("r1", "x", told_by="Ann"))


def test_line_shows_when_it_ends():
    assert line(rec("r2", "x", until={"merged": "redesign"})).endswith("Ends when: merged redesign.")


def test_project_and_scope_files():
    docs = documents(memory(rec("r1", "A"), rec("r2", "B", ["web/**", "app/*.tsx"]), rec("r3", "C", ["web/**", "app/*.tsx"])))
    scope_name = scope_file(["web/**", "app/*.tsx"])
    assert set(docs) == {"project.md", scope_name}
    assert docs["project.md"].startswith(HEADER) and "- r1 rule: A" in docs["project.md"]
    scoped = docs[scope_name]
    assert scoped.startswith('---\npaths:\n  - "web/**"\n  - "app/*.tsx"\n---\n\n' + HEADER)
    assert "- r2 rule: B" in scoped and "- r3 rule: C" in scoped and "r1" not in scoped


def test_scope_file_names_are_stable_and_distinct():
    assert scope_file(["web/**"]) == scope_file(["web/**"])
    assert scope_file(["web/**"]) != scope_file(["web/*"])
    assert scope_file(["web/**"]).startswith("scope-web-")


def test_render_writes_then_removes_stale_files(tmp_path):
    folder = tmp_path / RULES_DIR
    m = memory(rec("r1", "A"), rec("r2", "B", ["web/**"]))
    assert render(m, tmp_path) == sorted(["project.md", scope_file(["web/**"])])
    assert render(m, tmp_path) == []  # nothing changed, nothing rewritten
    (folder / "notes.txt").write_text("not ours")
    m["records"] = [rec("r2", "B", ["web/**"])]
    assert render(m, tmp_path) == ["project.md"]
    assert sorted(p.name for p in folder.iterdir()) == ["notes.txt", scope_file(["web/**"])]
