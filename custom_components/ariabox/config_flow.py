import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import DOMAIN
from modbus_connection import ModbusTcpParams
from homeassistant.components.modbus import async_get_temporary_unit

def number_box(minimum, maximum):
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=1,
        mode=selector.NumberSelectorMode.BOX,
    ))


def normalize(data):
    data = dict(data)
    for key in ("port", "slave", "interval", "timeout", "retries", "fan_count", "fan_slave_1", "fan_slave_2", "fan_slave_3", "pressure_slave", "meter_slave", "rs485_gap_ms"):
        if key in data:
            data[key] = int(data[key])
    return data


def schema(data):
    legacy=data.get("model")=="legacy"
    fields = {
        vol.Required("model",default=data.get("model","current")): selector.SelectSelector(selector.SelectSelectorConfig(options=["current","legacy"],mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Required("name", default=data.get("name","Ariabox")): vol.All(str,vol.Length(min=1)),
        vol.Required("host", default=data.get("host","")): vol.All(str,vol.Length(min=1)),
        vol.Required("port", default=data.get("port",8899)): number_box(1, 65535),
        vol.Required("slave", default=data.get("slave",6 if legacy else 1)): number_box(1, 247),
        vol.Required("interval", default=data.get("interval",30)): number_box(5, 3600),
        vol.Required("timeout", default=data.get("timeout",3)): number_box(1, 30),
        vol.Required("retries", default=data.get("retries",0)): number_box(0, 3),
        vol.Required("fan_count", default=str(data.get("fan_count",3 if legacy else 0))): selector.SelectSelector(selector.SelectSelectorConfig(
            options=["2","3"] if legacy else ["0", "1", "2", "3"], mode=selector.SelectSelectorMode.DROPDOWN,
        )),
        vol.Required("fan_slave_1", default=data.get("fan_slave_1",1 if legacy else 11)): number_box(1, 247),
        vol.Required("fan_slave_2", default=data.get("fan_slave_2",2 if legacy else 12)): number_box(1, 247),
        vol.Required("fan_slave_3", default=data.get("fan_slave_3",3 if legacy else 13)): number_box(1, 247),
        vol.Required("second_compressor_mode", default=data.get("second_compressor_mode", ("yes" if data["second_compressor"] else "no") if "second_compressor" in data else "auto")): selector.SelectSelector(selector.SelectSelectorConfig(options=["auto","yes","no"],mode=selector.SelectSelectorMode.DROPDOWN)),
    }
    if legacy:
        fields.pop(next(k for k in fields if k.schema=="second_compressor_mode"))
        fields[vol.Required("legacy_names",default=data.get("legacy_names",True))]=bool
        fields[vol.Required("rs485_gap_ms",default=data.get("rs485_gap_ms",150))]=number_box(0,1000)
        fields[vol.Required("pressure_slave",default=data.get("pressure_slave",4))]=number_box(1,247)
        fields[vol.Required("meter_slave",default=data.get("meter_slave",5))]=number_box(1,247)
    for key in list(fields):
        if key.schema.startswith("fan_slave_") and int(key.schema[-1]) > int(data.get("fan_count", 0)):
            del fields[key]
    return vol.Schema(fields)

def identity(data):
    return f"{data['host'].lower()}:{data['port']}:{data['slave']}"

def slave_ids(data):
    ids=[data["slave"]]+[data[f"fan_slave_{i}"] for i in range(1,data.get("fan_count",0)+1)]
    if data.get("model")=="legacy":ids.extend([data["pressure_slave"],data["meter_slave"]])
    return ids

async def validate(data,hass,exclude=None):
    ids=slave_ids(data)
    if len(set(ids))!=len(ids):return "duplicate_slave"
    key=(data["host"].lower(),data["port"])
    for e in hass.config_entries.async_entries(DOMAIN):
        if e.data.get("model") == "extra":
            # Retired extra_modbus entries must not block native Ariabox units.
            continue
        if e.entry_id!=exclude and (e.data["host"].lower(),e.data["port"])==key and set(ids)&set(slave_ids(e.data)):return "duplicate_slave"
    return await probe_shared(data,hass)

async def probe_shared(data,hass):
    """Validate using a temporary unit on HA's managed Modbus connection."""
    params=ModbusTcpParams(host=data["host"],port=int(data["port"]))
    try:
        async with async_get_temporary_unit(
            hass,params,int(data["slave"])
        ) as unit:
            if data.get("model")=="legacy":
                values=await unit.read_holding_registers(5,1)
            else:
                values=await unit.read_input_registers(30006,1)
            if not values:
                return "cannot_read"
            if data.get("model")!="legacy":
                mode=data.get("second_compressor_mode","auto")
                if mode=="auto":
                    try:
                        capacity=await unit.read_input_registers(30004,1)
                        if not capacity or not 0<capacity[0]<65535:
                            raise ValueError("Invalid capacity")
                        data["second_compressor"]=capacity[0]>=200
                    except Exception:
                        if "second_compressor" not in data:
                            return "cannot_read"
                else:
                    data["second_compressor"]=mode=="yes"
    except Exception:
        return "cannot_connect"
    return None


class AriaboxConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION=1

    def _prepare_input(self, user_input, defaults):
        data = normalize({**defaults, **user_input})
        if data.get("model")=="legacy":
            data["second_compressor"]=False
            if "pressure_slave" not in user_input and defaults.get("model") != "legacy":
                data.update(slave=6,fan_count=3,fan_slave_1=1,fan_slave_2=2,fan_slave_3=3)
        if data.get("model")=="legacy" and data["fan_count"] not in (2,3):
            data["fan_count"]=3
        count = data["fan_count"]
        missing = any(f"fan_slave_{i}" not in user_input for i in range(1, count + 1))
        missing=missing or (data.get("model")=="legacy" and any(k not in user_input for k in ("pressure_slave","meter_slave")))
        return data, missing


    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is None:
            # Choose the model before showing model-specific options. When a
            # Legacy unit is selected the second-compressor field must never
            # appear, including in the first step of configuration.
            return self.async_show_form(
                step_id="user",
                data_schema=vol.Schema({
                    vol.Required("model",default="current"):
                        selector.SelectSelector(selector.SelectSelectorConfig(
                            options=["current","legacy"],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        ))
                }),
            )
        if user_input is not None:
            if set(user_input)=={"model"}:
                return self.async_show_form(
                    step_id="user",data_schema=schema(user_input)
                )
            user_input, missing = self._prepare_input(user_input, {})
            if missing:
                return self.async_show_form(step_id="user", data_schema=schema(user_input))
            await self.async_set_unique_id(identity(user_input))
            self._abort_if_unique_id_configured()
            error=await validate(user_input,self.hass)
            if not error:
                return self.async_create_entry(title=user_input["name"],data=user_input)
            errors["base"]=error
        return self.async_show_form(step_id="user",data_schema=schema(user_input or {}),errors=errors)

    async def async_step_reconfigure(self,user_input=None):
        entry=self._get_reconfigure_entry()
        errors={}
        if user_input is not None:
            user_input, missing = self._prepare_input(user_input, getattr(self, "_reconfigure_draft", entry.data))
            self._reconfigure_draft = user_input
            if missing:
                return self.async_show_form(step_id="reconfigure", data_schema=schema(user_input))
            uid=identity(user_input)
            if any(e.entry_id!=entry.entry_id and identity(e.data)==uid
                   for e in self.hass.config_entries.async_entries(DOMAIN)):
                errors["base"]="duplicate"
            else:
                error=await validate(user_input,self.hass,entry.entry_id)
                if not error:
                    return self.async_update_reload_and_abort(entry,title=user_input["name"],
                        unique_id=uid,data_updates=user_input)
                errors["base"]=error
        return self.async_show_form(step_id="reconfigure",
            data_schema=schema(user_input or entry.data),errors=errors)
