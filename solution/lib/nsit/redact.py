"""Redaction: no secret ever reaches memory.json or a rules file.

Three sources: the secret patterns ./check looks for, NAME=value where the name
says key/token/secret/password, and literal values from the project's .env files.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Iterable

MARK = "[redacted]"
MIN_ENV_VALUE = 6

# The same patterns as ./check in this repo.
PATTERNS = [
    re.compile(p) for p in (
        r"sk-(ant-)?[A-Za-z0-9_-]{20,}",
        r"(ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}",
        r"github_pat_[A-Za-z0-9_]{30,}",
        r"npm_[A-Za-z0-9]{30,}",
        r"AKIA[0-9A-Z]{16}",
        r"xox[abprs]-[A-Za-z0-9-]{10,}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)",  # user:password in a URL
        r"(?<=[Bb]earer )[A-Za-z0-9._~+/-]{20,}",
    )
]
# NAME=value or NAME: value, where NAME holds key/token/secret/password as a word part
# (API_KEY, apiKey, db-password; not "monkey"). Only the value is replaced.
ASSIGNMENT = re.compile(
    r"(?i)\b((?:[a-z0-9]+[_.-])*(?:api|access|private|auth)?"
    r"(?:key|token|secret|password|passwd|pwd)(?:[_.-][a-z0-9]+)*)"
    r"([\"']?\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s\"'`,;]+)"
)
# Values in .env files that are plain lowercase words (development, production, true)
# are config, not secrets, and would wrongly drop any record that names them.
PLAIN_WORD = re.compile(r"^[a-z_-]+$")
ENV_SKIP = (".env.example", ".env.sample", ".env.template")
ENV_SKIP_DIRS = {".git", "node_modules", ".venv", "vendor"}
ENV_DEPTH = 3  # folders below the project root
ENV_MAX_FILES = 50


def env_files(project: Path) -> list[Path]:
    """The .env* files of the project, up to ENV_DEPTH folders deep, at most ENV_MAX_FILES.

    Monorepos keep them beside each app (apps/api/.env). Folders in ENV_SKIP_DIRS are not entered.
    """
    found: list[Path] = []
    root = str(project)
    for folder, dirs, files in os.walk(root):
        depth = 0 if folder == root else os.path.relpath(folder, root).count(os.sep) + 1
        dirs[:] = sorted(d for d in dirs if d not in ENV_SKIP_DIRS) if depth < ENV_DEPTH else []
        for name in sorted(files):
            if name.startswith(".env") and name not in ENV_SKIP:
                found.append(Path(folder) / name)
                if len(found) >= ENV_MAX_FILES:
                    return found
    return found


def env_values(project: Path) -> set[str]:
    """Literal values (6+ characters) from the project's .env* files."""
    values: set[str] = set()
    for path in env_files(project):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            value = line.split("=", 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if len(value) >= MIN_ENV_VALUE and not PLAIN_WORD.match(value):
                values.add(value)
    return values


def redact(text: str, literals: Iterable[str] = ()) -> str:
    """The text with every secret it holds replaced by [redacted]."""
    for value in sorted(literals, key=len, reverse=True):
        text = text.replace(value, MARK)
    for pattern in PATTERNS:
        text = pattern.sub(MARK, text)
    return ASSIGNMENT.sub(_assignment, text)


def _assignment(m: re.Match[str]) -> str:
    name, sep, value = m.groups()
    # "NAME=value" is always an assignment, and so is any identifier-like name
    # (DB_PASSWORD, apiKey). Only an ordinary word before ":" followed by a plain
    # word is prose ("Deploy key: staging"), left as is.
    prose_name = name.isalpha() and (name.islower() or name.istitle())
    if value == MARK or (":" in sep and prose_name and PLAIN_WORD.match(value)):
        return m.group(0)
    return name + sep + MARK


def _walk(value: Any, literals: set[str]) -> Any:
    if isinstance(value, str):
        return redact(value, literals)
    if isinstance(value, list):
        return [_walk(v, literals) for v in value]
    if isinstance(value, dict):
        return {k: _walk(v, literals) for k, v in value.items()}
    return value


def redact_record(record: dict[str, Any], literals: Iterable[str] = ()
                  ) -> tuple[dict[str, Any] | None, str | None]:
    """Redact every string in a record. Returns (record, None), or (None, reason) to drop it.

    A record is dropped when its text or trigger held a secret: a rule that is
    about a secret can't be kept safely, and a redacted trigger would match nothing.
    """
    literal_set = set(literals)
    clean = _walk(record, literal_set)
    for key in ("text", "trigger"):
        if clean.get(key) != record.get(key):
            return None, f"{key} held a secret"
    return clean, None
