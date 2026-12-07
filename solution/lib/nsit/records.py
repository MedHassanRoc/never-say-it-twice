"""Records: parse the nsit block Claude writes, validate, normalize, dedupe, apply.

The format is described in docs/DESIGN.md. Nothing here raises on bad input:
an invalid line comes back as a Parsed with a reason.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

KINDS = ("decision", "rule", "lesson")
UNTIL_KEYS = ("merged", "tag", "exists", "gone", "date")
MAX_LEN = 300
# Fields Claude may write on an added record. `who` is the person who decided or
# agreed. The hook's own fields are ignored if Claude writes them, never trusted:
# `told_by` is who told Claude (git user.name when the quote is verified), and
# `source` says whether the quote was found in the user's messages.
ADD_FIELDS = {"kind", "text", "why", "quote", "who", "scope", "trigger", "until", "replaces"}
HOOK_FIELDS = {"when", "id", "told_by", "source", "in_instructions"}

NEAR = 0.8
# Words too common to tell two rules apart. Negations stay: they carry the meaning.
_STOP = {"a", "an", "the", "to", "of", "in", "on", "for", "and", "or", "is", "are", "be", "it",
         "this", "that", "with", "at", "by", "we", "our", "you", "your", "always", "please"}
_WORD = re.compile(r"[\W_]+")

_BLOCK = re.compile(r"^```nsit[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)
_ID = re.compile(r"^r[1-9][0-9]*$")


@dataclass
class Parsed:
    """One line of an nsit block: a valid record, or the reason it was refused."""

    line: str
    record: dict[str, Any] | None = None
    reason: str | None = None


def block_lines(message: str) -> list[str]:
    """The non-empty lines of every ```nsit block in a message."""
    lines = []
    for body in _BLOCK.findall(message or ""):
        lines.extend(ln.strip() for ln in body.splitlines() if ln.strip())
    return lines


def parse(message: str) -> list[Parsed]:
    """Parse and validate every record line in a message."""
    out = []
    for line in block_lines(message):
        try:
            obj = json.loads(line)
        except ValueError:
            out.append(Parsed(line, reason="not valid JSON"))
            continue
        record, reason = validate(obj)
        out.append(Parsed(line, record, reason))
    return out


def _clean(value: str) -> str:
    return " ".join(value.split())


def _text(obj: dict[str, Any], key: str, required: bool) -> tuple[str | None, str | None]:
    """A one-line string field, whitespace collapsed. Returns (value, reason)."""
    value = obj.get(key)
    if value is None:
        return None, (f"{key} is required" if required else None)
    if not isinstance(value, str):
        return None, f"{key} must be a string"
    if "\n" in value or "\r" in value:
        return None, f"{key} must be one line"
    value = _clean(value)
    if not value:
        return None, (f"{key} is required" if required else None)
    if len(value) > MAX_LEN:
        return None, f"{key} is longer than {MAX_LEN} characters"
    return value, None


def _scope(value: Any) -> tuple[Any, str | None]:
    if value is None or value == "project":
        return "project", None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not value:
        return None, 'scope must be "project" or a list of path globs'
    globs = []
    for g in value:
        if (not isinstance(g, str) or not g.strip() or g.strip().startswith("/") or ".." in g
                or any(c in g for c in "\"\n\r")):
            return None, "scope globs must be relative paths inside the project"
        globs.append(g.strip())
    return sorted(set(globs)), None


def _trigger(value: Any) -> tuple[Any, str | None]:
    if value is None:
        return None, None
    if not isinstance(value, dict):
        return None, "trigger must be an object"
    if value.get("tool") == "Bash" and set(value) == {"tool", "prefix"}:
        prefix = value["prefix"]
        if isinstance(prefix, str) and _clean(prefix):
            return {"tool": "Bash", "prefix": _clean(prefix)}, None
    if value.get("tool") == "Edit|Write" and set(value) == {"tool", "glob"}:
        glob = value["glob"]
        if isinstance(glob, str) and glob.strip() and not glob.strip().startswith("/"):
            return {"tool": "Edit|Write", "glob": glob.strip()}, None
    return None, 'trigger must be {"tool":"Bash","prefix":...} or {"tool":"Edit|Write","glob":...}'


def _until(value: Any) -> tuple[Any, str | None]:
    if value is None:
        return None, None
    if not isinstance(value, dict) or len(value) != 1:
        return None, "until must have exactly one key: " + ", ".join(UNTIL_KEYS)
    (key, arg), = value.items()
    if key not in UNTIL_KEYS:
        return None, "until must have exactly one key: " + ", ".join(UNTIL_KEYS)
    if not isinstance(arg, str) or not arg.strip():
        return None, f"until.{key} must be a non-empty string"
    arg = arg.strip()
    if key == "date":
        try:
            datetime.datetime.strptime(arg, "%Y-%m-%d")
        except ValueError:
            return None, "until.date must be YYYY-MM-DD"
    return {key: arg}, None


def validate(obj: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Check one decoded line. Returns (normalized record, None) or (None, reason)."""
    if not isinstance(obj, dict):
        return None, "a record must be a JSON object"
    if obj.get("op") == "expire":
        if set(obj) != {"op", "id", "why"}:
            return None, 'expire takes exactly "op", "id" and "why"'
        if not isinstance(obj["id"], str) or not _ID.match(obj["id"]):
            return None, "id must look like r1, r2, ..."
        why, reason = _text(obj, "why", True)
        if reason:
            return None, reason
        return {"op": "expire", "id": obj["id"], "why": why}, None
    if "op" in obj:
        return None, 'unknown op (only "expire")'

    unknown = set(obj) - ADD_FIELDS - HOOK_FIELDS
    if unknown:
        return None, "unknown field: " + ", ".join(sorted(unknown))
    if obj.get("kind") not in KINDS:
        return None, "kind must be one of: " + ", ".join(KINDS)
    record: dict[str, Any] = {"kind": obj["kind"]}
    for key, required in (("text", True), ("why", True), ("quote", False),
                          ("who", False), ("replaces", False)):
        value, reason = _text(obj, key, required)
        if reason:
            return None, reason
        if value is not None:
            record[key] = value
    for key, check in (("scope", _scope), ("trigger", _trigger), ("until", _until)):
        value, reason = check(obj.get(key))
        if reason:
            return None, reason
        if value is not None:
            record[key] = value
    record["hash"] = record_hash(record)
    return record, None


def record_hash(record: dict[str, Any]) -> str:
    """Same rule, same hash: kind, text (case and end punctuation ignored), scope, trigger, until.

    `why`, `quote` and `who` are left out, so saying the same rule again with other
    words around it is still a duplicate.
    """
    key = {
        "kind": record.get("kind"),
        "text": record.get("text", "").casefold().rstrip(".!;: "),
        "scope": record.get("scope", "project"),
        "trigger": record.get("trigger"),
        "until": record.get("until"),
    }
    data = json.dumps(key, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()[:16]


def tokens(text: str) -> set[str]:
    """Normalized words of a text, without the most common ones."""
    return set(_WORD.sub(" ", (text or "").casefold()).split()) - _STOP


def overlap(a: str, b: str) -> float:
    """Token overlap of two texts: shared words / all words (Jaccard), 0 to 1."""
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def near_duplicate(rec: dict[str, Any], memory: dict[str, Any],
                   lines: list[tuple[str, str]] = ()) -> str | None:
    """What an add would duplicate, with overlap >= NEAR: "r3" or "CLAUDE.md line 4", else None.

    A record is only a near duplicate of a kept one with the same scope, and only if it
    adds no trigger or until of its own; of an instruction line if it has no trigger, until or scope (a plain line
    can't carry those). The line it replaces doesn't count.
    """
    for other in memory["records"]:
        if (rec.get("scope", "project") == other.get("scope", "project")
                and rec.get("trigger") in (None, other.get("trigger"))
                and rec.get("until") in (None, other.get("until"))
                and overlap(rec["text"], other["text"]) >= NEAR):
            return other["id"]
    if rec.get("trigger") or rec.get("until") or rec.get("scope", "project") != "project":
        return None
    replaced = " ".join((rec.get("replaces") or "").lstrip("-*+ ").split())
    for label, text in lines:
        if text != replaced and overlap(rec["text"], text) >= NEAR:
            return label
    return None


def new_memory() -> dict[str, Any]:
    """An empty memory.json document."""
    return {"version": 1, "next_id": 1, "records": [], "history": [], "violations": {}}


def apply(memory: dict[str, Any], records: list[dict[str, Any]], when: str,
          who: str = "user", lines: list[tuple[str, str]] = ()) -> list[str]:
    """Apply valid records to memory in place. Returns one line per record saying what happened.

    Adds get an id and `when`; `told_by` defaults to `who` (the hook's caller), and
    `who` to `told_by`. A record whose hash is already active is skipped, so
    replaying the same block changes nothing, and so is a near duplicate of a kept
    record or of one of `lines` ((label, text) from the instruction files).
    Expire moves a record to history.
    """
    results = []
    for rec in records:
        if rec.get("op") == "expire":
            results.append(_expire(memory, rec, when))
            continue
        same = next((r for r in memory["records"] if r["hash"] == rec["hash"]), None)
        if same:
            results.append(f"duplicate of {same['id']}")
            continue
        near = near_duplicate(rec, memory, lines)
        if near:
            results.append(f"duplicate of {near}")
            continue
        stored = {k: v for k, v in rec.items() if k not in ("when", "id")}
        stored["id"] = f"r{memory['next_id']}"
        stored["told_by"] = rec.get("told_by") or who
        stored["who"] = rec.get("who") or stored["told_by"]
        stored["when"] = when
        memory["next_id"] += 1
        memory["records"].append(stored)
        results.append(f"added {stored['id']}")
    return results


def _expire(memory: dict[str, Any], op: dict[str, Any], when: str) -> str:
    for i, rec in enumerate(memory["records"]):
        if rec["id"] == op["id"]:
            del memory["records"][i]
            memory["history"].append(
                {"event": "expired", "id": rec["id"], "when": when, "why": op["why"], "record": rec})
            return f"expired {rec['id']}"
    return f"no active record {op['id']}"
