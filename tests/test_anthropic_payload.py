"""Anthropic request shape: effort, thinking and the cached system prompt (local patch)."""

from freefall.config import Config
from freefall.providers.anthropic import build_payload, create
from freefall.types import Message

MSGS = [Message("system", "sys"), Message("user", "task")]


def test_default_payload_is_unchanged():
    p = build_payload("claude-haiku-5-5", MSGS, [], 100)
    assert p["system"] == "sys" and "output_config" not in p and "thinking" not in p


def test_effort_thinking_and_cache():
    p = build_payload("claude-haiku-5-5", MSGS, [], 100, effort="low", thinking="disabled", cache=True)
    assert p["output_config"] == {"effort": "low"}
    assert p["thinking"] == {"type": "disabled"}
    assert p["system"] == [{"type": "text", "text": "sys", "cache_control": {"type": "ephemeral"}}]


def test_create_reads_config():
    cfg = Config(anthropic_effort="low", anthropic_thinking="disabled")
    p = create("claude-haiku-5-5", cfg)
    assert (p.effort, p.thinking, p.cache) == ("low", "disabled", True)
