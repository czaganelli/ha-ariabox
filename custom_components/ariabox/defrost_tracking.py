"""Track defrost transitions without inventing timestamps from Modbus data."""


def observe_defrost(previous_active, raw_value, last_start, observed_at):
    """Return (active, last_start, changed) for an observed register value.

    On startup, an already-active unit without a recorded event gets the
    first observation time. Persisted times are never overwritten merely
    because the unit is still active after restarting Home Assistant.
    """
    if raw_value not in (0,1):
        return previous_active,last_start,False
    active=raw_value==1
    changed=active and (previous_active is False or (previous_active is None and last_start is None))
    return active,observed_at if changed else last_start,bool(changed)
