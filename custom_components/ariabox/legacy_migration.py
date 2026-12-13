"""Migrate Ariabox Legacy entity IDs and reclaim inactive old Modbus YAML IDs."""

import logging

from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import DOMAIN
from .legacy_names import (
    can_reclaim_orphan_modbus,
    legacy_old_ids,
    legacy_target_id,
)

_LOGGER = logging.getLogger(__name__)


def migrate_legacy_entities(hass, config_entry, *, reclaim_orphans=False):
    """Rename only recognized driver-generated Legacy IDs.

    At normal HA startup the first pass does not delete anything. A second
    pass, after HA_STARTED, may remove a stale *unowned* old YAML Modbus
    registry entry, but never a currently running state, a disabled entry,
    or any entry owned by another config entry. The recorder database and
    its statistic_id are never touched here.

    Explicitly customized entity IDs and the climate entity are preserved.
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

    for domain, key in specs:
        unique_id = f"{config_entry.entry_id}_{key}"
        old_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
        if old_id is None:
            continue
        target_id = legacy_target_id(domain, device_slug, key)
        if target_id is None or old_id == target_id:
            continue
        if old_id not in legacy_old_ids(domain, device_slug, key):
            # Preserve manual/custom IDs from any version.
            _LOGGER.debug("Preserving customized Legacy entity ID %s", old_id)
            continue

        incumbent = registry.async_get(target_id)
        state = hass.states.get(target_id)
        if incumbent is not None or state is not None:
            if can_reclaim_orphan_modbus(
                incumbent, state, reclaim_orphans and hass.is_running
            ):
                try:
                    # Removing an entity registry record does not delete
                    # Recorder long-term statistics. The replacement keeps
                    # the original entity_id/statistic_id.
                    registry.async_remove(target_id)
                    _LOGGER.info(
                        "Removed inactive old YAML Modbus registry entry %s "
                        "to preserve the original Legacy ID and history",
                        target_id,
                    )
                except (KeyError, ValueError) as exc:
                    _LOGGER.warning(
                        "Cannot reclaim old YAML registry ID %s: %s",
                        target_id, exc,
                    )
                    continue
            else:
                _LOGGER.warning(
                    "Cannot migrate %s -> %s: the desired ID belongs to an "
                    "active, disabled, config-entry-owned, or unverified "
                    "entity. Nothing was deleted; resolve manually if needed",
                    old_id, target_id,
                )
                continue

        # Double-check the target is free before renaming the new entry.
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
