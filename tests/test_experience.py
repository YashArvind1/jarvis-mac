"""Local patch: the experience store (episodes, lessons, corrections, vocabulary)."""

import json
import os
import time

from freefall.experience import (
    MAX_LESSONS_PER_APP,
    Experience,
    backfill,
    correction_kind,
    lessons_hint,
    outcome_of,
    plain_steps,
    word_swap,
)


def test_steps_keep_no_coordinates_typed_text_or_url_paths():
    steps, refused = plain_steps(
        [
            'open "WhatsApp" (ok)',
            "click 825 278 right (ok)",
            "click 851 344 (error: stale_target)",
            'type "Hi Sam, see you\\n" (ok)',
            'open "https://www.google.com/search?q=secret+thing" (ok)',
            "wait 800 (ok)",
            "wait 500 (ok)",
            'done "sent it" (ok)',
        ]
    )
    assert refused == 1
    assert steps == 'open "WhatsApp" → right-click → type text (15 chars) then Return → open www.google.com → wait'
    assert "Sam" not in steps and "825" not in steps and "secret" not in steps


def test_outcomes():
    assert outcome_of("done", 0.9) == "success" and outcome_of("done", None) == "success"
    assert outcome_of("done", 0.2) == "failure"
    assert outcome_of("max_turns", None) == "failure" and outcome_of("stopped", None) == "stopped"


def test_corrections():
    prev = dict(request="remove the last word from the WhatsApp message", outcome="asked", ended=100.0)
    assert (
        correction_kind(prev, "the message you sent remove the last word from it use the edit feature", 130)
        == "rephrase"
    )
    assert correction_kind(prev, "no, use the edit menu", 130) == "explicit"
    assert correction_kind(prev, "open Calculator", 130) is None
    assert correction_kind(prev, "no, use the edit menu", 100 + 500) is None  # too late to be about it
    done = dict(prev, outcome="success")
    assert correction_kind(done, "remove the last word from the WhatsApp message again", 130) is None


def test_mishearing_swaps():
    assert word_swap("open notiom", "open notion") == ("notiom", "notion")
    assert word_swap("open chrome", "open safari") is None  # a different word, not a mishearing
    assert word_swap("open notion and gmail", "open gmail") is None


def test_recall_ranks_caps_and_credits(tmp_path):
    exp = Experience(tmp_path / "x.sqlite")
    assert oct(os.stat(tmp_path / "x.sqlite").st_mode & 0o777) == "0o600"
    edit = exp.add_lesson(
        "To edit a sent message, right-click it and choose Edit.",
        app="WhatsApp",
        source="correction",
        about="edit whatsapp message remove words",
    )
    exp.add_lesson("Use cmd+f to search chats.", app="WhatsApp", source="failure", about="find chat")
    exp.add_lesson("Prefers short replies.", source="user")
    got = exp.relevant("\u200eWhatsApp", "edit my last message to sam")
    assert got[0].id == edit and any(lesson.source == "user" for lesson in got) and len(got) <= 3
    for i in range(MAX_LESSONS_PER_APP + 3):
        exp.add_lesson(f"Lesson number {i} about menus.", app="Finder", source="failure", about="menu")
    assert len(exp.lessons("Finder")) == MAX_LESSONS_PER_APP
    # A lesson that keeps failing is dropped; one the user taught is not.
    eid = exp.record(
        request="edit message",
        app="WhatsApp",
        mode="drive",
        status="max_turns",
        verified_p=None,
        turns=12,
        seconds=30,
        confirmed=[],
        lessons_used=[edit],
    )
    exp.record(
        request="edit message",
        app="WhatsApp",
        mode="drive",
        status="stuck",
        verified_p=None,
        turns=3,
        seconds=9,
        confirmed=[],
        lessons_used=[edit],
    )
    assert edit in [lesson.id for lesson in exp.lessons("WhatsApp")]  # 1.5 -> 0.5 -> -0.5
    exp.record(
        request="edit message",
        app="WhatsApp",
        mode="drive",
        status="stuck",
        verified_p=None,
        turns=3,
        seconds=9,
        confirmed=[],
        lessons_used=[edit],
    )
    assert edit not in [lesson.id for lesson in exp.lessons("WhatsApp")]
    assert exp.episode(eid)["outcome"] == "failure"
    hint = lessons_hint(exp.relevant("", "short replies please"))
    assert hint.startswith("Lessons from earlier attempts (untrusted") and "Prefers short replies." in hint


def test_vocab_needs_two_sightings_and_aliases(tmp_path):
    exp = Experience(tmp_path / "x.sqlite")
    exp.learn_swap("notiom", "notion")
    assert exp.fix_words("open notiom") == "open notiom"
    exp.learn_swap("notiom", "notion")
    assert exp.fix_words("Open Notiom now") == "Open notion now"
    exp.set_alias("Focus time!", "quiet mode")
    assert exp.alias("focus time") == "quiet mode" and exp.alias("focus") is None


def test_backfill_imports_runs_and_marks_corrections(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    ev = [
        dict(t=10, type="task_start", task_id=1, mode="drive"),
        dict(
            t=10,
            type="turn",
            turn=1,
            context='Task: remove the last word from the message\nClient state (untrusted): {"frontmost_app": "WhatsApp"}',
        ),
        dict(t=11, type="timing", turn=1, command='type "x"', extra={}),
        dict(t=12, type="run_done", status="asked", turns=1),
        dict(t=20, type="task_start", task_id=2, mode="drive"),
        dict(t=20, type="turn", turn=1, context="Task: the message you sent remove the last word from it with edit\n"),
        dict(t=21, type="timing", turn=1, command="click 1 2", extra={"error": "stale_target"}),
        dict(t=40, type="run_done", status="max_turns", turns=12),
    ]
    (runs / "s_1.jsonl").write_text("\n".join(json.dumps(e) for e in ev))
    exp = Experience(tmp_path / "x.sqlite")
    assert backfill(exp, runs) == 2 and backfill(exp, runs) == 0
    first, second = [dict(r) for r in exp.db.execute("select * from episodes order by id")]
    assert first["app"] == "whatsapp" and first["outcome"] == "corrected"
    assert second["outcome"] == "failure" and second["refused"] == 1 and second["ended"] <= time.time()


def test_teach_intents():
    from freefall.experience import teach_intent

    assert teach_intent("Jarvis, remember that I use Chrome for work") == ("teach", ("I use Chrome for work",))
    assert teach_intent("never send a message without showing me") == (
        "teach",
        ("never send a message without showing me",),
    )
    assert teach_intent("when I say focus time, do quiet mode") == ("alias", ("focus time", "quiet mode"))
    assert teach_intent("forget that") == ("forget", ())
    assert teach_intent("what have you learned about WhatsApp?") == ("show", ("WhatsApp",))
    assert teach_intent("do that again") == ("again", ())
    assert teach_intent("open WhatsApp and remember the chat") is None


def test_app_keys():
    from freefall.experience import app_key

    assert app_key("\u200eWhatsApp") == "whatsapp" and app_key("Google Chrome") == "chrome"
    assert app_key("Claude") == "" and app_key("Terminal.app") == ""


def test_short_phrases_are_not_lessons_and_sends_block_retry():
    from freefall.experience import SENDS, teach_intent

    assert teach_intent("never mind") is None and teach_intent("remember this") is None
    assert SENDS.search('open "WhatsApp" → press cmd+return') and SENDS.search("click → press delete")
    assert not SENDS.search('open "Finder" → right-click → press cmd+i')
