from .const import DOMAIN, SECOND_SENSORS
from homeassistant.helpers import entity_registry as er, device_registry as dr
from .coordinator import AriaboxCoordinator

async def async_setup_entry(hass,entry):
    coordinator=AriaboxCoordinator(hass,entry)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        coordinator.close()
        raise
    hass.data.setdefault(DOMAIN,{})[entry.entry_id]=coordinator
    registry=er.async_get(hass)
    if not entry.data.get("second_compressor",False):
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
    return True

async def async_unload_entry(hass,entry):
    if await hass.config_entries.async_unload_platforms(entry,["sensor","climate","switch"]):
        hass.data[DOMAIN].pop(entry.entry_id).close()
        return True
    return False
