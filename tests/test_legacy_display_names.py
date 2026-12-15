"""Regression tests for names displayed on Legacy entities vs original Modbus YAML."""
import importlib.util
import pathlib
import unittest

PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "custom_components" / "ariabox" / "legacy_names.py"
)
spec = importlib.util.spec_from_file_location("legacy_names_display", PATH)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LegacyFriendlyNameTests(unittest.TestCase):
    def test_base_sensors_match_original_yaml_labels(self):
        names = {
            "legacy_power": "Consumo istantaneo Ariabox 09",
            "legacy_energy": "Consumo Ariabox 09",
            "legacy_5": "Temperatura Ariabox 09",
            "legacy_pressure": "Pressione Ariabox 09",
            "fan_total_power": "Potenza totale ventole Ariabox 09",
        }
        for key, expected in names.items():
            with self.subTest(key=key):
                self.assertEqual(
                    module.legacy_display_name("Ariabox 09", key), expected
                )

    def test_fan_speed_matches_original_yaml(self):
        for number in (1, 2, 3):
            with self.subTest(fan=number):
                self.assertEqual(
                    module.legacy_display_name(
                        "Ariabox 09", f"fan_{number}_3"
                    ),
                    f"Ventola {number} Ariabox 09",
                )

    def test_fan_power_and_alarms(self):
        for key, expected in {
            "fan_1_31": "Consumo Ventola 1 Ariabox 09",
            "fan_2_31": "Consumo Ventola 2 Ariabox 09",
            "fan_3_31": "Consumo Ventola 3 Ariabox 09",
            "fan_1_10": "Allarme 1 Ventola 1 Ariabox 09",
            "fan_1_17": "Allarme 2 Ventola 1 Ariabox 09",
        }.items():
            with self.subTest(key=key):
                self.assertEqual(
                    module.legacy_display_name("Ariabox 09", key), expected
                )

    def test_reset_switches(self):
        self.assertEqual(
            module.legacy_display_name("Ariabox 09", "pressure_reset"),
            "Reset pressione Ariabox 09",
        )
        self.assertEqual(
            module.legacy_display_name("Ariabox 09", "fan_3_reset"),
            "Reset ventola 3 Ariabox 09",
        )


    def test_driver_entity_name_is_only_measurement_label(self):
        names = {
            "legacy_power": "Consumo istantaneo",
            "legacy_energy": "Consumo",
            "legacy_pressure": "Pressione",
            "legacy_5": "Temperatura",
            "fan_1_3": "Ventola 1",
            "fan_2_3": "Ventola 2",
            "fan_1_31": "Consumo Ventola 1",
            "fan_3_31": "Consumo Ventola 3",
        }
        for key, label in names.items():
            with self.subTest(key=key):
                self.assertEqual(module.legacy_entity_name(key), label)
                self.assertEqual(
                    module.legacy_display_name("Ariabox 09", key),
                    label + " Ariabox 09",
                )

    def test_entity_classes_set_full_explicit_friendly_name(self):
        root = PATH.parents[0]
        sensor = (root / "sensor.py").read_text(encoding="utf-8")
        switches = (root / "switch.py").read_text(encoding="utf-8")
        self.assertIn("from .legacy_names import legacy_display_name", sensor)
        self.assertIn("from .legacy_names import legacy_display_name", switches)
        self.assertIn('legacy_display_name(entry.title, f"legacy_{key}")',sensor)
        self.assertIn('legacy_display_name(entry.title, f"fan_{i}_{a}")',sensor)
        self.assertIn('legacy_display_name(entry.title, key)',sensor)
        self.assertIn('legacy_display_name(entry.title, f"fan_{i}_reset")',switches)
        self.assertIn('legacy_display_name(entry.title, key)',switches)
        entity=(root / "entity.py").read_text(encoding="utf-8")
        self.assertIn("self._attr_has_entity_name = False",entity)
        self.assertIn('self._legacy_suggested_object_id = target.split(".", 1)[1]',entity)

    def test_all_legacy_entities_have_full_display_names(self):
        for key in ("legacy_power", "legacy_energy", "legacy_pressure",
                    "legacy_5", "fan_total_power", "pressure_reset"):
            with self.subTest(key=key):
                self.assertTrue(module.legacy_display_name("Ariabox 09", key).endswith(" Ariabox 09"))
        for fan in (1,2,3):
            for address in ("3","31","10","17","reset"):
                key=f"fan_{fan}_{address}"
                with self.subTest(key=key):
                    self.assertTrue(module.legacy_display_name("Ariabox 09",key).endswith(" Ariabox 09"))

    def test_display_labels_are_independent_of_entity_id(self):
        # The friendly-name change must not alter the historic identifiers.
        self.assertEqual(
            module.legacy_target_id(
                "sensor", "ariabox_09", "legacy_power"
            ),
            "sensor.consumo_istantaneo_ariabox_09",
        )
        self.assertEqual(
            module.legacy_target_id("sensor", "ariabox_09", "fan_2_3"),
            "sensor.ventola_2_ariabox_09",
        )
        self.assertIsNone(
            module.legacy_display_name("Ariabox 09", "climate")
        )


if __name__ == "__main__":
    unittest.main()
