from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

class AriaboxEntity(CoordinatorEntity):
    _attr_has_entity_name=True
    def __init__(self,coordinator,entry,key):
        super().__init__(coordinator)
        self._attr_unique_id=f"{entry.entry_id}_{key}"
        self._attr_device_info=DeviceInfo(identifiers={(DOMAIN,entry.entry_id)},
            name=entry.title,manufacturer="Ariabox",model="Modbus TCP")
