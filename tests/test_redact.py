# Fake secrets in this file are split ("a" + "b") so that ./check, which scans the
# repo for secret patterns, does not flag them.
import pytest

from nsit.redact import MARK, env_files, env_values, redact, redact_record

SECRETS = [
    "sk-ant-api03-" + "a" * 30,
    "sk-" + "B" * 24,
    "ghp_" + "c" * 36,
    "github_pat_" + "d" * 40,
    "npm_" + "e" * 36,
    "AKIA" + "ABCDEFGHIJKLMNOP",
    "xoxb-" + "1234567890-abc",
    "-----BEGIN RSA " + "PRIVATE KEY-----",
]


@pytest.mark.parametrize("secret", SECRETS)
def test_check_patterns_are_redacted(secret):
    out = redact(f"use {secret} for it")
    assert secret not in out and MARK in out


def test_password_in_url_is_redacted_but_host_kept():
    out = redact("db is postgres://admin:" + "hunter2pass@db.local:5432/app")
    assert "hunter2pass" not in out and "admin" not in out and "db.local" in out


def test_bearer_token_is_redacted():
    out = redact('curl -H "Authorization: Bearer ' + 'abcdefghijklmnopqrstuvwxyz012345"')
    assert "abcdefghijklmnopqrstuvwxyz012345" not in out


@pytest.mark.parametrize("text, secret", [
    ("API_KEY=abc123xyz", "abc123xyz"),
    ("export STRIPE_SECRET='s3cr3t value'", "s3cr3t value"),
    ("DB_PASSWORD: letmein", "letmein"),
    ("db_password: hunter", "hunter"),
    ("auth_token = 'tok-9988'", "tok-9988"),
    ('{"apiKey": "zz-77-qq"}', "zz-77-qq"),
    ("password=letmein", "letmein"),
])
def test_key_token_secret_password_assignments(text, secret):
    out = redact(text)
    assert secret not in out and MARK in out


def test_prose_is_left_alone():
    for text in ("Deploy key: staging", "Token: rotate weekly", "the monkey=banana test", "rotate the token weekly",
                 "Never commit the .env file"):
        assert redact(text) == text


def test_env_literals(tmp_path):
    (tmp_path / ".env").write_text(
        "# comment\nDB_HOST=localhost\nNODE_ENV=development\nPORT=3000\n"
        "STRIPE=\"rk_live_51Hx\"\nexport WEIRD=abc!@#123\n")
    (tmp_path / ".env.local").write_text("SESSION=Zq8-long-value\n")
    (tmp_path / ".env.example").write_text("STRIPE=placeholder-123\n")
    values = env_values(tmp_path)
    assert values == {"rk_live_51Hx", "abc!@#123", "Zq8-long-value"}
    out = redact("call it with rk_live_51Hx and Zq8-long-value on localhost", values)
    assert "rk_live_51Hx" not in out and "Zq8-long-value" not in out and "localhost" in out


def test_env_values_without_env_files(tmp_path):
    assert env_values(tmp_path) == set()


def test_record_dropped_when_text_or_trigger_held_a_secret():
    literals = {"Zq8-long-value"}
    rec = {"kind": "rule", "text": "Log in with Zq8-long-value", "why": "y"}
    assert redact_record(rec, literals) == (None, "text held a secret")
    rec = {"kind": "rule", "text": "x", "why": "y",
           "trigger": {"tool": "Bash", "prefix": "curl -H 'Bearer " + "t" * 30 + "'"}}
    assert redact_record(rec) == (None, "trigger held a secret")


def test_other_fields_are_redacted_and_record_kept():
    rec = {"kind": "rule", "text": "Use the vault", "why": "token was ghp_" + "x" * 36,
           "quote": "my key is API_KEY=abc123", "scope": ["src/**"],
           "until": {"exists": "keys/Zq8-long-value"}}
    clean, reason = redact_record(rec, {"Zq8-long-value"})
    assert reason is None
    assert "ghp_" not in clean["why"] and "abc123" not in clean["quote"]
    assert clean["until"] == {"exists": "keys/" + MARK}
    assert clean["text"] == "Use the vault"


def test_env_files_in_subfolders_up_to_three_deep(tmp_path):
    def env(rel, value):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"X={value}\n")

    env("apps/api/.env", "api-secret-1")
    env("a/b/c/.env", "depth3-secret")
    env("a/b/c/d/.env", "depth4-secret")
    env("node_modules/pkg/.env", "nm-secret-1")
    env(".venv/.env", "venv-secret")
    env("vendor/lib/.env", "vendor-secret")
    env(".git/.env", "git-secret-1")
    env("apps/web/.env.example", "example-123")
    assert env_values(tmp_path) == {"api-secret-1", "depth3-secret"}


def test_env_files_capped_at_50(tmp_path):
    for i in range(60):
        (tmp_path / f".env.{i:02d}").write_text(f"X=value-{i:02d}\n")
    assert len(env_files(tmp_path)) == 50
