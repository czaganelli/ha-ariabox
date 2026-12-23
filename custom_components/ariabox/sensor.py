from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from .entity import AriaboxEntity
from .legacy_names import legacy_entity_name
from .const import DOMAIN,SENSORS,SECOND_SENSORS

async def async_setup_entry(hass,entry,async_add_entities):
    c=hass.data[DOMAIN][entry.entry_id]
    if c.legacy:
        async_add_entities([LegacySensor(c,entry,*s) for s in [("power","Consumo istantaneo","kW","power",.01,"measurement"),("energy","Consumo","kWh","energy",1,"total_increasing"),("pressure","Pressione","Pa","pressure",1,"measurement"),(5,"Temperatura","°C","temperature",.1,"measurement")]])
    else:
        async_add_entities(
            [AriaboxSensor(c,entry,s) for s in SENSORS + (SECOND_SENSORS if entry.data.get("second_compressor",False) else [])]
            + [LastDefrostSensor(c,entry)]
        )

    c=hass.data[DOMAIN][entry.entry_id]
    if c.fans:
        async_add_entities([FanSensor(c,entry,i,a,n,u,d) for i in range(1,len(c.fans)+1)
            for a,n,u,d in [(3,"Velocità","rpm",None),(31,"Potenza","W","power"),(10,"Allarme 1",None,None),(17,"Allarme 2",None,None)]]+[FanTotal(c,entry,"fan_total_power"),FanAlarmHistory(c,entry,"fan_alarm_history")])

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

class LastDefrostSensor(AriaboxEntity,SensorEntity):
    """Timestamp of the last observed 0→1 defrost transition."""

    _attr_name="Ultimo sbrinamento"
    _attr_device_class=SensorDeviceClass.TIMESTAMP

    def __init__(self,c,entry):
        super().__init__(c,entry,"last_defrost")

    @property
    def native_value(self):
        return self.coordinator.last_defrost


class FanSensor(AriaboxEntity,SensorEntity):
    def __init__(self,c,entry,i,a,n,u,d):
        super().__init__(c,entry,f"fan_{i}_{a}")
        self.key=(i,a)
        # Home Assistant 2026.4+ prefixes device.name even for Legacy
        # entities. Keep the entity name unprefixed to prevent duplication.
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


class FanAlarmHistory(AriaboxEntity,SensorEntity):
    _attr_name="Storico allarmi ventole"

    @property
    def native_value(self):
        return sum(not event.get("fine") for event in self.coordinator.fan_journal.events)

    @property
    def extra_state_attributes(self):
        return {"eventi":[dict(event) for event in self.coordinator.fan_journal.events]}
