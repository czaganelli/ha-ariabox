import asyncio
import logging
from datetime import timedelta
from pymodbus.client import AsyncModbusTcpClient
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import SENSORS

class AriaboxCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name=entry.title,
                         update_interval=timedelta(seconds=entry.data["interval"]))
        self.client=AsyncModbusTcpClient(entry.data["host"],port=entry.data["port"],timeout=3,retries=0)
        self.slave=entry.data["slave"]
        self.second=entry.data.get("second_compressor",False)
        self.lock=asyncio.Lock()

    async def connect(self):
        if not self.client.connected and not await self.client.connect():
            raise UpdateFailed("Connessione Modbus non disponibile")

    async def read(self,address,count,is_input):
        fn=self.client.read_input_registers if is_input else self.client.read_holding_registers
        response=await fn(address,count=count,device_id=self.slave)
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
            if not result:
                raise UpdateFailed("Nessun registro leggibile")
            return result

    async def write(self,address,value):
        async with self.lock:
            await self.connect()
            response=await self.client.write_registers(address,[int(value)],device_id=self.slave)
            if response.isError():
                raise RuntimeError(f"Scrittura fallita: {response}")
        await self.async_request_refresh()
