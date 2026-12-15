"""Pure unit tests for the shared ModbusUnit PyModbus-compatible facade."""
import importlib.util
from pathlib import Path
import unittest

PATH=(Path(__file__).resolve().parents[1]/
      "custom_components"/"ariabox"/"shared_modbus_compat.py")
spec=importlib.util.spec_from_file_location("shared_compat_test",PATH)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FakeUnit:
    connected=True
    def __init__(self):
        self.calls=[]
    async def read_holding_registers(self,a,n):
        self.calls.append(("holding",a,n))
        return [4]*n
    async def read_input_registers(self,a,n):
        self.calls.append(("input",a,n))
        return [5]*n
    async def read_coils(self,a,n):
        self.calls.append(("coils",a,n))
        return [True]*n
    async def write_registers(self,a,values):
        self.calls.append(("write16",a,list(values)))
    async def write_register(self,a,value):
        self.calls.append(("write6",a,value))
    async def write_coil(self,a,value):
        self.calls.append(("write5",a,value))


class SharedClimateTests(unittest.IsolatedAsyncioTestCase):
    async def test_preserves_legacy_register_reads(self):
        unit=FakeUnit()
        client=module.SharedUnitClient({6:unit})
        r=await client.read_holding_registers(4,count=2,device_id=6)
        self.assertFalse(r.isError())
        self.assertEqual(r.registers,[4,4])
        r=await client.read_input_registers(3,count=1,device_id=6)
        self.assertEqual(r.registers,[5])
        self.assertEqual(unit.calls,[("holding",4,2),("input",3,1)])

    async def test_preserves_fc16_climate_write(self):
        unit=FakeUnit()
        client=module.SharedUnitClient({6:unit})
        result=await client.write_registers(2,[0],device_id=6)
        self.assertFalse(result.isError())
        self.assertEqual(unit.calls,[("write16",2,[0])])

    async def test_fan_and_pressure_reset(self):
        fan=FakeUnit()
        pressure=FakeUnit()
        client=module.SharedUnitClient({1:fan,4:pressure})
        await client.write_register(0,1,device_id=1)
        await client.write_coil(0,True,device_id=4)
        self.assertEqual((await client.read_coils(0,count=1,device_id=4)).bits,[True])
        self.assertEqual(fan.calls,[("write6",0,1)])
        self.assertEqual(pressure.calls[:1],[("write5",0,True)])

    async def test_lazy_connection_and_no_close(self):
        unit=FakeUnit()
        client=module.SharedUnitClient({6:unit})
        self.assertTrue(client.connected)
        self.assertTrue(await client.connect())
        client.close()
        self.assertTrue(client.connected)

    async def test_missing_slave_fails_loudly(self):
        client=module.SharedUnitClient({6:FakeUnit()})
        with self.assertRaises(KeyError):
            await client.read_input_registers(5,count=1,device_id=1)

    def test_climate_always_uses_shared_manager(self):
        source=(PATH.parent/"coordinator.py").read_text(encoding="utf-8")
        self.assertIn("self.client=make_shared_client(hass,entry)",source)
        self.assertNotIn("AsyncModbusTcpClient",source)
        self.assertNotIn("shared_connection",source)
        self.assertNotIn("ariabox_gateways",source)

    def test_native_config_uses_temporary_unit(self):
        source=(PATH.parent/"config_flow.py").read_text(encoding="utf-8")
        self.assertIn("async_get_temporary_unit(",source)
        self.assertNotIn("AsyncModbusTcpClient",source)
        self.assertNotIn('vol.Required("shared_connection"',source)

    def test_extra_driver_not_loaded(self):
        source=(PATH.parent/"__init__.py").read_text(encoding="utf-8")
        self.assertNotIn("ExtraModbusCoordinator",source)
        self.assertNotIn("SOURCE_IMPORT",source)
        self.assertIn('if entry.data.get("model") == "extra":',source)




if __name__=="__main__":
    unittest.main()
