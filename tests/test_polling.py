"""Exercise the actual poll, shared-unit adapter and confirmations without hardware."""
import asyncio
from importlib import import_module
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch


class Coordinator:
    def __init__(self, hass, logger, name, update_interval):
        self.name = name
        self.logger = MagicMock()
        self.data = {}
        self.async_request_refresh = AsyncMock()

    def async_set_updated_data(self, data):
        self.data = data


class Unit:
    connected = True

    def __init__(self, address, calls):
        self.address = address
        self.calls = calls
        self.failed = set()
        self.words = {}
        self.reject_wide = False

    def require_timeout(self, value):
        self.timeout = value

    def set_message_spacing(self, value):
        self.spacing = value

    async def read(self, kind, start, count):
        self.calls.append((self.address, kind, start, count))
        if (kind, start) in self.failed or self.reject_wide and start == 32005 and count == 5:
            raise TimeoutError('no response')
        return [self.words.get(start+i, 0) for i in range(count)]

    async def read_holding_registers(self, start, count):
        return await self.read('holding', start, count)

    async def read_input_registers(self, start, count):
        return await self.read('input', start, count)

    async def read_coils(self, start, count):
        return await self.read('coil', start, count)

    async def write_registers(self, start, values):
        self.calls.append((self.address, 'write', start, values[0]))
        self.words[start] = values[0]

    async def write_register(self, start, value):
        await self.write_registers(start, [value])

    async def write_coil(self, start, value):
        await self.write_registers(start, [value])


class PollTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        names = ('homeassistant', 'homeassistant.helpers', 'homeassistant.helpers.storage',
                 'homeassistant.util', 'homeassistant.helpers.update_coordinator',
                 'modbus_connection', 'homeassistant.components', 'homeassistant.components.modbus')
        modules = {name: MagicMock() for name in names}
        stub = modules['homeassistant.helpers.update_coordinator']
        stub.DataUpdateCoordinator = Coordinator
        stub.UpdateFailed = RuntimeError
        pkg = modules['poll_test'] = ModuleType('poll_test')
        pkg.__path__ = [str(Path(__file__).resolve().parents[1]/'custom_components'/'ariabox')]
        registry = patch.dict(sys.modules, modules)
        registry.start()
        self.addCleanup(registry.stop)
        self.calls = []
        self.now = 100
        modules['homeassistant.components.modbus'].async_get_unit.side_effect = (
            lambda hass, entry, params, address: Unit(address, self.calls))
        self.module = import_module('poll_test.coordinator')
        self.module.time = SimpleNamespace(monotonic=lambda: self.now)
        self.confirm = import_module('poll_test.write_confirmation')

    def make(self, legacy=True, second=False):
        data = dict(host='simulated', port=8899, interval=30, slave=6 if legacy else 1,
                    model='legacy' if legacy else 'current', fan_count=3, second_compressor=second)
        entry = SimpleNamespace(title='Test', data=data, entry_id='test')
        return self.module.AriaboxCoordinator(MagicMock(), entry)

    async def test_poll_batches(self):
        for legacy, second, expected in [(True,False,[21,14,17,14]), (False,False,[23,17,20,17]),
                                         (False,True,[22,16,19,16])]:
            c = self.make(legacy, second)
            for i, count in enumerate(expected):
                self.calls.clear()
                self.now = 100+30*i
                data = await c._async_update_data()
                self.assertEqual(len(self.calls), count)
                self.assertEqual(32008 in data, second)
                self.assertEqual(32003 in data, second)
                self.assertTrue(all((fan,addr) in data for fan in (1,2,3) for addr in (0,3,31,10,17)))
                if legacy:
                    self.assertTrue({'power','energy','pressure','pressure_reset'} <= data.keys())

    async def test_dual_fallback_preserves_all_values(self):
        c = self.make(False, True)
        unit = c.client.units[1]
        unit.words = {k:k for k in range(32002,32010)}
        expected = await c._async_update_data()
        unit.reject_wide = True
        self.assertEqual(await c._async_update_data(), expected)
        self.assertFalse(c.combine_second)
        self.calls.clear()
        self.assertEqual(await c._async_update_data(), expected)
        self.assertNotIn((1,'input',32005,5), self.calls)

    async def test_speed_failure_remains_until_same_register_recovers(self):
        c = self.make()
        unit = c.client.units[3]
        unit.failed.add(('input',3))
        for _ in range(2):
            data = await c._async_update_data()
            self.assertNotIn((3,3),data)
            self.assertIn((3,31),data)
        self.assertEqual(c.read_failures, {(3,'input',3):4})
        c.logger.info.assert_not_called()
        unit.failed.clear()
        await c._async_update_data()
        self.assertFalse(c.read_failures)
        c.logger.info.assert_called_once()

    async def test_resets_invalidate_cached_state(self):
        c = self.make()
        await c._async_update_data()
        await c.reset_fan(1,1)
        await c.reset_pressure(True)
        data = await c._async_update_data()
        self.assertEqual(data[(1,0)],1)
        self.assertEqual(data['pressure_reset'],1)
        self.assertEqual(c.async_request_refresh.await_count,2)

    async def test_command_between_reads_wins_over_early_poll(self):
        c = self.make()
        unit = c.client.units[6]
        original = unit.read_holding_registers
        entered, release = asyncio.Event(), asyncio.Event()
        async def hold(start,count):
            result = await original(start,count)
            if start == 4 and count == 2:
                entered.set()
                await release.wait()
            return result
        unit.read_holding_registers = hold
        async with asyncio.timeout(2):
            poll = asyncio.create_task(c._async_update_data())
            await entered.wait()
            write = asyncio.create_task(c.write(4,190))
            await asyncio.sleep(0)
            release.set()
            data, _ = await asyncio.gather(poll,write)
        self.assertEqual(data[4],190)
        self.assertEqual(self.calls[2:4],[(6,'write',4,190),(6,'holding',4,1)])
        self.assertEqual(sum(call[1]=='write' for call in self.calls),1)

    async def test_deadline_includes_slow_read_and_preserves_last_value(self):
        async def slow():
            await asyncio.sleep(1)
        count = 0
        async def read():
            nonlocal count
            count += 1
            if count == 1:
                return 0
            await slow()
        with self.assertRaises(self.confirm.ConfirmationFailed) as err:
            await self.confirm.confirm_register(read,1,timeout=.05,delays=(0,0))
        self.assertEqual(err.exception.last_value,0)
        self.assertLess(err.exception.elapsed,.5)
        self.assertIsInstance(err.exception.last_error,TimeoutError)

    async def test_timeout_does_not_repeat_write(self):
        c = self.make()
        c.client.units[6].failed.add(('holding',4))
        async def quick(read, desired):
            return await self.confirm.confirm_register(read,desired,delays=(0,0,0))
        self.module.confirm_register = quick
        with self.assertRaises(RuntimeError):
            await c.write(4,190)
        self.assertEqual(self.calls.count((6,'write',4,190)),1)
        self.assertEqual(self.calls.count((6,'holding',4,1)),3)
        self.assertNotIn(4,c.data)

    async def test_unreachable_does_not_publish_cached_readings_alone(self):
        c = self.make()
        await c._async_update_data()
        self.now += 10
        for address, kind, start, count in self.calls:
            c.client.units[address].failed.add((kind,start))
        with self.assertRaises(RuntimeError):
            await c._async_update_data()

    async def test_incomplete_response_does_not_clear_failure(self):
        c = self.make()
        unit = c.client.units[6]
        unit.read_holding_registers = AsyncMock(return_value=[1])
        data = await c._async_update_data()
        self.assertNotIn(0,data)
        self.assertNotIn(4,data)
        self.assertEqual(c.read_failures[(6,'holding',0)],1)

    async def test_only_legacy_speed_is_retried_on_the_bus(self):
        for legacy, slave in ((True,1), (False,11)):
            self.calls.clear()
            c = self.make(legacy)
            c.client.units[slave].failed.update({('input',3),('input',31)})
            data = await c._async_update_data()
            self.assertEqual(self.calls.count((slave,'input',3,1)),2 if legacy else 1)
            self.assertEqual(self.calls.count((slave,'input',31,1)),1)
            self.assertNotIn((1,3),data)
            self.assertNotIn((1,31),data)

    async def test_isolated_failed_speed_read_recovers_without_warning(self):
        c = self.make()
        unit = c.client.units[1]
        unit.read_input_registers = AsyncMock(side_effect=[
            TimeoutError('first RPM read'), [642], [75], [0], [0]])
        data = await c._async_update_data()
        self.assertEqual(data[(1,3)],642)
        self.assertEqual(data[(1,31)],75)
        self.assertFalse(c.read_failures)
        c.logger.warning.assert_not_called()
        c.logger.info.assert_not_called()

    async def test_both_rpm_reads_fail_then_recover(self):
        c = self.make()
        unit = c.client.units[1]
        unit.words[3] = 612
        self.assertEqual((await c._async_update_data())[(1,3)],612)
        unit.failed.add(('input',3))
        data = await c._async_update_data()
        self.assertNotIn((1,3),data)
        self.assertIn((1,31),data)
        c.logger.warning.assert_called_once()
        self.assertIn('dopo 2 tentativi',c.logger.warning.call_args.args[0])
        self.assertEqual(c.fan_failed_cycles,{1:1})
        unit.failed.clear()
        unit.words[3] = 632
        self.assertEqual((await c._async_update_data())[(1,3)],632)
        c.logger.info.assert_called_once()
        self.assertFalse(c.fan_failed_cycles)

    async def test_rpm_warning_uses_same_poll_and_slave_even_for_zero_watts(self):
        c = self.make()
        await c._async_update_data()  # Successful power readings must not be reused.
        self.calls.clear()
        for slave in (1,2):
            c.client.units[slave].failed.add(('input',3))
        c.client.units[2].failed.add(('input',31))
        data=await c._async_update_data()
        self.assertEqual(data[(1,31)],0)
        self.assertNotIn((2,31),data)
        warnings=[call.args[0] % call.args[1:] for call in c.logger.warning.call_args_list
                  if 'dopo 2 tentativi' in call.args[0]]
        self.assertEqual(len(warnings),2)
        self.assertIn('slave=1',warnings[0])
        self.assertIn('Potenza (addr=31) nello stesso ciclo, risposta ricevuta',warnings[0])
        self.assertIn('slave=2',warnings[1])
        self.assertIn('Potenza (addr=31) nello stesso ciclo, lettura fallita',warnings[1])
        for slave in (1,2,3):
            self.assertEqual(self.calls.count((slave,'input',31,1)),1)
            self.assertEqual(self.calls.count((slave,'input',3,1)),2 if slave!=3 else 1)
        self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_recovered_speed_warning_checks_power_only_for_current_cycle(self):
        c = self.make()
        unit=c.client.units[3]
        unit.read_input_registers=AsyncMock(side_effect=[
            TimeoutError('rpm'),[602],[70],[0],[0],
            TimeoutError('rpm'),[604],[72],
            TimeoutError('rpm'),[606],TimeoutError('power'),[0],[0]])
        for _ in range(3):
            data=await c._async_update_data()
            self.now+=30
        self.assertEqual(data[(3,3)],606)
        self.assertNotIn((3,31),data)
        warnings=[call.args[0] % call.args[1:] for call in c.logger.warning.call_args_list
                  if 'recuperati al secondo' in call.args[0]]
        self.assertEqual(len(warnings),1)
        self.assertIn('slave=3',warnings[0])
        self.assertIn('recuperi in 10 minuti=3',warnings[0])
        self.assertIn('Potenza (addr=31) nello stesso ciclo, lettura fallita',warnings[0])

    async def test_recurring_recoveries_are_rate_limited_per_slave(self):
        c = self.make()
        for slave in [1,1,2,1,1,2,2]:
            c._report_speed_retry(slave,None,power_ok=True)
            self.now+=30
        self.assertEqual(c.logger.warning.call_count,2)
        self.assertEqual([x.args[2] for x in c.logger.warning.call_args_list],[1,2])
        self.now+=601
        c._report_speed_retry(1,None,power_ok=True)
        self.assertEqual(c.logger.warning.call_count,2)
        self.assertEqual(c.fan_recoveries[1][1],1)

    async def test_power_and_meter_failures_still_warn_immediately(self):
        c = self.make()
        c.client.units[2].failed.add(('input',31))
        c.client.units[5].failed.add(('holding',50780))
        data = await c._async_update_data()
        self.assertNotIn((2,31),data)
        self.assertNotIn('energy',data)
        self.assertEqual(c.logger.warning.call_count,2)
        self.assertEqual(c.read_failures,{(2,'input',31):1,(5,'holding',50780):1})

    def journal_test(self, legacy=True):
        c = self.make(legacy)
        c.alarm_store = AsyncMock()
        alarms = import_module("poll_test.fan_alarms")
        from datetime import datetime, timezone
        self.module.utc_now = lambda: datetime.fromtimestamp(1800000000+self.now, timezone.utc)
        self.module.dt_util.parse_datetime.side_effect=datetime.fromisoformat
        self.module.dt_util.as_local.side_effect=lambda v: v
        self.notifications = sys.modules['homeassistant.components'].persistent_notification
        return c,alarms

    async def test_history_rereads_and_power_loss_are_not_alarms(self):
        for legacy, slave in ((True,1),(False,11)):
            c,_ = self.journal_test(legacy)
            unit=c.client.units[slave]
            unit.failed.add(('input',31))
            await c._async_update_data()
            self.assertEqual(c.fan_journal.events,[])
            unit.words.update({10:4,17:33})
            self.now+=60
            await c._async_update_data()
            self.assertEqual(len(c.fan_journal.events),1)
            event=c.fan_journal.events[0]
            self.assertEqual((event['ventola'],event['reg10'],event['reg17']),(1,4,33))
            self.now+=30
            await c._async_update_data()
            self.notifications.async_create.assert_not_called()
            self.now+=30
            await c._async_update_data()
            self.notifications.async_create.assert_called_once()
            self.now+=60
            await c._async_update_data()
            self.notifications.async_create.assert_called_once()
            self.assertEqual(len(c.fan_journal.events),1)
            self.assertFalse(any(row[1]=='write' for row in self.calls))
            unit.words.update({10:0,17:0})
            unit.failed.add(('input',17))
            self.now+=60
            await c._async_update_data()
            self.assertNotIn('fine',event)
            unit.failed.clear()
            self.now+=60
            await c._async_update_data()
            self.assertEqual(event['esito'],'rientrato')
            self.notifications.async_dismiss.assert_called_once()
            self.notifications.reset_mock()

    async def test_manual_reset_records_and_verifies_real_registers(self):
        c,_ = self.journal_test()
        unit=c.client.units[2]
        unit.words.update({10:2,17:0})
        await c._async_update_data()
        self.assertFalse(any(row[1]=='write' for row in self.calls))
        await c.reset_fan(2,1)
        self.assertEqual(c.fan_journal.events[0]['tipo_reset'],'da switch HA')
        unit.words[0]=0
        self.now+=15
        await c._async_update_data()
        self.assertNotIn('fine',c.fan_journal.events[0])
        self.assertIn('dopo il reset',self.notifications.async_create.call_args.args[1])
        self.assertEqual(self.calls.count((2,'write',0,1)),1)

    async def test_ddmp_all_codes_recovery_and_blocks_without_writes(self):
        for legacy,slave in ((True,1),(False,11)):
            for pair in [(1,0),(2,0),(3,0)]+[(4,n) for n in (1,32,33,34,49,50,51,52,113,255)]:
                with self.subTest(legacy=legacy, pair=pair):
                    c,alarms=self.journal_test(legacy)
                    self.notifications.reset_mock()
                    unit=c.client.units[slave]
                    unit.words.update({10:pair[0],17:pair[1]})
                    await c._async_update_data()
                    event=c.fan_journal.active(slave)
                    self.assertEqual(len(alarms.DDMP_CODES),13)
                    self.assertIn(pair,alarms.DDMP_CODES)
                    self.assertEqual(event['descrizione'],alarms.describe(pair)[0])
                    blocking=pair in ((1,0),(2,0),(4,49),(4,50),(4,51),(4,255))
                    self.assertEqual(self.notifications.async_create.call_count,int(blocking))
                    self.now+=60
                    await c._async_update_data()
                    self.notifications.async_create.assert_called_once()
                    self.assertIn(event['descrizione'],self.notifications.async_create.call_args.args[1])
                    unit.words.update({10:0,17:0})
                    self.now+=60
                    await c._async_update_data()
                    self.assertEqual(event['esito'],'rientrato')
                    self.notifications.async_dismiss.assert_called_once()
                    self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_restart_rechecks_active_block_without_duplicate_history(self):
        c,_=self.journal_test()
        c.client.units[1].words.update({10:4,17:49})
        await c._async_update_data()
        saved=c.alarm_store.async_save.await_args.args[0]
        self.notifications.async_create.assert_called_once()
        self.notifications.reset_mock()
        c,_=self.journal_test()
        c.alarm_store.async_load.return_value=saved
        await c.async_load_alarms()
        self.notifications.async_create.assert_not_called()
        c.client.units[1].words.update({10:4,17:49})
        for i in range(2):
            self.now+=60
            await c._async_update_data()
        self.notifications.async_create.assert_called_once()
        self.assertIn('Blocco DDMP',self.notifications.async_create.call_args.args[1])
        self.assertEqual(len(c.fan_journal.events),1)
        self.assertEqual(c.fan_journal.active(1)['inizio'],saved[0]['inizio'])
        self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_transient_clears_across_restart_without_notification(self):
        c,_=self.journal_test()
        c.client.units[1].words.update({10:4,17:33})
        await c._async_update_data()
        saved=c.alarm_store.async_save.await_args.args[0]
        self.assertIn('troppo bassa',saved[0]['descrizione'])
        c,_=self.journal_test()
        c.alarm_store.async_load.return_value=saved
        await c.async_load_alarms()
        self.now+=60
        await c._async_update_data()
        self.assertEqual(len(c.fan_journal.events),1)
        self.assertEqual(c.fan_journal.events[0]['esito'],'rientrato')
        self.notifications.async_create.assert_not_called()
        self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_storage_error_incomplete_code_and_unknown_fault_never_reset(self):
        c,_=self.journal_test()
        unit=c.client.units[1]
        unit.words.update({10:4,17:999})
        unit.failed.add(('input',17))
        c.alarm_store.async_save.side_effect=OSError('disk')
        await c._async_update_data()
        self.assertEqual(c.fan_journal.active(1)['gestione'],'incompleto')
        self.assertTrue(c.fan_journal.dirty)
        c.alarm_store.async_save.side_effect=None
        unit.failed.clear()
        self.now+=60
        await c._async_update_data()
        self.assertFalse(c.fan_journal.dirty)
        self.assertEqual(c.fan_journal.active(1)['gestione'],'sconosciuto')
        self.assertEqual(len(c.fan_journal.events),1)
        self.notifications.async_create.assert_called_once()
        self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_rpm_timeout_is_distinct_from_ddmp_communication_lock(self):
        c,_=self.journal_test()
        unit=c.client.units[1]
        unit.failed.add(('input',3))
        await c._async_update_data()
        self.assertFalse(c.fan_journal.events)
        self.notifications.async_create.assert_not_called()
        unit.failed.clear()
        unit.words.update({10:4,17:255})
        self.now+=60
        await c._async_update_data()
        self.notifications.async_create.assert_called_once()
        self.assertIn('4/255',self.notifications.async_create.call_args.args[1])
        self.assertFalse(any(row[1]=='write' for row in self.calls))

    async def test_history_retains_active_fault_and_bounds_finished_rows(self):
        c,m=self.journal_test()
        j=c.fan_journal
        j.observe(1,1,(4,32),self.module.utc_now())
        for i in range(30):
            self.now+=60
            j.observe(2,2,(4,31+i),self.module.utc_now())
        self.assertEqual(len(j.events),m.MAX_EVENTS)
        self.assertEqual(j.active(1)['reg17'],32)
        self.assertEqual(j.active(2)['reg17'],60)
        self.assertEqual(j.events[-2]['esito'],'cambiato')

    async def test_forward_notification_only_for_confirmed_alarm_or_block(self):
        c,_=self.journal_test()
        fire=c.alarm_hass.bus.async_fire
        c.client.units[1].words.update({10:4,17:33})
        c.client.units[2].words.update({10:4,17:113})
        await c._async_update_data()
        fire.assert_not_called()
        c.client.units[2].words.update({10:0,17:0})
        c.client.units[3].words.update({10:2,17:0})
        for i in range(3):
            self.now+=60
            await c._async_update_data()
        self.assertEqual(fire.call_count,2)
        for call,fan,code,status in zip(fire.call_args_list,[1,3],["4/33","2/0"],["persistente","blocco"]):
            name,payload=call.args
            self.assertEqual(name,'ariabox_event')
            self.assertEqual(payload['type'],'fan_alert')
            self.assertEqual(payload['stato'],status)
            self.assertEqual(payload['ventola'],fan)
            self.assertEqual(payload["title"],f"Test · Ventola {fan}")
            self.assertIn(code,payload["message"])
            self.assertIn('Prima rilevazione',payload["message"])
        self.assertFalse(any(row[1]=='write' for row in self.calls))
