"""Local patch: a turn that never finishes ends the task (timeout) instead of holding Jarvis forever,
and a task that only drew on the overlay is not judged by a screenshot that leaves the overlay out."""

import asyncio
import time

from freefall.decide.fake import FakeDecider
from test_brain import make


def test_a_hung_turn_times_out():
    brain, provider, _, _ = make("click 10 10\n" + "x" * 4000 + "\n", delay=0.05, max_seconds=0.5)
    t0 = time.monotonic()
    result = asyncio.run(brain.run("t"))
    assert result.status == "timeout" and "did not finish" in result.error
    assert time.monotonic() - t0 < 5


def test_drawing_only_is_not_judged_by_the_verifier():
    brain, _, _, _ = make('arrow 10 10 200 200 "here"\ndone "drew it"\n', draw=True)
    brain.verifier = FakeDecider({"step_done": 0.0})  # it cannot see the arrow
    assert asyncio.run(brain.run("draw an arrow")).status == "done"
    brain, _, _, _ = make('click 10 10\ndone "clicked"\n')
    brain.verifier = FakeDecider({"step_done": 0.0})
    assert asyncio.run(brain.run("click it")).status != "done"


def test_serve_defaults_fill_only_what_the_user_left_unset(monkeypatch):
    from freefall.config import Config, apply_serve_defaults

    monkeypatch.delenv("FREEFALL_DECIDER", raising=False)
    cfg = apply_serve_defaults(Config())
    assert (cfg.provider, cfg.decider, cfg.verifier) == ("anthropic:claude-haiku-5-5", "local", "auto")
    mine = apply_serve_defaults(Config(provider="openai:gpt-6-luna", decider="fake", verifier=""))
    assert (mine.provider, mine.decider) == ("openai:gpt-6-luna", "fake")


def test_a_model_named_on_the_command_line_is_kept_even_if_it_is_the_old_default(monkeypatch):
    from freefall.config import Config, apply_serve_defaults

    monkeypatch.delenv("FREEFALL_PROVIDER", raising=False)
    cfg = apply_serve_defaults(Config(), frozenset({"provider"}))
    assert cfg.provider == Config().provider and cfg.decider == "local"
