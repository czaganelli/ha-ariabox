import asyncio
import time
import logging
from datetime import timedelta
from pymodbus.client import AsyncModbusTcpClient
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import SENSORS

class AriaboxCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name=entry.title,
                         update_interval=timedelta(seconds=entry.data["interval"]))
        self.client=AsyncModbusTcpClient(entry.data["host"],port=entry.data["port"],timeout=entry.data.get('timeout',3),retries=entry.data.get('retries',0))
        self.slave=entry.data["slave"]
        self.second=entry.data.get("second_compressor",False)
        self.lock=asyncio.Lock()
        self.fans=[entry.data.get(f"fan_slave_{i}",10+i) for i in range(1,entry.data.get("fan_count",0)+1)]
        self.alarm_cache={}
        self.alarm_time=0

    async def connect(self):
        if not self.client.connected and not await self.client.connect():
            raise UpdateFailed("Connessione Modbus non disponibile")

    async def read(self,address,count,is_input,slave=None):
        fn=self.client.read_input_registers if is_input else self.client.read_holding_registers
        response=await fn(address,count=count,device_id=self.slave if slave is None else slave)
        if response.isError():
            raise UpdateFailed(f"Errore registro {address}: {response}")
        return response.registers

    async def _async_update_data(self):
        async with self.lock:
            await self.connect()
            result={}
            # Read only contiguous documented registers of the same type.
            blocks = [(30004,7,True),(30014,1,False),(32005,3,True),
                    (32009,1,True),(32002,1,False),(32012,2,False),(32016,3,False),(40002,4,False)]
            if self.second:
                blocks.extend([(32008,1,True),(32003,1,False)])
            for start,count,kind in blocks:
                try:
                    values=await self.read(start,count,kind)
                    result.update({start+i:v for i,v in enumerate(values)})
                except Exception as exc:
                    self.logger.debug("Lettura %s fallita: %s",start,exc)
            due=time.monotonic()-self.alarm_time>=60 or not self.alarm_time
            for i,slave in enumerate(self.fans,1):
                for address,kind in [(3,True),(31,True),(0,False),(10,True),(17,True)]:
                    key=(i,address)
                    if address in (10,17) and not due:
                        if key in self.alarm_cache:result[key]=self.alarm_cache[key]
                        continue
                    try:
                        result[key]=(await self.read(address,1,kind,slave))[0]
                        if address in (10,17):self.alarm_cache[key]=result[key]
                    except Exception as exc:
                        self.alarm_cache.pop(key,None)
                        self.logger.debug("Ventola %s registro %s: %s",i,address,exc)
            if due:self.alarm_time=time.monotonic()
            if not result:
                raise UpdateFailed("Nessun registro leggibile")
            return result

    async def write(self,address,value):
        async with self.lock:
            await self.connect()
            response=await self.client.write_registers(address,[int(value)],device_id=self.slave)
            if response.isError():
                raise RuntimeError(f"Scrittura fallita: {response}")
            confirmed=(await self.read(address,1,False))[0]
            updated=dict(self.data or {})
            updated[address]=confirmed
            self.async_set_updated_data(updated)
            if confirmed != int(value):
                raise RuntimeError(f"Registro {address}: valore richiesto {value}, letto {confirmed}")

    async def reset_fan(self,index,value):
        async with self.lock:
            await self.connect()
            response=await self.client.write_register(0,int(value),device_id=self.fans[index-1])
            if response.isError():raise RuntimeError(f"Reset ventola fallito: {response}")
        await self.async_request_refresh()
