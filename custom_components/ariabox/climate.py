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
    _attr_temperature_unit=UnitOfTemperature.CELSIUS
    _attr_min_temp=10
    _attr_max_temp=30
    _attr_target_temperature_step=.5
    _attr_precision=.1
    _attr_hvac_modes=[HVACMode.OFF,*MODES]
    _attr_fan_modes=list(FANS)
    _attr_supported_features=(ClimateEntityFeature.TARGET_TEMPERATURE|ClimateEntityFeature.FAN_MODE|
                              ClimateEntityFeature.TURN_ON|ClimateEntityFeature.TURN_OFF)

    @property
    def available(self):
        return super().available and all(a in self.coordinator.data for a in (30006,40002,40003,40004,40005))

    @property
    def current_temperature(self):
        v=self.coordinator.data.get(30006)
        return None if v is None else round((v-65536 if v>=32768 else v)*.1,1)

    @property
    def target_temperature(self):
        v=self.coordinator.data.get(40005)
        return None if v is None else v*.5

    @property
    def hvac_mode(self):
        if self.coordinator.data.get(40002)==0:return HVACMode.OFF
        return next((k for k,v in MODES.items() if v==self.coordinator.data.get(40003)),None)

    @property
    def fan_mode(self):
        return next((k for k,v in FANS.items() if v==self.coordinator.data.get(40004)),None)

    async def async_set_temperature(self,**kwargs):
        if "temperature" in kwargs:
            t=float(kwargs["temperature"])
            if not 10<=t<=30:raise ValueError("Temperatura fuori intervallo")
            await self.coordinator.write(40005,round(t*2))
        if "hvac_mode" in kwargs:
            await self.async_set_hvac_mode(kwargs["hvac_mode"])

    async def async_set_hvac_mode(self,hvac_mode):
        if hvac_mode==HVACMode.OFF:
            await self.async_turn_off()
        else:
            await self.coordinator.write(40003,MODES[hvac_mode])
            await self.async_turn_on()

    async def async_set_fan_mode(self,fan_mode):
        await self.coordinator.write(40004,FANS[fan_mode])

    async def async_turn_on(self):
        await self.coordinator.write(40002,1)

    async def async_turn_off(self):
        await self.coordinator.write(40002,0)
