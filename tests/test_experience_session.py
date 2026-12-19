"""Local patch: a session records tasks, learns from a correction, recalls the
lesson on a later task, and answers teach commands without the planner."""

import asyncio
import json

from freefall.providers.fake import FakeProvider
from brain_host import as_brain_host
from test_server import ack, client, send, until

LESSON = "To edit a sent message, right-click it and choose Edit."


async def run_tasks(ws, s, texts):
    """Each text as a user task, every command acknowledged, until Jarvis is idle again."""
    for text in texts:
        await send(ws, "input.text.append", text=text)
        async with asyncio.timeout(10):
            while True:
                e = json.loads(await ws.recv())
                if e["type"] == "computer.commands":
                    await ack(ws, e["data"]["cmds"][0])
                if e["type"] == "computer.label.updated" and e["data"].get("label") == "Listening":
                    break


def planner(monkeypatch, seen):
    class Planner(FakeProvider):
        async def stream(self, messages, *a, **kw):
            if messages[0].content.startswith("You keep a notebook"):
                seen.append(("distill", messages[-1].content))
                yield LESSON
                return
            seen.append(("plan", messages[-1].content))
            yield "press cmd+l\n"
            yield 'done "ok"\n'

    monkeypatch.setattr("freefall.server.session.get_provider", lambda *_: Planner())


def test_correction_becomes_a_lesson_that_is_recalled(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    seen = []
    planner(monkeypatch, seen)

    async def run():
        async with client("background", platform="macos") as (ws, s):
            s.cfg.provider = "openrouter:test/planner"
            await send(ws, "memory.set", text="x")
            await run_tasks(ws, s, ["remove the last word from my whatsapp message"])
            assert s.exp.last()["outcome"] == "success"
            await run_tasks(ws, s, ["no, use the edit feature in whatsapp"])
            for _ in range(100):
                if s.exp.lessons():
                    break
                await asyncio.sleep(0.02)
            first = s.exp.db.execute("select outcome from episodes order by id limit 1").fetchone()[0]
            assert first == "corrected" and [lesson.text for lesson in s.exp.lessons()] == [LESSON]
            distilled = [c for kind, c in seen if kind == "distill"][0]
            assert "use the edit feature" in distilled and '"steps": "press cmd+l"' in distilled
            await run_tasks(ws, s, ["edit the whatsapp message"])
            last_plan = [c for kind, c in seen if kind == "plan"][-1]
            assert "Lessons from earlier attempts" in last_plan and LESSON in last_plan
            # Teaching is answered from the store: no planner call.
            planned = len(seen)
            await send(ws, "input.text.append", text="Jarvis, remember that I prefer short replies")
            await until(ws, "say", text="Got it. I'll remember: I prefer short replies")
            assert len(seen) == planned
            assert any(lesson.source == "user" for lesson in s.exp.lessons())

    asyncio.run(run())


def test_memory_off_keeps_nothing(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    planner(monkeypatch, [])

    async def run():
        async with client("background", platform="macos") as (ws, s):
            s.cfg.provider = "openrouter:test/planner"
            await run_tasks(ws, s, ["open the menu"])
            assert s.exp is None

    asyncio.run(run())


def test_again_after_a_scroll_still_scrolls_with_memory_on(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    seen = []
    planner(monkeypatch, seen)

    async def run():
        async with client("background", platform="macos") as (ws, s):
            s.cfg.provider = "openrouter:test/planner"
            await send(ws, "memory.set", text="x")
            await run_tasks(ws, s, ["open the downloads folder"])
            await send(ws, "input.text.append", text="scroll down 2")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert c["line"].startswith("scroll")
            await ack(ws, c)
            await asyncio.wait_for(s.job, 1)
            planned = len(seen)
            await send(ws, "input.text.append", text="again")
            c = (await until(ws, "computer.commands"))["cmds"][0]
            assert c["line"].startswith("scroll") and len(seen) == planned
            await ack(ws, c)

    asyncio.run(run())
