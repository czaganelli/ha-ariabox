"""Delayed Modbus write confirmation without repeating the write.

Some controllers acknowledge a write while the value returned by the holding
register still reflects the previous state. Read repeatedly within a bounded
window, never send a second write as part of confirmation.
"""

import asyncio

# Initial read, followed by up to 10 seconds of settling time.
# Only readbacks are retried; the Modbus write is never repeated.
LEGACY_CONFIRM_DELAYS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.5)


class ConfirmationFailed(Exception):
    """The device did not confirm the requested value in the allowed window."""

    def __init__(self, last_value, elapsed, attempts, last_error=None):
        self.last_value = last_value
        self.elapsed = elapsed
        self.attempts = attempts
        self.last_error = last_error
        super().__init__("Modbus register write not confirmed")


async def confirm_register(
    read_value, expected, *, delays=LEGACY_CONFIRM_DELAYS, sleep=asyncio.sleep
):
    """Return only after a readback matches expected.

    read_value: an async, zero-arg callable returning a single register value.
    sleep is injectable for fast deterministic tests.

    If reads succeed but never match, preserve the last observed value.
    If no read succeeds, preserve the final read exception for diagnosis.
    """
    last_value = None
    last_error = None
    elapsed = 0.0
    attempts = 0
    for delay in delays:
        if delay:
            await sleep(delay)
            elapsed += delay
        attempts += 1
        try:
            last_value = await read_value()
        except Exception as exc:
            last_error = exc
            continue
        if last_value == expected:
            return last_value
    raise ConfirmationFailed(last_value, elapsed, attempts, last_error)
