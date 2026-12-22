"""Regression checks for the one-screen Ariabox setup flow."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"custom_components"/"ariabox"/"config_flow.py"

class LegacyConfigModelFirstTests(unittest.TestCase):
    def test_config_module_parses(self):
        ast.parse(CONFIG.read_text(encoding="utf-8"))

    def test_first_screen_contains_full_configuration(self):
        source=CONFIG.read_text(encoding="utf-8")
        self.assertIn('if user_input is None:',source)
        self.assertIn('step_id="user", data_schema=schema({}, creation=True)',source)
        self.assertIn('user_input, _ = self._prepare_input(user_input, {})',source)
        self.assertNotIn('if set(user_input)=={"model"}:',source)

    def test_legacy_schema_removes_compressor_field(self):
        source=CONFIG.read_text(encoding="utf-8")
        self.assertIn('if creation or legacy:',source)
        self.assertIn('fields.pop(next(k for k in fields if k.schema=="second_compressor_mode"))',source)

    def test_legacy_explicitly_sets_no_second_compressor(self):
        self.assertIn('data["second_compressor"]=False',CONFIG.read_text(encoding="utf-8"))

if __name__=="__main__":
    unittest.main()
