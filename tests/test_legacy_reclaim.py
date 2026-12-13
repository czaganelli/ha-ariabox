"""Test guarded reclaim of original Legacy YAML IDs without a HA dependency."""
import importlib.util
import pathlib
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE_PATH = ROOT / "custom_components" / "ariabox"


def load_names():
    spec = importlib.util.spec_from_file_location(
        "legacy_naming_under_test", PACKAGE_PATH / "legacy_names.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReclaimSafetyTests(unittest.TestCase):
    def setUp(self):
        self.names = load_names()
        self.entity = SimpleNamespace(
            platform="modbus", config_entry_id=None, disabled_by=None
        )

    def test_old_yaml_registry_without_state_can_be_reclaimed(self):
        self.assertTrue(
            self.names.can_reclaim_orphan_modbus(self.entity, None, True)
        )

    def test_never_reclaim_while_home_assistant_starting(self):
        self.assertFalse(
            self.names.can_reclaim_orphan_modbus(self.entity, None, False)
        )

    def test_never_reclaim_if_state_exists_even_unavailable(self):
        for state in ("on", "unavailable", "unknown"):
            with self.subTest(state=state):
                self.assertFalse(
                    self.names.can_reclaim_orphan_modbus(
                        self.entity, SimpleNamespace(state=state), True
                    )
                )

    def test_never_reclaim_another_integration(self):
        for platform in ("template", "ariabox", "mqtt"):
            with self.subTest(platform=platform):
                self.assertFalse(
                    self.names.can_reclaim_orphan_modbus(
                        SimpleNamespace(
                            platform=platform, config_entry_id=None, disabled_by=None
                        ),
                        None,
                        True,
                    )
                )

    def test_never_reclaim_owned_or_disabled(self):
        for config_entry_id, disabled_by in (
            ("other-entry", None),
            (None, "user"),
            ("other-entry", "integration"),
        ):
            with self.subTest(owner=config_entry_id, disabled_by=disabled_by):
                self.assertFalse(
                    self.names.can_reclaim_orphan_modbus(
                        SimpleNamespace(
                            platform="modbus",
                            config_entry_id=config_entry_id,
                            disabled_by=disabled_by,
                        ),
                        None,
                        True,
                    )
                )

    def test_never_reclaim_unknown_registry_record(self):
        self.assertFalse(
            self.names.can_reclaim_orphan_modbus(None, None, True)
        )

    def test_original_id_format(self):
        self.assertEqual(
            self.names.legacy_target_id(
                "sensor", "ariabox_09", "legacy_energy"
            ),
            "sensor.consumo_ariabox_09",
        )


if __name__ == "__main__":
    unittest.main()
