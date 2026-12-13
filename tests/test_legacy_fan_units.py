"""Fan speed remains in rpm for both Ariabox driver generations."""
import pathlib
import unittest

PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "sensor.py"
)


class FanSpeedUnitTests(unittest.TestCase):
    def test_shared_fan_speed_spec_uses_rpm(self):
        source = PATH.read_text(encoding="utf-8")
        self.assertIn('(3,"Velocità","rpm",None)', source)

    def test_no_legacy_unit_override(self):
        source = PATH.read_text(encoding="utf-8")
        self.assertIn("self._attr_native_unit_of_measurement=u", source)
        self.assertNotIn("legacy_fan_unit", source)

    def test_power_unit_unchanged(self):
        source = PATH.read_text(encoding="utf-8")
        self.assertIn('(31,"Potenza","W","power")', source)


if __name__ == "__main__":
    unittest.main()
