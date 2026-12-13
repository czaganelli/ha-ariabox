"""Naming policy for the original Ariabox Legacy YAML entities.

Keep unique IDs independent from these display IDs to preserve registry history.
"""
import re

_NAMES = {
    "legacy_power": ("consumo_istantaneo", "consumo_istantaneo"),
    "legacy_energy": ("consumo", "consumo"),
    "legacy_pressure": ("pressione", "pressione"),
    "legacy_5": ("temperatura", "temperatura"),
    "pressure_reset": ("reset_pressione", "reset_pressione"),
    "fan_total_power": ("potenza_totale_ventole", "potenza_totale_ventole"),
}

_FAN_SUFFIXES = {
    "3": ("ventola_{n}", "ventola_{n}_velocita"),
    "31": ("consumo_ventola_{n}", "ventola_{n}_potenza"),
    "10": ("allarme_1_ventola_{n}", "ventola_{n}_allarme_1"),
    "17": ("allarme_2_ventola_{n}", "ventola_{n}_allarme_2"),
    "reset": ("reset_ventola_{n}", "reset_ventola_{n}"),
}


def legacy_name_parts(key):
    """Return original YAML prefix and previous HA entity-name suffix."""
    key = str(key)
    if key in _NAMES:
        return _NAMES[key]
    match = re.fullmatch(r"fan_([1-3])_(3|31|10|17|reset)", key)
    if not match:
        return None
    n, address = match.groups()
    return tuple(value.format(n=n) for value in _FAN_SUFFIXES[address])


def legacy_target_id(domain, device_slug, key):
    """Return desired legacy entity_id (climate is never included)."""
    parts = legacy_name_parts(key)
    if parts is None:
        return None
    return f"{domain}.{parts[0]}_{device_slug}"


def legacy_old_ids(domain, device_slug, key):
    """Only known auto-generated IDs are eligible for migration.

    Never match an arbitrary entity ID as that might be a user's own naming.
    """
    parts = legacy_name_parts(key)
    if parts is None:
        return ()
    prefix, old_suffix = parts
    return tuple(
        f"{domain}.{device_slug}_{suffix}"
        for suffix in dict.fromkeys((old_suffix, prefix))
    )


def can_reclaim_orphan_modbus(entry, state, home_assistant_running):
    """Allow only an unowned, inactive YAML Modbus registry entry to be removed.

    This is purposefully conservative: a disconnected entity, a disabled entity
    or a config-entry-owned entity must never be treated as abandoned YAML.
    The caller must also verify the exact target ID and the new entity's ID.
    """
    return bool(
        home_assistant_running
        and entry is not None
        and entry.platform == "modbus"
        and entry.config_entry_id is None
        and entry.disabled_by is None
        and state is None
    )
