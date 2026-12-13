"""Static regression guards for the HA Legacy migration lifecycle.

The naming/reclaim unit tests do not import Home Assistant; these guard
critical scheduling behavior against accidental regressions.
"""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "ariabox"


class LegacyLifecycleTests(unittest.TestCase):
    def test_startup_callback_is_explicitly_a_homeassistant_callback(self):
        tree = ast.parse((PACKAGE / "__init__.py").read_text())
        cb = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
            and node.name == "reclaim_after_start"
        ]
        self.assertEqual(len(cb), 1)
        self.assertTrue(
            any(
                isinstance(dec, ast.Name) and dec.id == "callback"
                for dec in cb[0].decorator_list
            )
        )

    def test_no_first_pass_migration_before_platform_setup(self):
        tree = ast.parse((PACKAGE / "__init__.py").read_text())
        setup = next(
            node
            for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "async_setup_entry"
        )
        migration_calls = [
            node
            for node in ast.walk(setup)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "migrate_legacy_entities"
        ]
        self.assertEqual(len(migration_calls), 1)
        self.assertTrue(
            any(
                kw.arg == "reclaim_orphans"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value is True
                for kw in migration_calls[0].keywords
            )
        )

    def test_startup_uses_corestate_running_not_is_running(self):
        source = (PACKAGE / "__init__.py").read_text()
        self.assertIn("hass.state is CoreState.running", source)
        self.assertNotIn("hass.is_running", source)
        migration = (PACKAGE / "legacy_migration.py").read_text()
        self.assertIn(
            "reclaim_orphans and hass.state is CoreState.running",
            migration,
        )
        self.assertNotIn("reclaim_orphans and hass.is_running", migration)

    def test_never_touch_recorder_in_migration(self):
        migration = (PACKAGE / "legacy_migration.py").read_text()
        self.assertNotIn("recorder.async", migration)
        self.assertNotIn("statistics.", migration)


if __name__ == "__main__":
    unittest.main()
