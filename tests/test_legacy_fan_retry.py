"""Regression tests for transient Legacy fan-speed input-register errors."""
import ast
import importlib.util
from pathlib import Path
import unittest

PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "fan_read_retry.py"
)
spec = importlib.util.spec_from_file_location("fan_read_retry_under_test", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyFanReadRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_successful_first_read_not_repeated(self):
        calls = []
        delays = []

        async def read():
            calls.append(630)
            return 630

        async def sleep(value):
            delays.append(value)

        self.assertEqual(
            await module.read_fan_speed_once_more(read, sleep=sleep),
            630,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(delays, [])

    async def test_one_transient_error_recovers(self):
        calls = []
        delays = []

        async def read():
            calls.append(1)
            if len(calls) == 1:
                raise TimeoutError("Temporary Modbus read failure")
            return 643

        async def sleep(value):
            delays.append(value)

        self.assertEqual(
            await module.read_fan_speed_once_more(read, sleep=sleep),
            643,
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(delays, [0.2])

    async def test_two_failures_do_not_return_old_value(self):
        calls = []
        async def read():
            calls.append(1)
            raise TimeoutError("Modbus timeout")

        async def sleep(value):
            pass

        with self.assertRaises(TimeoutError):
            await module.read_fan_speed_once_more(read, sleep=sleep)
        self.assertEqual(len(calls), 2)

    def test_only_legacy_fan_speed_uses_retry(self):
        coordinator = (
            PATH.parent / "coordinator.py"
        ).read_text(encoding="utf-8")
        tree = ast.parse(coordinator)
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name)
                 and node.func.id == "read_fan_speed_once_more"]
        self.assertEqual(len(calls), 1)
        guard = ast.dump(ast.parse("self.legacy and address == 3", mode="eval").body)
        self.assertTrue(any(isinstance(node, ast.If) and ast.dump(node.test) == guard
                            and any(calls[0] in ast.walk(stmt) for stmt in node.body)
                            for node in ast.walk(tree)))
        self.assertIn("self.logger.debug(\"Ventola %s registro %s: %s\"", coordinator)


if __name__ == "__main__":
    unittest.main()
