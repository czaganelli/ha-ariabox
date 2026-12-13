from homeassistant.components.switch import SwitchEntity
from .entity import AriaboxEntity
from .legacy_names import legacy_display_name
from .const import DOMAIN
from .extra_modbus import ExtraSwitch, iter_definitions

async def async_setup_entry(hass,entry,async_add_entities):
    c=hass.data[DOMAIN][entry.entry_id]
    if entry.data.get("model") == "extra":
        async_add_entities([
            ExtraSwitch(c, entry, key, definition)
            for key, kind, definition in iter_definitions(entry.data)
            if kind == "switch"
        ])
        return
    async_add_entities([FanReset(c,entry,i) for i in range(1,len(c.fans)+1)]+([PressureReset(c,entry,'pressure_reset')] if c.legacy else []))

class FanReset(AriaboxEntity,SwitchEntity):
    def __init__(self,c,entry,i):
        super().__init__(c,entry,f"fan_{i}_reset")
        self.index=i
        self._attr_name=(
            legacy_display_name(entry.title, f"fan_{i}_reset")
            if c.legacy and entry.data.get("legacy_names", True)
            else f"Reset ventola {i}"
        )
    @property
    def available(self):return super().available and (self.index,0) in self.coordinator.data
    @property
    def is_on(self):
        v=self.coordinator.data.get((self.index,0))
        return None if v is None else v==1
    async def async_turn_on(self,**kwargs):await self.coordinator.reset_fan(self.index,1)
    async def async_turn_off(self,**kwargs):await self.coordinator.reset_fan(self.index,0)

class PressureReset(AriaboxEntity,SwitchEntity):
    _attr_name="Reset pressione"

    def __init__(self,c,entry,key):
        super().__init__(c,entry,key)
        if c.legacy and entry.data.get("legacy_names", True):
            self._attr_name=legacy_display_name(entry.title,key)

    @property
    def available(self):return super().available and "pressure_reset" in self.coordinator.data
    @property
    def is_on(self):return self.coordinator.data.get("pressure_reset")==1
    async def async_turn_on(self,**kwargs):await self.coordinator.reset_pressure(1)
    async def async_turn_off(self,**kwargs):await self.coordinator.reset_pressure(0)
