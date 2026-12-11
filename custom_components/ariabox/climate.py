from homeassistant.components.climate import ClimateEntity,ClimateEntityFeature,HVACMode
from homeassistant.const import UnitOfTemperature
from .entity import AriaboxEntity
from .const import DOMAIN

MODES={HVACMode.HEAT:3,HVACMode.DRY:4,HVACMode.FAN_ONLY:1,HVACMode.COOL:2,HVACMode.AUTO:5}
FANS={"auto":8,"low":2,"medium":4,"high":7}

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([AriaboxClimate(hass.data[DOMAIN][entry.entry_id],entry,"climate")])

class AriaboxClimate(AriaboxEntity,ClimateEntity):
    _attr_name=None
    _attr_native_temperature_unit=UnitOfTemperature.CELSIUS
    _attr_min_temp=10
    _attr_max_temp=30
    _attr_target_temperature_step=.5
    _attr_precision=.1
    _attr_hvac_modes=[HVACMode.OFF,*MODES]
    _attr_fan_modes=list(FANS)
    _attr_supported_features=(ClimateEntityFeature.TARGET_TEMPERATURE|ClimateEntityFeature.FAN_MODE|
                              ClimateEntityFeature.TURN_ON|ClimateEntityFeature.TURN_OFF)

    def __init__(self,c,entry,key):
        super().__init__(c,entry,key)
        self.regs=(5,0,1,2,4) if c.legacy else (30006,40002,40003,40004,40005)
        self.modes={HVACMode.HEAT:1,HVACMode.DRY:2,HVACMode.FAN_ONLY:3,HVACMode.COOL:4} if c.legacy else MODES
        self.fans={"auto":0,"low":1,"medium":2,"high":3} if c.legacy else FANS
        self._attr_hvac_modes=[HVACMode.OFF,*self.modes]
        if c.legacy:
            self._attr_min_temp=17
            self._attr_target_temperature_step=1
        self.factor=10 if c.legacy else 2

    @property
    def available(self):
        return super().available and all(a in self.coordinator.data for a in self.regs)

    @property
    def native_current_temperature(self):
        v=self.coordinator.data.get(self.regs[0])
        return None if v is None else round((v-65536 if v>=32768 else v)*.1,1)

    @property
    def native_target_temperature(self):
        v=self.coordinator.data.get(self.regs[4])
        return None if v is None else v/self.factor

    @property
    def hvac_mode(self):
        if self.coordinator.data.get(self.regs[1])==0:return HVACMode.OFF
        return next((k for k,v in self.modes.items() if v==self.coordinator.data.get(self.regs[2])),None)

    @property
    def fan_mode(self):
        return next((k for k,v in self.fans.items() if v==self.coordinator.data.get(self.regs[3])),None)

    async def async_set_temperature(self,**kwargs):
        if "temperature" in kwargs:
            t=float(kwargs["temperature"])
            if not self._attr_min_temp<=t<=30:raise ValueError("Temperatura fuori intervallo")
            await self.coordinator.write(self.regs[4],round(t*self.factor))
        if "hvac_mode" in kwargs:
            await self.async_set_hvac_mode(kwargs["hvac_mode"])

    async def async_set_hvac_mode(self,hvac_mode):
        if hvac_mode==HVACMode.OFF:
            await self.async_turn_off()
        else:
            await self.coordinator.write(self.regs[2],self.modes[hvac_mode])
            await self.async_turn_on()

    async def async_set_fan_mode(self,fan_mode):
        await self.coordinator.write(self.regs[3],self.fans[fan_mode])

    async def async_turn_on(self):
        await self.coordinator.write(self.regs[1],1)

    async def async_turn_off(self):
        await self.coordinator.write(self.regs[1],0)
