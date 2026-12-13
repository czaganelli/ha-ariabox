"""Regression tests for Ariabox Legacy entity IDs without Home Assistant runtime."""
import importlib.util
import pathlib
import unittest

PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "legacy_names.py"
)
spec = importlib.util.spec_from_file_location("legacy_names", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyNameTests(unittest.TestCase):
    def test_correct_pressures_energy_and_temperature(self):
        cases = {
            "legacy_pressure": "sensor.pressione_ariabox_09",
            "legacy_5": "sensor.temperatura_ariabox_09",
            "legacy_power": "sensor.consumo_istantaneo_ariabox_09",
            "legacy_energy": "sensor.consumo_ariabox_09",
            "fan_total_power": "sensor.potenza_totale_ventole_ariabox_09",
        }
        for key, expected in cases.items():
            with self.subTest(key=key):
                self.assertEqual(
                    module.legacy_target_id("sensor", "ariabox_09", key),
                    expected,
                )

    def test_fans(self):
        for fan in (1, 2, 3):
            for address, prefix in (
                ("3", "ventola"),
                ("31", "consumo_ventola"),
                ("10", "allarme_1_ventola"),
                ("17", "allarme_2_ventola"),
            ):
                with self.subTest(fan=fan, address=address):
                    expected = f"sensor.{prefix}_{fan}_ariabox_09"
                    self.assertEqual(
                        module.legacy_target_id(
                            "sensor", "ariabox_09", f"fan_{fan}_{address}"
                        ),
                        expected,
                    )

    def test_switches(self):
        self.assertEqual(
            module.legacy_target_id("switch", "ariabox_09", "pressure_reset"),
            "switch.reset_pressione_ariabox_09",
        )
        self.assertEqual(
            module.legacy_target_id("switch", "ariabox_09", "fan_1_reset"),
            "switch.reset_ventola_1_ariabox_09",
        )

    def test_old_generated_ids_are_recognized(self):
        old = module.legacy_old_ids("sensor", "ariabox_09", "legacy_pressure")
        self.assertIn("sensor.ariabox_09_pressione", old)
        old = module.legacy_old_ids("sensor", "ariabox_09", "fan_1_3")
        self.assertIn("sensor.ariabox_09_ventola_1_velocita", old)

    def test_custom_ids_and_climate_are_not_matched(self):
        self.assertIsNone(module.legacy_target_id("climate", "ariabox_09", "climate"))
        self.assertEqual(module.legacy_old_ids("sensor", "ariabox_09", "climate"), ())
        self.assertNotIn(
            "sensor.custom_pressione_ariabox_09",
            module.legacy_old_ids("sensor", "ariabox_09", "legacy_pressure"),
        )
        self.assertIsNone(module.legacy_target_id("sensor", "ariabox_09", "unknown"))


if __name__ == "__main__":
    unittest.main()
