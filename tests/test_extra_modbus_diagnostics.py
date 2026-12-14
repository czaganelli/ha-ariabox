"""Regression tests for extra_modbus request pacing and diagnostics."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/"custom_components"/"ariabox"/"extra_modbus_diagnostics.py"
spec=importlib.util.spec_from_file_location("extra_modbus_diag_test",MODULE)
diagnostics=importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics)


class ExtraModbusDiagnosticsTests(unittest.TestCase):
    def test_error_thresholds(self):
        d=diagnostics.ModbusFailureTracker()
        flags=[d.failure(3) for _ in range(101)]
        self.assertEqual([i for i,(_,log) in enumerate(flags,1) if log],
                         [1,5,10,25,50,100])
        self.assertEqual(flags[0][0],1)
        self.assertEqual(flags[-1][0],101)

    def test_per_slave_isolation_and_recovery(self):
        d=diagnostics.ModbusFailureTracker()
        self.assertEqual(d.failure(3),(1,True))
        self.assertEqual(d.failure(3),(2,False))
        self.assertEqual(d.failure(1),(1,True))
        self.assertEqual(d.success(3),2)
        self.assertEqual(d.success(3),0)
        self.assertEqual(d.failure(3),(1,True))
        self.assertEqual(d.success(1),1)

    def test_extra_driver_has_paced_read_and_write(self):
        source=(MODULE.parent/"extra_modbus.py").read_text(encoding="utf-8")
        self.assertIn('self.request_gap_ms = int(data.get("request_gap_ms", 150))',source)
        self.assertIn("self.gateway.legacy_pacer.run(",source)
        self.assertIn("response = await self._request(read, address, count=1",source)
        self.assertIn("response = await self._request(read, address, count=count",source)
        self.assertIn("self.client.write_coil, address, bool(value)",source)
        self.assertIn("self.client.write_register, address, int(value)",source)
        self.assertIn("self.diagnostics.failure(slave)",source)
        self.assertIn("self.diagnostics.success(slave)",source)

    def test_schema_has_configurable_pause(self):
        source=(MODULE.parent/"yaml_config.py").read_text(encoding="utf-8")
        self.assertIn('vol.Optional("request_gap_ms", default=150): bounded_int(0, 1000)',source)


if __name__=="__main__":
    unittest.main()
