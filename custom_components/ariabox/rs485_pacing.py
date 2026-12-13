"""Sequential RS485 TCP request pacing for Ariabox Legacy gateways.

The caller holds the shared gateway asyncio lock while awaiting run().
The delay is measured from the PREVIOUS request's completion, including
timeouts; sleeping after a completed operation prevents back-to-back RTU
traffic without adding latency before the first transaction.
"""
import asyncio
import time


class LegacyRequestPacer:
    def __init__(self):
        self.last_finished_at = None

    async def run(
        self, operation, gap_ms, *, monotonic=time.monotonic, sleep=asyncio.sleep
    ):
        gap_seconds = max(0, int(gap_ms)) / 1000.0
        if gap_seconds and self.last_finished_at is not None:
            remaining = self.last_finished_at + gap_seconds - monotonic()
            if remaining > 0:
                await sleep(remaining)
        try:
            return await operation()
        finally:
            # Even a timed-out request should be followed by a quiet interval.
            self.last_finished_at = monotonic()
