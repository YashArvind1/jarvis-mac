"""settled_wait: a wait ends once the screen changed and went still (local patch)."""

import asyncio
import time

from freefall.capture.ring import FrameRing
from freefall.server.dispatch import settled_wait
from freefall.types import Frame


def frame(t, changed=True):
    return Frame(jpeg=b"x", width=1, height=1, t=t, changed=changed)


def test_ends_soon_after_the_screen_settles():
    async def run():
        ring = FrameRing()

        async def page_loads():
            for _i in range(3):  # three changes 50 ms apart, then still
                await asyncio.sleep(0.05)
                ring.push(frame(time.monotonic()))

        asyncio.ensure_future(page_loads())
        return await settled_wait(ring, 3000, time.monotonic, settle_s=0.2)

    waited = asyncio.run(run())
    assert 0.3 < waited < 0.8, waited


def test_a_screen_that_never_changes_waits_the_full_time():
    waited = asyncio.run(settled_wait(FrameRing(), 300, time.monotonic, settle_s=0.05))
    assert waited >= 0.29


def test_a_change_just_before_the_wait_counts():
    ring = FrameRing()
    ring.push(frame(time.monotonic()))
    waited = asyncio.run(settled_wait(ring, 3000, time.monotonic, settle_s=0.1))
    assert waited < 0.4, waited
