"""Compatibility tests for extra_modbus alias normalization and identity."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/"custom_components"/"ariabox"/"yaml_aliases.py"
spec=importlib.util.spec_from_file_location("yaml_aliases_under_test", MODULE)
alias=importlib.util.module_from_spec(spec)
spec.loader.exec_module(alias)


class GenericModbusAliasesTests(unittest.TestCase):
    def test_existing_id_register_unchanged(self):
        original={"id":"consumoariabox","register":"holding","address":50536}
        self.assertEqual(alias.normalize_entity_aliases(original), original)

    def test_homeassistant_style_aliases(self):
        original={"unique_id":"consumoariabox","input_type":"holding","address":50536}
        self.assertEqual(alias.normalize_entity_aliases(original),
                         {"id":"consumoariabox","register":"holding","address":50536})
        self.assertNotIn("id",original)
        self.assertNotIn("register",original)

    def test_same_value_combined_is_ok(self):
        result=alias.normalize_entity_aliases({
            "id":"consumoariabox","unique_id":"consumoariabox",
            "register":"input","input_type":"input",
        })
        self.assertEqual(result,{"id":"consumoariabox","register":"input"})

    def test_conflicting_id_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting.*id.*unique_id"):
            alias.normalize_entity_aliases({"id":"first","unique_id":"second"})

    def test_conflicting_register_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting.*register.*input_type"):
            alias.normalize_entity_aliases({"register":"holding","input_type":"input"})

    def test_none_id_is_not_fabricated(self):
        self.assertEqual(alias.normalize_entity_aliases({"name":"test"}),{"name":"test"})

    def test_identity_generation_is_unchanged(self):
        code=(MODULE.parent/"extra_modbus.py").read_text(encoding="utf-8")
        self.assertIn('f"extra_{host}_{port}_{kind}_{definition[\'id\']}"',code)
        self.assertIn('f"{kind}:{definition[\'id\']}"',code)

    def test_aliases_apply_to_all_three_yaml_entity_types(self):
        code=(MODULE.parent/"yaml_config.py").read_text(encoding="utf-8")
        for marker in ("SENSOR_SCHEMA = vol.All(", "BINARY_SENSOR_SCHEMA = vol.All(",
                       "SWITCH_SCHEMA = vol.All("):
            self.assertIn(marker,code)
        self.assertEqual(code.count("    normalize_entity_aliases,"),3)


if __name__=="__main__":
    unittest.main()
