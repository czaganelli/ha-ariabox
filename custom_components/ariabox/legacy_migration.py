"""Safely migrate automatically generated Ariabox Legacy entity IDs."""

import logging

from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import DOMAIN
from .legacy_names import legacy_old_ids, legacy_target_id

_LOGGER = logging.getLogger(__name__)


def migrate_legacy_entities(hass, config_entry):
    """Rename only known wrong IDs of the given Legacy config entry.

    Preserve every unique_id, the climate entity, and customized entity IDs.
    Never overwrite an existing sensor/switch, including old YAML entities.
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
            # Entity ID deliberately customized, or from an unknown version.
            _LOGGER.debug("Preserving customized Legacy entity ID %s", old_id)
            continue
        # The target may still belong to an old manual YAML sensor.
        if registry.async_get(target_id) is not None or hass.states.get(target_id):
            _LOGGER.warning(
                "Cannot rename %s to %s: destination already in use; "
                "remove the duplicate definition manually after a backup",
                old_id, target_id,
            )
            continue
        try:
            registry.async_update_entity(old_id, new_entity_id=target_id)
            _LOGGER.info("Migrated Legacy entity %s -> %s", old_id, target_id)
        except (ValueError, KeyError) as exc:
            _LOGGER.warning(
                "Cannot rename Legacy entity %s -> %s: %s",
                old_id, target_id, exc,
            )
