import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from pymodbus.client import AsyncModbusTcpClient
from .const import DOMAIN

def number_box(minimum, maximum):
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=1,
        mode=selector.NumberSelectorMode.BOX,
    ))


def normalize(data):
    data = dict(data)
    for key in ("port", "slave", "interval", "timeout", "retries", "fan_count", "fan_slave_1", "fan_slave_2", "fan_slave_3"):
        if key in data:
            data[key] = int(data[key])
    return data


def schema(data):
    fields = {
        vol.Required("name", default=data.get("name","Ariabox")): vol.All(str,vol.Length(min=1)),
        vol.Required("host", default=data.get("host","")): vol.All(str,vol.Length(min=1)),
        vol.Required("port", default=data.get("port",8899)): number_box(1, 65535),
        vol.Required("slave", default=data.get("slave",1)): number_box(1, 247),
        vol.Required("interval", default=data.get("interval",30)): number_box(5, 3600),
        vol.Required("timeout", default=data.get("timeout",3)): number_box(1, 30),
        vol.Required("retries", default=data.get("retries",0)): number_box(0, 3),
        vol.Required("fan_count", default=str(data.get("fan_count",0))): selector.SelectSelector(selector.SelectSelectorConfig(
            options=["0", "1", "2", "3"], mode=selector.SelectSelectorMode.DROPDOWN,
        )),
        vol.Required("fan_slave_1", default=data.get("fan_slave_1",11)): number_box(1, 247),
        vol.Required("fan_slave_2", default=data.get("fan_slave_2",12)): number_box(1, 247),
        vol.Required("fan_slave_3", default=data.get("fan_slave_3",13)): number_box(1, 247),
        vol.Required("second_compressor", default=data.get("second_compressor",False)): bool,
    }
    for key in list(fields):
        if key.schema.startswith("fan_slave_") and int(key.schema[-1]) > int(data.get("fan_count", 0)):
            del fields[key]
    return vol.Schema(fields)

def identity(data):
    return f"{data['host'].lower()}:{data['port']}:{data['slave']}"

async def validate(data):
    ids=[data["slave"]]+[data[f"fan_slave_{i}"] for i in range(1,data["fan_count"]+1)]
    if len(set(ids))!=len(ids):return "duplicate_slave"
    client=AsyncModbusTcpClient(data["host"],port=data["port"],timeout=data.get('timeout',3),retries=data.get('retries',0))
    try:
        if not await client.connect():
            return "cannot_connect"
        response=await client.read_input_registers(30006,count=1,device_id=data["slave"])
        if response.isError() or not response.registers:
            return "cannot_read"
    except Exception:
        return "cannot_connect"
    finally:
        client.close()
    return None

class AriaboxConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION=1

    def _prepare_input(self, user_input, defaults):
        data = normalize({**defaults, **user_input})
        count = data["fan_count"]
        missing = any(f"fan_slave_{i}" not in user_input for i in range(1, count + 1))
        return data, missing


    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is not None:
            user_input, missing = self._prepare_input(user_input, {})
            if missing:
                return self.async_show_form(step_id="user", data_schema=schema(user_input))
            await self.async_set_unique_id(identity(user_input))
            self._abort_if_unique_id_configured()
            error=await validate(user_input)
            if not error:
                return self.async_create_entry(title=user_input["name"],data=user_input)
            errors["base"]=error
        return self.async_show_form(step_id="user",data_schema=schema(user_input or {}),errors=errors)

    async def async_step_reconfigure(self,user_input=None):
        entry=self._get_reconfigure_entry()
        errors={}
        if user_input is not None:
            user_input, missing = self._prepare_input(user_input, entry.data)
            if missing:
                return self.async_show_form(step_id="reconfigure", data_schema=schema(user_input))
            uid=identity(user_input)
            if any(e.entry_id!=entry.entry_id and identity(e.data)==uid
                   for e in self.hass.config_entries.async_entries(DOMAIN)):
                errors["base"]="duplicate"
            else:
                # Avoid simultaneous polling of the same gateway during the test.
                coordinator=self.hass.data.get(DOMAIN,{}).get(entry.entry_id)
                if coordinator:
                    async with coordinator.lock:
                        coordinator.client.close()
                        error=await validate(user_input)
                else:
                    error=await validate(user_input)
                if not error:
                    self.hass.config_entries.async_update_entry(entry,unique_id=uid)
                    return self.async_update_reload_and_abort(entry,title=user_input["name"],
                        data_updates=user_input)
                errors["base"]=error
        return self.async_show_form(step_id="reconfigure",
            data_schema=schema(user_input or entry.data),errors=errors)
