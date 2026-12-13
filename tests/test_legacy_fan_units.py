"""Ensure Ariabox Legacy fan speed matches previous Modbus YAML labels."""
import importlib.util
import pathlib
import unittest

PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "legacy_names.py"
)
spec = importlib.util.spec_from_file_location("legacy_units_under_test", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyFanUnitTests(unittest.TestCase):
    def test_legacy_speed_uses_original_giri_unit(self):
        for fan in (1, 2, 3):
            with self.subTest(fan=fan):
                self.assertEqual(module.legacy_fan_unit(True, 3, "rpm"), "Giri")

    def test_nonlegacy_speed_keeps_rpm(self):
        self.assertEqual(module.legacy_fan_unit(False, 3, "rpm"), "rpm")

    def test_legacy_power_and_alarm_units_unchanged(self):
        self.assertEqual(module.legacy_fan_unit(True, 31, "W"), "W")
        self.assertIsNone(module.legacy_fan_unit(True, 10, None))
        self.assertIsNone(module.legacy_fan_unit(True, 17, None))

    def test_other_sensor_units_unchanged(self):
        self.assertEqual(module.legacy_fan_unit(True, 5, "°C"), "°C")


if __name__ == "__main__":
    unittest.main()
