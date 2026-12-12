"""Optional YAML-defined Modbus binary sensors."""

from homeassistant.components.binary_sensor import BinarySensorEntity

from .const import DOMAIN
from .extra_modbus import ExtraBinarySensor, iter_definitions


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.data.get("model") != "extra":
        return
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            ExtraBinarySensor(coordinator, entry, key, definition)
            for key, kind, definition in iter_definitions(entry.data)
            if kind == "binary_sensor"
        ]
    )
