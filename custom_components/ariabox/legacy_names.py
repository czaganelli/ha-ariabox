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
    # Some HA versions prepend the device slug to the explicit, already
    # device-suffixed suggested object ID (e.g. ariabox_10_consumo_istantaneo_ariabox_10).
    # Recognize ONLY names generated from known legacy keys. Never migrate
    # arbitrary user-customized entity IDs.
    suffixes = dict.fromkeys((old_suffix, prefix))
    return tuple(dict.fromkeys(
        [f"{domain}.{device_slug}_{suffix}" for suffix in suffixes]
        + [f"{domain}.{device_slug}_{prefix}_{device_slug}"]
    ))


def can_reclaim_orphan_modbus(
    entry, state, home_assistant_running, active_platform=False
):
    """Allow replacing only an abandoned Modbus YAML entity registry entry.

    Home Assistant restores orphaned entries as unavailable with the
    'restored: true' attribute, so checking state is None alone is not enough.
    Never reclaim a live platform entity, or an unrelated registry record.
    """
    if (
        not home_assistant_running
        or active_platform
        or entry is None
        or entry.platform != "modbus"
        or entry.config_entry_id is not None
        or entry.disabled_by is not None
    ):
        return False

    return state is None or (
        state.state == "unavailable"
        and getattr(state, "attributes", {}).get("restored") is True
    )


# Friendly names matching the original YAML-defined Legacy sensors.
# Entity IDs are managed independently by legacy_target_id().
_LEGACY_DISPLAY_LABELS = {
    "legacy_power": "Consumo istantaneo",
    "legacy_energy": "Consumo",
    "legacy_pressure": "Pressione",
    "legacy_5": "Temperatura",
    "fan_total_power": "Potenza totale ventole",
    "pressure_reset": "Reset pressione",
}

_FAN_DISPLAY_LABELS = {
    "3": "Ventola {n}",
    "31": "Consumo Ventola {n}",
    "10": "Allarme 1 Ventola {n}",
    "17": "Allarme 2 Ventola {n}",
    "reset": "Reset ventola {n}",
}


def legacy_display_name(device_name, key):
    """Return original YAML-style entity name, sensor first and device last.

    For example: 'Consumo istantaneo Ariabox 09' and
    'Ventola 1 Ariabox 09'. Unknown keys are left to their entity classes.
    """
    label = legacy_entity_name(key)
    return f"{label} {device_name}" if label else None


def legacy_entity_name(key):
    """Legacy YAML measurement label without the device name.

    HA 2026.11 and later compose device + entity names for default display,
    even for entities whose suggested entity ID uses the old YAML pattern.
    """
    key = str(key)
    label = _LEGACY_DISPLAY_LABELS.get(key)
    if label is not None:
        return label
    match = re.fullmatch(r"fan_([1-3])_(3|31|10|17|reset)", key)
    if match is None:
        return None
    number, address = match.groups()
    return _FAN_DISPLAY_LABELS[address].format(n=number)
