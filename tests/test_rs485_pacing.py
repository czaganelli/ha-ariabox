"""Unit tests for per-gateway inter-request RS485 pacing."""
import importlib.util
from pathlib import Path
import unittest

PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "rs485_pacing.py"
)
spec = importlib.util.spec_from_file_location("rs485_pacing", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyPacingTests(unittest.IsolatedAsyncioTestCase):
    async def test_first_request_is_not_delayed(self):
        clock=[100.0]
        gaps=[]
        calls=[]

        async def sleep(value):
            gaps.append(value)
            clock[0]+=value

        async def op():
            calls.append(clock[0])
            return 15

        pacer=module.LegacyRequestPacer()
        self.assertEqual(await pacer.run(op,150,monotonic=lambda:clock[0],sleep=sleep),15)
        self.assertEqual(calls,[100.0])
        self.assertEqual(gaps,[])

    async def test_subsequent_requests_observe_gap_from_completion(self):
        clock=[100.0]
        sleeps=[]
        pacer=module.LegacyRequestPacer()

        async def sleep(value):
            sleeps.append(value)
            clock[0]+=value

        async def op():
            clock[0]+=0.025
            return 1

        await pacer.run(op,150,monotonic=lambda:clock[0],sleep=sleep)
        await pacer.run(op,150,monotonic=lambda:clock[0],sleep=sleep)
        self.assertAlmostEqual(sleeps[0],0.15,places=5)

    async def test_elapsed_time_counts_toward_gap(self):
        clock=[100.0]
        sleeps=[]
        pacer=module.LegacyRequestPacer()
        async def sleep(value):
            sleeps.append(value)
            clock[0]+=value
        async def op():
            return 1
        await pacer.run(op,150,monotonic=lambda:clock[0],sleep=sleep)
        clock[0]+=0.11
        await pacer.run(op,150,monotonic=lambda:clock[0],sleep=sleep)
        self.assertAlmostEqual(sleeps[0],0.04,places=5)

    async def test_zero_disables_gap(self):
        clock=[100.0]
        sleeps=[]
        pacer=module.LegacyRequestPacer()
        async def sleep(value):
            sleeps.append(value)
        async def op():
            return 1
        await pacer.run(op,0,monotonic=lambda:clock[0],sleep=sleep)
        await pacer.run(op,0,monotonic=lambda:clock[0],sleep=sleep)
        self.assertEqual(sleeps,[])

    async def test_failure_still_sets_end_time(self):
        clock=[100.0]
        sleeps=[]
        pacer=module.LegacyRequestPacer()
        async def sleep(value):
            sleeps.append(value)
            clock[0]+=value
        async def fail():
            raise TimeoutError("RTU timeout")
        async def success():
            return 7
        with self.assertRaises(TimeoutError):
            await pacer.run(fail,150,monotonic=lambda:clock[0],sleep=sleep)
        self.assertEqual(
            await pacer.run(success,150,monotonic=lambda:clock[0],sleep=sleep),7
        )
        self.assertAlmostEqual(sleeps[0],0.15,places=5)

    def test_driver_paces_all_legacy_reads_and_writes(self):
        source=(PATH.parent / "coordinator.py").read_text(encoding="utf-8")
        self.assertIn("self.rs485_gap_ms=int(entry.data.get(\"rs485_gap_ms\",150))",source)
        self.assertIn("self.gateway.legacy_pacer.run(",source)
        self.assertIn("await self._request(self.client.read_coils",source)
        self.assertIn("await self._request(self.client.write_register",source)
        self.assertIn("self._record_read_failure(target,address,operation,exc)",source)

    def test_config_exposes_legacy_only_gap(self):
        source=(PATH.parent / "config_flow.py").read_text(encoding="utf-8")
        self.assertIn('fields[vol.Required("rs485_gap_ms"',source)
        self.assertIn('"rs485_gap_ms")',source)


if __name__ == "__main__":
    unittest.main()
