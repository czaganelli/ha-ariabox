"""Regression tests for the safe reclamation of restored YAML Modbus ghosts."""
import importlib.util
import pathlib
import unittest
from types import SimpleNamespace


ROOT = pathlib.Path(__file__).resolve().parents[1]
MODULE = ROOT / "custom_components" / "ariabox" / "legacy_names.py"
spec = importlib.util.spec_from_file_location("legacy_names_check", MODULE)
names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(names)


class OrphanMigrationTests(unittest.TestCase):
    def setUp(self):
        self.orphan = SimpleNamespace(
            platform="modbus", config_entry_id=None, disabled_by=None,
        )

    def test_idle_ghost_can_be_reclaimed(self):
        ghost = SimpleNamespace(
            state="unavailable", attributes={"restored": True}
        )
        self.assertTrue(names.can_reclaim_orphan_modbus(self.orphan, ghost, True))
        self.assertTrue(names.can_reclaim_orphan_modbus(self.orphan, None, True))

    def test_unavailable_but_not_restored_is_protected(self):
        for state in ("unknown", "unavailable", "on", "off"):
            with self.subTest(state=state):
                s = SimpleNamespace(state=state, attributes={})
                self.assertFalse(names.can_reclaim_orphan_modbus(self.orphan, s, True))

    def test_ordinary_available_state_is_protected_even_with_restored_marker(self):
        s = SimpleNamespace(state="on", attributes={"restored": True})
        self.assertFalse(names.can_reclaim_orphan_modbus(self.orphan, s, True))

    def test_active_platform_is_always_protected(self):
        ghost = SimpleNamespace(
            state="unavailable", attributes={"restored": True}
        )
        self.assertFalse(
            names.can_reclaim_orphan_modbus(
                self.orphan, ghost, True, active_platform=True
            )
        )
        self.assertFalse(
            names.can_reclaim_orphan_modbus(
                self.orphan, None, True, active_platform=True
            )
        )

    def test_disabled_owned_and_unrelated_entries_are_protected(self):
        ghost = SimpleNamespace(
            state="unavailable", attributes={"restored": True}
        )
        for attrs in (
            {"platform": "template"},
            {"platform": "ariabox"},
            {"config_entry_id": "other-integration"},
            {"disabled_by": "user"},
        ):
            with self.subTest(attrs=attrs):
                row = SimpleNamespace(**{**vars(self.orphan), **attrs})
                self.assertFalse(names.can_reclaim_orphan_modbus(row, ghost, True))

    def test_never_reclaim_while_starting_or_without_a_registry_record(self):
        ghost = SimpleNamespace(
            state="unavailable", attributes={"restored": True}
        )
        self.assertFalse(names.can_reclaim_orphan_modbus(self.orphan, ghost, False))
        self.assertFalse(names.can_reclaim_orphan_modbus(None, ghost, True))

    def test_energy_still_targets_original_statistic_id(self):
        self.assertEqual(
            names.legacy_target_id("sensor", "ariabox_09", "legacy_energy"),
            "sensor.consumo_ariabox_09",
        )


if __name__ == "__main__":
    unittest.main()
