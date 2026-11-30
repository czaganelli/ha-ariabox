import voluptuous as vol
from homeassistant import config_entries
from pymodbus.client import AsyncModbusTcpClient
from .const import DOMAIN

def schema(data):
    return vol.Schema({
        vol.Required("name", default=data.get("name","Ariabox")): vol.All(str,vol.Length(min=1)),
        vol.Required("host", default=data.get("host","")): vol.All(str,vol.Length(min=1)),
        vol.Required("port", default=data.get("port",8899)): vol.All(vol.Coerce(int),vol.Range(min=1,max=65535)),
        vol.Required("slave", default=data.get("slave",1)): vol.All(vol.Coerce(int),vol.Range(min=1,max=247)),
        vol.Required("interval", default=data.get("interval",30)): vol.All(vol.Coerce(int),vol.Range(min=5,max=3600)),
        vol.Required("fan_count", default=data.get("fan_count",0)): vol.All(vol.Coerce(int),vol.Range(min=0,max=3)),
        vol.Required("fan_slave_1", default=data.get("fan_slave_1",11)): vol.All(vol.Coerce(int),vol.Range(min=1,max=247)),
        vol.Required("fan_slave_2", default=data.get("fan_slave_2",12)): vol.All(vol.Coerce(int),vol.Range(min=1,max=247)),
        vol.Required("fan_slave_3", default=data.get("fan_slave_3",13)): vol.All(vol.Coerce(int),vol.Range(min=1,max=247)),
        vol.Required("second_compressor", default=data.get("second_compressor",False)): bool,
    })

def identity(data):
    return f"{data['host'].lower()}:{data['port']}:{data['slave']}"

async def validate(data):
    ids=[data["slave"]]+[data[f"fan_slave_{i}"] for i in range(1,data["fan_count"]+1)]
    if len(set(ids))!=len(ids):return "duplicate_slave"
    client=AsyncModbusTcpClient(data["host"],port=data["port"],timeout=3,retries=0)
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

    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is not None:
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
