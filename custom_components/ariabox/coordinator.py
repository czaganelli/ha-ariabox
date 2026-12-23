import asyncio
import time
import logging
from datetime import timedelta
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from .defrost_tracking import observe_defrost
from .fan_alarms import FanJournal, utc_now
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .write_confirmation import ConfirmationFailed, confirm_register
from .fan_read_retry import read_fan_speed_once_more
from .shared_modbus import make_shared_client

class AriaboxCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name=entry.title,
                         update_interval=timedelta(seconds=entry.data["interval"]))
        # Always use the Home Assistant shared Modbus manager.
        # Old configurations are migrated implicitly to this manager.
        self.client=make_shared_client(hass,entry)
        self.legacy=entry.data.get("model","current")=="legacy"
        self.read_failures={}
        self.fan_failed_cycles={}
        self.fan_recoveries={}
        self.pressure=entry.data.get("pressure_slave",4)
        self.meter=entry.data.get("meter_slave",5)
        self.slow_cache={}
        self.next_reset=None
        self.poll_updates=None
        self.combine_second=True
        self.slave=entry.data["slave"]
        self.second=not self.legacy and entry.data.get("second_compressor",False)
        self.lock=asyncio.Lock()
        self.fans=[entry.data.get(f"fan_slave_{i}",i if self.legacy else 10+i) for i in range(1,entry.data.get("fan_count",0)+1)]
        self.next_alarm=0
        self.fan_journal=FanJournal()
        self.alarm_store=Store(hass,1,f'ariabox.{entry.entry_id}.fan_alarms') if self.fans else None
        self.alarm_prefix=f"ariabox_{entry.entry_id}_fan_"
        self.alarm_lock=asyncio.Lock()
        self.alarm_hass=hass
        self.alarm_entry_id=entry.entry_id
        self.defrost_store=None if self.legacy else Store(hass,1,f'ariabox.{entry.entry_id}.defrost')
        self.last_defrost=None
        self.defrost_active=None

    async def async_load_alarms(self):
        if self.alarm_store is not None:
            self.fan_journal.load(await self.alarm_store.async_load())

    async def _save_alarms(self):
        journal=self.fan_journal
        if not journal.dirty:
            return True
        try:
            await self.alarm_store.async_save([dict(r) for r in journal.events])
        except Exception:
            self.logger.exception("%s storico allarmi ventole non salvato",self.name)
            return False
        journal.dirty=False
        return True

    def _notify_fan(self,index,slave,status):
        from homeassistant.components import persistent_notification
        notification_id=self.alarm_prefix+str(slave)
        if status in ('chiuso','cambiato'):
            persistent_notification.async_dismiss(self.alarm_hass,notification_id)
            return
        event=self.fan_journal.active(slave)
        self.fan_journal.update(event,notifica=status)
        message={
            'incerto':'Lettura incompleta. Impossibile verificare il rientro',
            'blocco':'Blocco DDMP. Verificare la causa prima del riarmo',
            'sconosciuto':'Codice sconosciuto. Verificare il manuale della ventola',
            'cambio_reset':'Codice cambiato dopo il reset',
        }.get(status,'Allarme ancora presente dopo il reset' if event.get('reset')
              else 'Allarme confermato alla lettura successiva')
        code='/'.join(str(event[k]) if event[k] is not None else '—' for k in ('reg10','reg17'))
        started=dt_util.as_local(dt_util.parse_datetime(event['inizio'])).strftime('%d/%m/%Y %H:%M:%S')
        title=f"{self.name} · Ventola {index}"
        body=(f"{event['descrizione']} ({code}). {message}. Slave {slave}. "
              f"Prima rilevazione {started}. Controllare la ventola.")
        persistent_notification.async_create(
            self.alarm_hass,body,title=title,notification_id=notification_id)
        # Forward to a user-selected notification service via an optional automation.
        self.alarm_hass.bus.async_fire("ariabox_event", {
            "type":"fan_alert", "config_entry_id":self.alarm_entry_id,
            "ariabox":self.name, "ventola":index, "slave":slave, "stato":status,
            "codice":code, "descrizione":event["descrizione"], "inizio":event["inizio"],
            "title":title, "message":body,
        })

    async def _observe_alarms(self):
        async with self.alarm_lock:
            for index,slave in enumerate(self.fans,1):
                pair=tuple(self.slow_cache.get((index,address)) for address in (10,17))
                status=self.fan_journal.observe(index,slave,pair,utc_now())
                if status:
                    self._notify_fan(index,slave,status)
            await self._save_alarms()

    async def async_load_defrost(self):
        """Restore the last observed defrost start after Home Assistant restarts."""
        if self.defrost_store is None:return
        saved=await self.defrost_store.async_load() or {}
        timestamp=saved.get('last') if isinstance(saved,dict) else None
        if isinstance(timestamp,str):
            self.last_defrost=dt_util.parse_datetime(timestamp)

    def close(self):
        # The shared Modbus unit is held by Home Assistant's config entry.
        # Home Assistant releases it when the entry unloads.
        pass

    async def connect(self):
        if not self.client.connected and not await self.client.connect():
            raise UpdateFailed("Connessione Modbus non disponibile")

    async def _request(self, method, *args, **kwargs):
        """Delegate Modbus traffic to the Home Assistant shared connection."""
        return await method(*args, **kwargs)

    def _report_speed_retry(self, slave, error, *, power_ok):
        """Report the outcome of both Legacy RPM reads as one polling cycle."""
        power_status="risposta ricevuta" if power_ok else "lettura fallita"
        if error is not None:
            cycles=self.fan_failed_cycles.get(slave,0)+1
            self.fan_failed_cycles[slave]=cycles
            if cycles in (1,5,10,25,50) or cycles%100==0:
                self.logger.warning(
                    "%s RS485 slave=%s op=input addr=3 giri ventola non disponibili "
                    "dopo 2 tentativi, cicli consecutivi falliti=%s. "
                    "Potenza (addr=31) nello stesso ciclo, %s. Ultimo errore %s",
                    self.name,slave,cycles,power_status,error)
            return
        now=time.monotonic()
        first,count=self.fan_recoveries.get(slave,(now,0))
        if now-first>=600:
            first,count=now,0
        count+=1
        self.fan_recoveries[slave]=(first,count)
        # One warning per fan per window, even if every retry succeeds.
        log=self.logger.warning if count==3 else self.logger.debug
        log("%s RS485 slave=%s op=input addr=3 giri ventola recuperati al secondo "
            "tentativo, recuperi in 10 minuti=%s. Potenza (addr=31) nello stesso ciclo, %s",
            self.name,slave,count,power_status)

    def _record_read_failure(self, slave, address, operation, exc, *, defer=False):
        """Log failure diagnostics per RTU slave and register without flooding HA logs."""
        key=(slave,operation,address)
        number=self.read_failures.get(key,0)+1
        self.read_failures[key]=number
        message=(
            "%s RS485 slave=%s op=%s addr=%s failures=%s: %s"
        )
        args=(self.name,slave,operation,address,number,exc)
        if not defer and (number in (1,5,10,25,50) or number % 100 == 0):
            self.logger.warning(message,*args)
        else:
            self.logger.debug(message,*args)

    async def read(self,address,count,is_input,slave=None,*,fan_speed=False):
        target=self.slave if slave is None else slave
        operation="input" if is_input else "holding"
        fn=self.client.read_input_registers if is_input else self.client.read_holding_registers
        try:
            response=await self._request(fn,address,count=count,device_id=target)
            if response.isError():
                raise UpdateFailed(f"Errore registro {address}: {response}")
            if len(response.registers)!=count:
                raise UpdateFailed(f"Risposta incompleta al registro {address}")
            if self.legacy:
                failures=self.read_failures.pop((target,operation,address),0)
                if fan_speed:
                    lost=self.fan_failed_cycles.pop(target,0)
                    if lost:
                        self.logger.info(
                            "%s RS485 slave=%s op=input addr=3 giri ventola nuovamente "
                            "disponibili dopo %s cicli falliti",self.name,target,lost)
                elif failures:
                    self.logger.info(
                        "%s RS485 slave=%s op=%s addr=%s recuperato dopo %s errori di lettura",
                        self.name,target,operation,address,failures
                    )
            return response.registers
        except Exception as exc:
            if self.legacy:
                self._record_read_failure(target,address,operation,exc,defer=fan_speed)
            raise

    async def _poll_read(self,*args,fan_speed=False):
        # A waiting command takes its turn before the next polling request.
        async with self.lock:
            return await self.read(*args,fan_speed=fan_speed)

    async def _read_block(self,result,start,count,kind):
        try:
            values=await self._poll_read(start,count,kind)
        except Exception as exc:
            self.logger.debug("Lettura %s fallita: %s",start,exc)
            return False
        result.update({start+i:v for i,v in enumerate(values)})
        return True

    async def _async_update_data(self):
        await self.connect()
        self.poll_updates={}
        try:
            result=await self._poll()
            # A confirmed write can land between two reads of this same cycle.
            result.update(self.poll_updates)
            if not result:
                raise UpdateFailed("Nessun registro leggibile")
            return result
        finally:
            self.poll_updates=None

    async def _poll(self):
        result={}
        if self.legacy:
            blocks=[(0,3,False),(4,2,False)]
        else:
            blocks=[(30004,7,True),(40002,4,False),(30014,1,False),
                    (32012,2,False),(32016,3,False)]
        for block in blocks:
            await self._read_block(result,*block)
        if not self.legacy:
            # Combine only documented adjacent registers with the same function code.
            for combined,single,extra in (
                ((32005,5,True),[(32005,3,True),(32009,1,True)],(32008,1,True)),
                ((32002,2,False),[(32002,1,False)],(32003,1,False)),
            ):
                if self.second and self.combine_second:
                    if await self._read_block(result,*combined):
                        continue
                    # Some controllers reject wider reads. Keep the original layout.
                    self.combine_second=False
                for block in single:
                    await self._read_block(result,*block)
                if self.second:
                    await self._read_block(result,*extra)
        if not self.legacy and 32018 in result:
            self.defrost_active,observed,changed=observe_defrost(
                self.defrost_active,result[32018],self.last_defrost,dt_util.utcnow()
            )
            if changed:
                self.last_defrost=observed
                self.defrost_store.async_delay_save(
                    lambda:{'last':self.last_defrost.isoformat()}, 1
                )
        now=time.monotonic()
        alarm_due=now>=self.next_alarm
        reset_due=self.next_reset is None or now>=self.next_reset
        if alarm_due:
            self.next_alarm=now+60
        if reset_due:
            # Shift the second batch by half a minute after the initial full poll.
            self.next_reset=now+(30 if self.next_reset is None else 60)
        if self.legacy:
            try:
                result["pressure"]=(await self._poll_read(1,1,True,self.pressure))[0]
            except Exception as exc:
                self.logger.debug("Pressione: %s",exc)
            if reset_due:
                self.slow_cache.pop("pressure_reset",None)
                try:
                    async with self.lock:
                        reply=await self.client.read_coils(0,count=1,device_id=self.pressure)
                        if not reply.isError():
                            self.slow_cache["pressure_reset"]=int(reply.bits[0])
                except Exception as exc:
                    self.logger.debug("Reset pressione: %s",exc)
            for key,address in (("power",50536),("energy",50780)):
                if key=="energy":
                    if not alarm_due and key in self.slow_cache:
                        continue
                    self.slow_cache.pop(key,None)
                try:
                    a,b=await self._poll_read(address,2,False,self.meter)
                    v=(a<<16)|b
                    if v>=2**31:v-=2**32
                    if key=="energy":self.slow_cache[key]=v
                    else:result[key]=v
                except Exception as exc:self.logger.debug("Contatore: %s",exc)
        for i,slave in enumerate(self.fans,1):
            # Register 31 follows the RPM reads on this same slave. Report its
            # result with the retry, without an extra probe or a cached value.
            retried_speed=False
            speed_error=None
            for address in (3,31,0,10,17):
                key=(i,address)
                slow=address in (0,10,17)
                if slow:
                    if not (reset_due if address==0 else alarm_due):
                        continue
                    self.slow_cache.pop(key,None)
                try:
                    if self.legacy and address==3:
                        attempts=0
                        async def read_speed():
                            nonlocal attempts
                            attempts+=1
                            return (await self._poll_read(3,1,True,slave,fan_speed=True))[0]
                        try:
                            value=await read_fan_speed_once_more(read_speed)
                        except Exception as exc:
                            speed_error=exc
                            raise
                        finally:
                            retried_speed=attempts==2
                    else:
                        value=(await self._poll_read(address,1,address!=0,slave))[0]
                    if slow:self.slow_cache[key]=value
                    else:result[key]=value
                except Exception as exc:
                    self.logger.debug("Ventola %s registro %s: %s",i,address,exc)
                if address==31 and retried_speed:
                    self._report_speed_retry(slave,speed_error,power_ok=key in result)
        if alarm_due and self.fans:
            await self._observe_alarms()
        # Cached values alone must not make an unreachable machine look online.
        if result:
            result.update(self.slow_cache)
        return result

    def _publish_readback(self,address,value):
        if self.poll_updates is not None:
            self.poll_updates[address]=value
        updated=dict(self.data or {})
        updated[address]=value
        self.async_set_updated_data(updated)

    async def write(self,address,value):
        """Write once. Allow Legacy holding registers time to settle on readback.

        Keep this coordinator's poll out of the entire confirmation sequence.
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
                        self._publish_readback(address,exc.last_value)
                        raise RuntimeError(
                            f"Registro {address}: comando {desired} inviato ma "
                            f"non confermato dopo {exc.elapsed:.2f} s; "
                            f"ultimo valore letto {exc.last_value}"
                        ) from exc
                    raise RuntimeError(
                        f"Registro {address}: comando {desired} inviato ma "
                        f"nessuna lettura di conferma riuscita dopo "
                        f"{exc.elapsed:.2f} s; "
                        f"ultimo errore: {str(exc.last_error) or type(exc.last_error).__name__}"
                    ) from exc
            else:
                confirmed = (await self.read(address, 1, False))[0]

            self._publish_readback(address,confirmed)
            if confirmed != desired:
                raise RuntimeError(
                    f"Registro {address}: valore richiesto {desired}, letto {confirmed}"
                )

    async def reset_pressure(self,value):
        async with self.lock:
            await self.connect()
            response=await self._request(self.client.write_coil,0,bool(value),device_id=self.pressure)
            if response.isError():raise RuntimeError("Reset pressione fallito")
            self.slow_cache.pop("pressure_reset",None)
            self.next_reset=0
        await self.async_request_refresh()

    async def _write_fan_reset(self,index,value):
        response=await self._request(self.client.write_register,0,int(value),device_id=self.fans[index-1])
        if response.isError():raise RuntimeError(f"Reset ventola fallito: {response}")
        self.slow_cache.pop((index,0),None)
        self.next_reset=0
        self.next_alarm=0

    async def reset_fan(self,index,value):
        async with self.alarm_lock:
            async with self.lock:
                await self.connect()
                await self._write_fan_reset(index,value)
            event=self.fan_journal.active(self.fans[index-1])
            if value and event:
                self.fan_journal.update(event,reset=utc_now().isoformat(),tipo_reset='da switch HA',notifica=None)
                await self._save_alarms()
        await self.async_request_refresh()
