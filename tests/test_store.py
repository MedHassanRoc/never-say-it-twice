import json
import os

import pytest

from nsit import store
from nsit.records import apply, new_memory


def add(memory):
    return apply(memory, [{"kind": "rule", "text": "x", "why": "y", "scope": "project",
                           "hash": "h1"}], "t1")


def test_missing_file_is_an_empty_memory(tmp_path):
    data, error = store.load(tmp_path / "memory.json")
    assert error is None and data == new_memory()


def test_update_saves_and_reloads(tmp_path):
    path = store.store_path(tmp_path)
    result, error = store.update(path, add)
    assert error is None and result == ["added r1"]
    data, error = store.load(path)
    assert error is None and data["records"][0]["id"] == "r1"
    assert not [p for p in path.parent.iterdir() if p.name.endswith(".tmp")]


@pytest.mark.parametrize("content", ["{not json", "[]", '{"records": "nope"}', ""])
def test_corrupt_store_is_reported_and_never_overwritten(tmp_path, content):
    path = tmp_path / "memory.json"
    path.write_text(content)
    data, error = store.load(path)
    assert data is None and "left as is" in error
    result, error = store.update(path, add)
    assert result is None and error
    assert path.read_text() == content


def test_interrupted_write_leaves_old_file_intact(tmp_path, monkeypatch):
    path = tmp_path / "memory.json"
    store.update(path, add)
    before = path.read_text()

    def boom(*args):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        store.update(path, lambda m: m["records"].clear())
    assert path.read_text() == before
    assert json.loads(before)["records"]
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


def test_failure_while_writing_json_leaves_old_file_intact(tmp_path):
    path = tmp_path / "memory.json"
    store.update(path, add)
    before = path.read_text()
    with pytest.raises(TypeError):
        store.save(path, {"records": [object()]})
    assert path.read_text() == before
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]
