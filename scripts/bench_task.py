"""Run tasks on the running app's brain and print how long each took (local tool).

    FREEFALL_PORT=8775 .venv/bin/python -I scripts/bench_task.py drive "open YouTube" "..."

Needs Freefall running and connected. Per-turn numbers come from the newest
session log in runs/ (log_sessions = true).
"""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

RUNS = Path(__file__).resolve().parent.parent / "runs"


def turns_since(start_line: int):
    log = max(RUNS.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    rows = log.read_text().splitlines()[start_line:]
    for line in rows:
        e = json.loads(line)
        if e.get("type") == "turn_done":
            text = e["text"].replace("\n", " | ")[:90]
            print(f"    turn {e['turn']}: first token {e['ttft_ms']:5.0f} ms, out {e.get('output_tokens')}  {text}")
        elif e.get("type") == "run_done":
            print(f"    -> {e['status']}: {e.get('summary') or e.get('error') or ''}"[:160])


def log_len():
    logs = list(RUNS.glob("*.jsonl"))
    return len(max(logs, key=lambda p: p.stat().st_mtime).read_text().splitlines()) if logs else 0


async def main(mode, tasks):
    env = {
        "FREEFALL_PORT": os.environ.get("FREEFALL_PORT", "8775"),
        "PATH": "/usr/bin:/bin",
        "HOME": os.environ["HOME"],
    }
    params = StdioServerParameters(command=sys.executable, args=["-m", "freefall.cli", "mcp"], env=env)
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        for text in tasks:
            start = log_len()
            t0 = time.perf_counter()
            res = await s.call_tool("freefall_run_task", {"text": text, "mode": mode})
            if res.isError:
                print(f"{text!r}: {res.content[0].text}")
                continue
            tid = json.loads(res.content[0].text)["task_id"]
            while True:
                await asyncio.sleep(0.25)
                st = json.loads((await s.call_tool("freefall_task_status", {"id": tid})).content[0].text)
                if st["state"] in ("done", "stopped"):
                    break
            print(f"{text!r}: {st['state']} in {time.perf_counter() - t0:.1f} s")
            turns_since(start)
            await asyncio.sleep(1.5)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2:]))
