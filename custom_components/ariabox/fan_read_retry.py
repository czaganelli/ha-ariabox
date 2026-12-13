"""Bounded retry for intermittent Legacy fan-speed register reads.

Only one extra read is attempted, with a short settling delay. No last-known
value is emitted when both attempts fail, so entity availability remains honest.
"""
import asyncio


async def read_fan_speed_once_more(read_value, *, sleep=asyncio.sleep, delay=0.2):
    """Retry a failed Legacy fan-speed input-register read exactly once."""
    try:
        return await read_value()
    except Exception:
        await sleep(delay)
        return await read_value()
