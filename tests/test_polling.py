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
        return self.module.AriaboxCoordinator(None, entry)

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
