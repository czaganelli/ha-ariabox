import asyncio
import time
import logging
from datetime import timedelta
from pymodbus.client import AsyncModbusTcpClient
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import SENSORS
from .write_confirmation import ConfirmationFailed, confirm_register
from .fan_read_retry import read_fan_speed_once_more
from .rs485_pacing import LegacyRequestPacer
from .shared_modbus import make_shared_client

class Gateway:
    def __init__(self,data):
        self.client=AsyncModbusTcpClient(data["host"],port=data["port"],timeout=data.get("timeout",3),retries=data.get("retries",0))
        self.lock=asyncio.Lock()
        self.users=0
        # Shared between integrations using this exact TCP endpoint.
        self.legacy_pacer=LegacyRequestPacer()

class AriaboxCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name=entry.title,
                         update_interval=timedelta(seconds=entry.data["interval"]))
        self.shared_connection=bool(entry.data.get("shared_connection",False))
        self.gateway_key=(entry.data["host"].lower(),entry.data["port"])
        if self.shared_connection:
            # HA's Modbus manager owns this endpoint and its serialization.
            self.gateway=None
            self.pool=None
            self.client=make_shared_client(hass,entry)
        else:
            self.pool=hass.data.setdefault("ariabox_gateways",{})
            if self.gateway_key not in self.pool:self.pool[self.gateway_key]=Gateway(entry.data)
            self.gateway=self.pool[self.gateway_key]
            self.gateway.users+=1
            self.client=self.gateway.client
        self.legacy=entry.data.get("model","current")=="legacy"
        self.rs485_gap_ms=int(entry.data.get("rs485_gap_ms",150)) if self.legacy else 0
        self.read_failures={}
        self.pressure=entry.data.get("pressure_slave",4)
        self.meter=entry.data.get("meter_slave",5)
        self.energy_cache={}
        self.energy_time=0
        self.slave=entry.data["slave"]
        self.second=not self.legacy and entry.data.get("second_compressor",False)
        self.lock=asyncio.Lock() if self.shared_connection else self.gateway.lock
        self.fans=[entry.data.get(f"fan_slave_{i}",10+i) for i in range(1,entry.data.get("fan_count",0)+1)]
        self.alarm_cache={}
        self.alarm_time=0

    def close(self):
        if self.shared_connection:
            # HA's manager releases units with the owning config entry.
            return
        self.gateway.users-=1
        if not self.gateway.users:
            self.client.close()
            self.pool.pop(self.gateway_key,None)

    async def connect(self):
        if not self.client.connected and not await self.client.connect():
            raise UpdateFailed("Connessione Modbus non disponibile")

    async def _request(self, method, *args, **kwargs):
        """Apply inter-request pacing only to Legacy operations.

        Call under the gateway's shared lock. Requests complete (or time out)
        before the cooldown starts; do not pipeline RS485 TCP transactions.
        """
        if self.legacy and not self.shared_connection:
            return await self.gateway.legacy_pacer.run(
                lambda: method(*args, **kwargs), self.rs485_gap_ms
            )
        return await method(*args, **kwargs)

    def _record_read_failure(self, slave, address, operation, exc):
        """Log failure diagnostics per RTU slave without flooding HA logs."""
        number=self.read_failures.get(slave,0)+1
        self.read_failures[slave]=number
        message=(
            "Ariabox %s RS485 slave=%s op=%s addr=%s failures=%s: %s"
        )
        args=(self.name,slave,operation,address,number,exc)
        if number in (1,5,10,25,50) or number % 100 == 0:
            self.logger.warning(message,*args)
        else:
            self.logger.debug(message,*args)

    async def read(self,address,count,is_input,slave=None):
        target=self.slave if slave is None else slave
        operation="input" if is_input else "holding"
        fn=self.client.read_input_registers if is_input else self.client.read_holding_registers
        try:
            response=await self._request(fn,address,count=count,device_id=target)
            if response.isError():
                raise UpdateFailed(f"Errore registro {address}: {response}")
            return response.registers
        except Exception as exc:
            if self.legacy:
                self._record_read_failure(target,address,operation,exc)
            raise

    async def _async_update_data(self):
        async with self.lock:
            await self.connect()
            result={}
            # Read only contiguous documented registers of the same type.
            blocks = [(30004,7,True),(30014,1,False),(32005,3,True),
                    (32009,1,True),(32002,1,False),(32012,2,False),(32016,3,False),(40002,4,False)]
            if self.legacy:blocks=[(0,3,False),(4,2,False)]
            if self.second and not self.legacy:
                blocks.extend([(32008,1,True),(32003,1,False)])
            for start,count,kind in blocks:
                try:
                    values=await self.read(start,count,kind)
                    result.update({start+i:v for i,v in enumerate(values)})
                except Exception as exc:
                    self.logger.debug("Lettura %s fallita: %s",start,exc)
            if self.legacy:
                try:
                    result["pressure"]=(await self.read(1,1,True,self.pressure))[0]
                    r=await self._request(self.client.read_coils,0,count=1,device_id=self.pressure)
                    if not r.isError():result["pressure_reset"]=int(r.bits[0])
                except Exception as exc:self.logger.debug("Pressione: %s",exc)
                for key,address in [("power",50536),("energy",50780)]:
                    if key=="energy" and time.monotonic()-self.energy_time<60 and key in self.energy_cache:
                        result[key]=self.energy_cache[key]
                        continue
                    try:
                        a,b=await self.read(address,2,False,self.meter)
                        v=(a<<16)|b
                        if v>=2**31:v-=2**32
                        result[key]=v
                        if key=="energy":
                            self.energy_cache[key]=v
                            self.energy_time=time.monotonic()
                    except Exception as exc:self.logger.debug("Contatore: %s",exc)
            due=time.monotonic()-self.alarm_time>=60 or not self.alarm_time
            for i,slave in enumerate(self.fans,1):
                for address,kind in [(3,True),(31,True),(0,False),(10,True),(17,True)]:
                    key=(i,address)
                    if address in (10,17) and not due:
                        if key in self.alarm_cache:result[key]=self.alarm_cache[key]
                        continue
                    try:
                        if self.legacy and address == 3:
                            # A single transient input-register failure used
                            # to remove only this fan-speed entity from the
                            # update, making it temporarily unavailable while
                            # the fan-power register remained readable.
                            # Retry once, still under the shared gateway lock.
                            async def read_speed():
                                return (await self.read(address, 1, kind, slave))[0]

                            result[key] = await read_fan_speed_once_more(
                                read_speed
                            )
                        else:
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
        """Write once. Allow Legacy holding registers time to settle on readback.

        The shared gateway lock includes the confirmation reads so polling from
        another Ariabox using the same TCP gateway cannot interleave.
        """
        desired = int(value)
        async with self.lock:
            await self.connect()
            # Preserve the existing Modbus function code (FC16) used by
            # installed Ariabox systems; do not silently change the protocol.
            response = await self._request(
                self.client.write_registers, address, [desired], device_id=self.slave
            )
            if response.isError():
                raise RuntimeError(f"Scrittura fallita: {response}")

            if self.legacy:
                async def readback():
                    return (await self.read(address, 1, False))[0]

                try:
                    confirmed = await confirm_register(readback, desired)
                except ConfirmationFailed as exc:
                    # Expose an actual read value if available. A write ACK
                    # alone does not prove that the controller applied it.
                    if exc.last_value is not None:
                        updated = dict(self.data or {})
                        updated[address] = exc.last_value
                        self.async_set_updated_data(updated)
                        raise RuntimeError(
                            f"Registro {address}: comando {desired} inviato ma "
                            f"non confermato dopo {exc.elapsed:.2f} s; "
                            f"ultimo valore letto {exc.last_value}"
                        ) from exc
                    raise RuntimeError(
                        f"Registro {address}: comando {desired} inviato ma "
                        f"nessuna lettura di conferma riuscita dopo "
                        f"{exc.elapsed:.2f} s; "
                        f"ultimo errore: {exc.last_error}"
                    ) from exc
            else:
                confirmed = (await self.read(address, 1, False))[0]

            updated = dict(self.data or {})
            updated[address] = confirmed
            self.async_set_updated_data(updated)
            if confirmed != desired:
                raise RuntimeError(
                    f"Registro {address}: valore richiesto {desired}, letto {confirmed}"
                )

    async def reset_pressure(self,value):
        async with self.lock:
            await self.connect()
            response=await self._request(self.client.write_coil,0,bool(value),device_id=self.pressure)
            if response.isError():raise RuntimeError("Reset pressione fallito")
        await self.async_request_refresh()

    async def reset_fan(self,index,value):
        async with self.lock:
            await self.connect()
            response=await self._request(self.client.write_register,0,int(value),device_id=self.fans[index-1])
            if response.isError():raise RuntimeError(f"Reset ventola fallito: {response}")
        await self.async_request_refresh()
