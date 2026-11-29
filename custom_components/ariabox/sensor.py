from homeassistant.components.sensor import SensorEntity
from .entity import AriaboxEntity
from .const import DOMAIN,SENSORS,SECOND_SENSORS

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([AriaboxSensor(hass.data[DOMAIN][entry.entry_id],entry,s) for s in SENSORS + (SECOND_SENSORS if entry.data.get("second_compressor",False) else [])])

class AriaboxSensor(AriaboxEntity,SensorEntity):
    def __init__(self,coordinator,entry,s):
        name,self.address,_,self.signed,self.scale,unit,device_class=s
        super().__init__(coordinator,entry,self.address)
        self._attr_name=name
        self._attr_native_unit_of_measurement=unit
        self._attr_device_class=device_class

    @property
    def available(self):
        return super().available and self.address in self.coordinator.data

    @property
    def native_value(self):
        v=self.coordinator.data.get(self.address)
        if v is None:return None
        if self.signed and v>=32768:v-=65536
        return round(v*self.scale,1) if self.scale!=1 else v
