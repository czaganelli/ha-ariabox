from homeassistant.components.sensor import SensorEntity
from .entity import AriaboxEntity
from .legacy_names import legacy_entity_name
from .const import DOMAIN,SENSORS,SECOND_SENSORS
from .extra_modbus import ExtraSensor, iter_definitions

async def async_setup_entry(hass,entry,async_add_entities):
    c=hass.data[DOMAIN][entry.entry_id]
    if entry.data.get("model") == "extra":
        async_add_entities([
            ExtraSensor(c, entry, key, definition)
            for key, kind, definition in iter_definitions(entry.data)
            if kind == "sensor"
        ])
        return
    if c.legacy:
        async_add_entities([LegacySensor(c,entry,*s) for s in [("power","Consumo istantaneo","kW","power",.01,"measurement"),("energy","Consumo","kWh","energy",1,"total_increasing"),("pressure","Pressione","Pa","pressure",1,"measurement"),(5,"Temperatura","°C","temperature",.1,"measurement")]])
    else:
        async_add_entities([AriaboxSensor(hass.data[DOMAIN][entry.entry_id],entry,s) for s in SENSORS + (SECOND_SENSORS if entry.data.get("second_compressor",False) else [])])

    c=hass.data[DOMAIN][entry.entry_id]
    if c.fans:
        async_add_entities([FanSensor(c,entry,i,a,n,u,d) for i in range(1,len(c.fans)+1)
            for a,n,u,d in [(3,"Velocità","rpm",None),(31,"Potenza","W","power"),(10,"Allarme 1",None,None),(17,"Allarme 2",None,None)]]+[FanTotal(c,entry,"fan_total_power")])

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

class FanSensor(AriaboxEntity,SensorEntity):
    def __init__(self,c,entry,i,a,n,u,d):
        super().__init__(c,entry,f"fan_{i}_{a}")
        self.key=(i,a)
        # HA 2026.11+ composes the device and entity names in the UI;
        # never embed the device name in the entity's own name.
        self._attr_name=(
            legacy_entity_name(f"fan_{i}_{a}")
            if c.legacy and entry.data.get("legacy_names", True)
            else f"Ventola {i} {n}"
        )
        self._attr_native_unit_of_measurement=u
        self._attr_device_class=d
    @property
    def available(self):return super().available and self.key in self.coordinator.data
    @property
    def native_value(self):return self.coordinator.data.get(self.key)

class FanTotal(AriaboxEntity,SensorEntity):
    _attr_name="Potenza totale ventole"
    _attr_native_unit_of_measurement="W"

    def __init__(self,c,entry,key):
        super().__init__(c,entry,key)
        if c.legacy and entry.data.get("legacy_names", True):
            self._attr_name=legacy_entity_name(key)

    _attr_device_class="power"
    @property
    def available(self):return super().available and all((i,31) in self.coordinator.data for i in range(1,len(self.coordinator.fans)+1))
    @property
    def native_value(self):
        if self.available:return sum(self.coordinator.data[(i,31)] for i in range(1,len(self.coordinator.fans)+1))

class LegacySensor(AriaboxEntity,SensorEntity):
    def __init__(self,c,entry,key,name,unit,device,scale,state_class):
        super().__init__(c,entry,f"legacy_{key}")
        self.key=key
        self.scale=scale
        self._attr_name=(
            legacy_entity_name(f"legacy_{key}")
            if entry.data.get("legacy_names", True)
            else name
        )
        self._attr_native_unit_of_measurement=unit
        self._attr_device_class=device
        self._attr_state_class=state_class
    @property
    def available(self):return super().available and self.key in self.coordinator.data
    @property
    def native_value(self):
        v=self.coordinator.data.get(self.key)
        if v is None:return None
        if self.key in (5,"pressure") and v>=32768:v-=65536
        return round(v*self.scale,2)
