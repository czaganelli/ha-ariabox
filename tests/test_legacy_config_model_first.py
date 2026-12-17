"""Regression checks for the model-first Ariabox setup wizard."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"custom_components"/"ariabox"/"config_flow.py"

class LegacyConfigModelFirstTests(unittest.TestCase):
    def test_config_module_parses(self):
        ast.parse(CONFIG.read_text(encoding="utf-8"))

    def test_first_screen_asks_only_for_model(self):
        source=CONFIG.read_text(encoding="utf-8")
        self.assertIn('if user_input is None:',source)
        self.assertIn('if set(user_input)=={"model"}:',source)
        self.assertIn('step_id="user",data_schema=schema(user_input)',source)

    def test_legacy_schema_removes_compressor_field(self):
        source=CONFIG.read_text(encoding="utf-8")
        self.assertIn('if legacy:',source)
        self.assertIn('fields.pop(next(k for k in fields if k.schema=="second_compressor_mode"))',source)

    def test_legacy_explicitly_sets_no_second_compressor(self):
        self.assertIn('data["second_compressor"]=False',CONFIG.read_text(encoding="utf-8"))

if __name__=="__main__":
    unittest.main()
