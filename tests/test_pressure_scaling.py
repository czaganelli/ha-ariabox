"""Regression test for the non-Legacy pressure register scaling."""
import ast
from pathlib import Path
import unittest

PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "const.py"
)


def sensor_specs():
    tree = ast.parse(PATH.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "SENSORS"
            for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError("SENSORS definition not found")


class CurrentPressureScalingTests(unittest.TestCase):
    def test_both_pressures_are_in_tenths_of_bar(self):
        pressure_sensors = {
            row[1]: row for row in sensor_specs()
            if row[1] in (32012, 32013)
        }
        self.assertEqual(set(pressure_sensors), {32012, 32013})
        for address, spec in pressure_sensors.items():
            with self.subTest(address=address):
                self.assertFalse(spec[2]) # Holding register
                self.assertFalse(spec[3]) # Unsigned
                self.assertAlmostEqual(spec[4], 0.1)
                self.assertEqual(spec[5], "bar")
                self.assertEqual(spec[6], "pressure")
                # Example: raw 250 => 25.0 bar, not 250 bar.
                self.assertAlmostEqual(250 * spec[4], 25.0)

    def test_other_sensor_scaling_is_unchanged(self):
        specs = {row[1]: row for row in sensor_specs()}
        self.assertAlmostEqual(specs[30006][4], 0.1)
        self.assertAlmostEqual(specs[32002][4], 1)


if __name__ == "__main__":
    unittest.main()
