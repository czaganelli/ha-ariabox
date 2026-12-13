"""No-hardware write confirmation regressions for Ariabox Legacy."""
import importlib.util
from pathlib import Path
import unittest

PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "write_confirmation.py"
)
spec = importlib.util.spec_from_file_location("write_confirmation_under_test", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyWriteConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.delays = []

    async def sleep(self, duration):
        self.delays.append(duration)

    async def test_immediate_confirmation_does_not_wait(self):
        calls = []
        async def read():
            calls.append(1)
            return 1
        result = await module.confirm_register(read, 1, sleep=self.sleep)
        self.assertEqual(result, 1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.delays, [])

    async def test_delayed_controller_transitions_to_on(self):
        observed = [0, 0, 0, 1]
        async def read():
            return observed.pop(0)
        result = await module.confirm_register(read, 1, sleep=self.sleep)
        self.assertEqual(result, 1)
        self.assertEqual(self.delays, [0.25, 0.5, 0.75])

    async def test_delayed_controller_transitions_to_off(self):
        observed = [1, 1, 0]
        async def read():
            return observed.pop(0)
        result = await module.confirm_register(read, 0, sleep=self.sleep)
        self.assertEqual(result, 0)
        self.assertEqual(self.delays, [0.25, 0.5])

    async def test_no_false_success_if_never_applied(self):
        async def read():
            return 0
        with self.assertRaises(module.ConfirmationFailed) as ctx:
            await module.confirm_register(read, 1, sleep=self.sleep)
        self.assertEqual(ctx.exception.last_value, 0)
        self.assertAlmostEqual(ctx.exception.elapsed, 10.0)
        self.assertEqual(ctx.exception.attempts, 12)

    async def test_mode_change_confirmed_after_more_than_3_5_seconds(self):
        # Register 1 may still return the previous HVAC mode after the
        # controller acknowledges the write. Never re-send the command.
        observed = iter([1] * 8 + [3])
        calls = 0

        async def read():
            nonlocal calls
            calls += 1
            return next(observed)

        self.assertEqual(
            await module.confirm_register(read, 3, sleep=self.sleep),
            3,
        )
        self.assertEqual(calls, 9)
        self.assertGreater(sum(self.delays), 3.5)

    async def test_wait_window_is_exactly_10_seconds(self):
        self.assertEqual(module.LEGACY_CONFIRM_DELAYS[0], 0.0)
        self.assertAlmostEqual(sum(module.LEGACY_CONFIRM_DELAYS), 10.0)

    async def test_transient_read_failure_can_recover(self):
        reads = iter([OSError("read timeout"), 0, 1])
        async def read():
            value = next(reads)
            if isinstance(value, Exception):
                raise value
            return value
        self.assertEqual(
            await module.confirm_register(read, 1, sleep=self.sleep),
            1,
        )

    async def test_all_read_failures_are_reported(self):
        async def read():
            raise OSError("Modbus timeout")
        with self.assertRaises(module.ConfirmationFailed) as ctx:
            await module.confirm_register(read, 1, sleep=self.sleep)
        self.assertIsNone(ctx.exception.last_value)
        self.assertIsInstance(ctx.exception.last_error, OSError)

    async def test_custom_backoff_window_for_tests(self):
        async def read():
            return 0
        with self.assertRaises(module.ConfirmationFailed) as ctx:
            await module.confirm_register(
                read, 1, delays=(0, 0.1, 0.1), sleep=self.sleep
            )
        self.assertAlmostEqual(ctx.exception.elapsed, 0.2)
        self.assertEqual(ctx.exception.attempts, 3)

    async def test_write_path_keeps_single_command_and_shared_lock(self):
        # Static check: the readback helper performs reads only; the
        # coordinator retains precisely one write in the write() method.
        source = (
            PATH.parent / "coordinator.py"
        ).read_text()
        start = source.index("    async def write(self,address,value):")
        end = source.index("    async def reset_pressure", start)
        write_body = source[start:end]
        # Legacy writes now pass through the RS485 pacing wrapper. It
        # invokes the write once, before the bounded readback loop.
        self.assertEqual(write_body.count("self.client.write_registers,"), 1)
        self.assertIn("await self._request(", write_body)
        self.assertIn("async with self.lock:", write_body)
        self.assertIn("await confirm_register(readback, desired)", write_body)
        self.assertNotIn("self.client.write_register,", write_body)


if __name__ == "__main__":
    unittest.main()
