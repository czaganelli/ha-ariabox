from homeassistant.util import slugify
import re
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

        if coordinator.legacy and entry.data.get("legacy_names",True):
            name=slugify(entry.title)
            prefixes={"legacy_power":"consumo_istantaneo","legacy_energy":"consumo","legacy_pressure":"pressione","legacy_5":"temperatura","pressure_reset":"reset_pressione"}
            prefix=prefixes.get(key)
            match=re.fullmatch(r"fan_(\d+)_(3|31|10|17|reset)",str(key))
            if match:
                i,a=match.groups()
                prefix={"3":f"ventola_{i}","31":f"consumo_ventola_{i}","10":f"allarme_1_ventola_{i}","17":f"allarme_2_ventola_{i}","reset":f"reset_ventola_{i}"}[a]
            if prefix:
                self._attr_suggested_object_id=f"{prefix}_{name}"
            elif key=="climate":
                self._attr_suggested_object_id=name
