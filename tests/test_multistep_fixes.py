"""Local patches: hover-reveal clicks, tool-call markup, refused-step feedback."""

from types import SimpleNamespace

from freefall.commands import parse_all
from freefall.server.dispatch import stale


def frame(seq, t, jpeg):
    return SimpleNamespace(seq=seq, t=t, width=100, height=100, jpeg=jpeg, meta={"display": 0})


def test_inspect_and_move_are_never_stale():
    old, new = frame(1, 0.0, b"a"), frame(2, 5.0, b"b")
    for line in ("inspect 10 10 20 20", "move 50 50"):
        (cmd,) = parse_all(line, width=100, height=100)
        assert stale(cmd, old, new, 10.0) is False


def test_tool_call_markup_becomes_commands():
    cmds = parse_all(
        '<parameter name="click">60 45</parameter>\n<parameter name="say">Chat is open.</parameter>',
        width=100,
        height=100,
    )
    assert [c.raw for c in cmds] == ["click 60 45", 'say "Chat is open."']


def test_natural_spellings_of_clicks():
    cmds = parse_all("right-click 82 27\ndouble-click 10 10\nhover 5 6\nright click 1 2", width=100, height=100)
    assert [c.raw for c in cmds] == ["click 82 27 right", "double 10 10", "move 5 6", "click 1 2 right"]


def test_tagged_alias():
    (cmd,) = parse_all('<parameter name="right-click">82 27</parameter>', width=100, height=100)
    assert cmd.raw == "click 82 27 right"
