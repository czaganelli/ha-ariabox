"""Migrate Ariabox Legacy IDs and reclaim verified abandoned YAML Modbus IDs."""

import logging

from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import async_get_platforms
from homeassistant.util import slugify

from .const import DOMAIN
from .legacy_names import (
    can_reclaim_orphan_modbus,
    legacy_old_ids,
    legacy_target_id,
)

_LOGGER = logging.getLogger(__name__)


def migrate_legacy_entities(hass, config_entry, *, reclaim_orphans=False):
    """Migrate only recognized generated IDs and proven orphan Modbus YAML IDs.

    At startup no stale entry is removed; only after HA has started is
    reclamation allowed. A restored unavailable state is not a running entity.
    Never delete a live platform entity, an owned/disabled registry record, or
    a registry entry belonging to another integration. Recorder data untouched.
    """
    if (
        config_entry.data.get("model") != "legacy"
        or not config_entry.data.get("legacy_names", True)
    ):
        return

    registry = er.async_get(hass)
    device_slug = slugify(config_entry.title)
    specs = [
        ("sensor", "legacy_power"),
        ("sensor", "legacy_energy"),
        ("sensor", "legacy_pressure"),
        ("sensor", "legacy_5"),
        ("sensor", "fan_total_power"),
        ("switch", "pressure_reset"),
    ]
    for fan_number in range(1, config_entry.data.get("fan_count", 0) + 1):
        for suffix in ("3", "31", "10", "17"):
            specs.append(("sensor", f"fan_{fan_number}_{suffix}"))
        specs.append(("switch", f"fan_{fan_number}_reset"))

    # Collect actual Modbus entities, as opposed to their restored ghost states.
    # This is checked even if the old state is 'unavailable'.
    active_modbus = {
        entity_id
        for platform in async_get_platforms(hass, "modbus")
        for entity_id in platform.entities
    }
    # is_running also covers STARTING; never reclaim until RUNNING.
    can_reclaim_now = reclaim_orphans and hass.state is CoreState.running

    for domain, key in specs:
        unique_id = f"{config_entry.entry_id}_{key}"
        old_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
        if old_id is None:
            continue
        target_id = legacy_target_id(domain, device_slug, key)
        if target_id is None or old_id == target_id:
            continue
        if old_id not in legacy_old_ids(domain, device_slug, key):
            _LOGGER.debug("Preserving customized Legacy entity ID %s", old_id)
            continue
        # The registry entry is matched by its unique ID above; never rename
        # an entity merely because another device uses a similar entity ID.

        incumbent = registry.async_get(target_id)
        state = hass.states.get(target_id)
        if incumbent is not None or state is not None:
            if can_reclaim_orphan_modbus(
                incumbent,
                state,
                can_reclaim_now,
                target_id in active_modbus,
            ):
                try:
                    registry.async_remove(target_id)
                    # HA may retain the unavailable/restored ghost state
                    # until it processes the registry update event. Clear it
                    # only if it is *still* the verified restored state and
                    # there is no corresponding active Modbus platform entity.
                    lingering = hass.states.get(target_id)
                    if (
                        lingering is not None
                        and lingering.state == "unavailable"
                        and lingering.attributes.get("restored") is True
                        and target_id not in active_modbus
                    ):
                        hass.states.async_remove(target_id)
                    _LOGGER.info(
                        "Reclaimed abandoned Modbus YAML entity %s; "
                        "existing Recorder history is kept",
                        target_id,
                    )
                except (KeyError, ValueError) as exc:
                    _LOGGER.warning(
                        "Cannot reclaim abandoned YAML entity %s: %s",
                        target_id, exc,
                    )
                    continue
            else:
                _LOGGER.warning(
                    "Cannot migrate %s -> %s: existing entity is not a "
                    "verified inactive Modbus YAML orphan. "
                    "platform=%s config_entry_id=%s disabled_by=%s "
                    "state=%s restored=%s active_modbus=%s "
                    "(reclaim_after_start=%s). No data was removed",
                    old_id,
                    target_id,
                    getattr(incumbent, "platform", None),
                    getattr(incumbent, "config_entry_id", None),
                    getattr(incumbent, "disabled_by", None),
                    getattr(state, "state", None),
                    getattr(state, "attributes", {}).get("restored"),
                    target_id in active_modbus,
                    can_reclaim_now,
                )
                continue

        if registry.async_get(target_id) is not None or hass.states.get(target_id):
            _LOGGER.warning("Legacy target %s is still occupied", target_id)
            continue
        try:
            registry.async_update_entity(old_id, new_entity_id=target_id)
            _LOGGER.info("Migrated Legacy entity %s -> %s", old_id, target_id)
        except (ValueError, KeyError) as exc:
            _LOGGER.warning(
                "Cannot rename Legacy entity %s -> %s: %s",
                old_id, target_id, exc,
            )
