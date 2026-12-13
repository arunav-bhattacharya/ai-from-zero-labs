# tests/test_setup.py: your first test. It needs no network and no API key.
# Run it from the repo root:  uv run pytest tests -q
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_python_is_the_course_version():
    assert sys.version_info[:2] == (3, 13)


def test_locked_sdks_import():
    import anthropic
    import openai
    assert anthropic.__version__.startswith("2.")
    assert openai.__version__.startswith("3.")


def test_sample_bills_load():
    bills = json.loads((ROOT / "data" / "bills.json").read_text())
    assert len(bills) >= 5
    for bill in bills:
        assert bill["id"].startswith("B-")
        assert bill["amount"] > 0
        assert bill["status"] in {"due", "paid", "late"}


def test_no_key_in_sample_config():
    text = (ROOT / ".env.example").read_text()
    assert "sk-" not in text and "API_KEY=" not in text


def test_git_ignores_local_settings():
    ignored = (ROOT / ".gitignore").read_text().split()
    assert ".env" in ignored and ".envrc" in ignored
