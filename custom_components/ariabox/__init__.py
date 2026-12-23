from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, callback
from .const import DOMAIN, SECOND_SENSORS
from homeassistant.helpers import entity_registry as er, device_registry as dr
from .coordinator import AriaboxCoordinator
from .legacy_migration import migrate_legacy_entities
from homeassistant.exceptions import ConfigEntryError

async def async_setup(hass, config):
    """Native Ariabox climate models use the shared HA Modbus manager."""
    return True


async def async_setup_entry(hass,entry):
    if entry.data.get("model") == "extra":
        # Never destroy registered sensors or recorder history automatically.
        # The removed YAML extra_modbus gateway must be deleted explicitly
        # through Home Assistant's device/integration settings.
        raise ConfigEntryError(
            "extra_modbus has been retired. Remove this legacy gateway "
            "config entry manually after checking its historical entities."
        )

    coordinator=AriaboxCoordinator(hass,entry)
    try:
        await coordinator.async_load_alarms()
        await coordinator.async_load_defrost()
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        coordinator.close()
        raise
    hass.data.setdefault(DOMAIN,{})[entry.entry_id]=coordinator
    registry=er.async_get(hass)
    if coordinator.legacy or not entry.data.get("second_compressor",False):
        for sensor in SECOND_SENSORS:
            entity_id=registry.async_get_entity_id("sensor",DOMAIN,f"{entry.entry_id}_{sensor[1]}")
            if entity_id:
                registry.async_remove(entity_id)
    devices=dr.async_get(hass)
    device=next((device for device in dr.async_entries_for_config_entry(devices,entry.entry_id)
                 if (DOMAIN,entry.entry_id) in device.identifiers),None)
    if device:
        devices.async_update_device(device.id,name=entry.title)
    await hass.config_entries.async_forward_entry_setups(entry,["sensor","climate","switch"])
    if coordinator.legacy and entry.data.get("legacy_names", True):
        # Wait until all YAML platforms have finished starting. Deleting any
        # registry entry earlier can mistakenly reclaim a still-loading entity.
        @callback
        def reclaim_after_start(_event=None):
            pending = hass.data.get("ariabox_legacy_reclaim_listeners", {})
            pending.pop(entry.entry_id, None)
            if (entry.entry_id in hass.data.get(DOMAIN, {})
                    and hass.state is CoreState.running):
                migrate_legacy_entities(
                    hass, entry, reclaim_orphans=True
                )

        if hass.state is CoreState.running:
            reclaim_after_start()
        else:
            unsubscribe = hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, reclaim_after_start
            )
            hass.data.setdefault(
                "ariabox_legacy_reclaim_listeners", {}
            )[entry.entry_id] = unsubscribe
    return True

async def async_unload_entry(hass,entry):
    unsubscribe = hass.data.get("ariabox_legacy_reclaim_listeners", {}).pop(
        entry.entry_id, None
    )
    if unsubscribe is not None:
        unsubscribe()
    platforms = ["sensor", "climate", "switch"]
    if await hass.config_entries.async_unload_platforms(entry, platforms):
        hass.data[DOMAIN].pop(entry.entry_id).close()
        return True
    return False
