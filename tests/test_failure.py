import pytest

from nsit.failure import suggested_prefix


@pytest.mark.parametrize("command, prefix", [
    ("npm test", "npm test"),
    ("npm run build -- --prod", "npm run"),
    ("pytest -x tests/", "pytest"),
    ("python manage.py migrate", "python"),
    ("cd web && pnpm lint", "pnpm lint"),
    ("FOO=1 make deploy", "make deploy"),
    ("cargo build --release", "cargo build"),
    ("", None),
])
def test_suggested_prefix(command, prefix):
    assert suggested_prefix(command) == prefix
