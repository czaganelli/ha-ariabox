"""Defrost timestamps are created only on an observed start edge."""
import importlib.util
from pathlib import Path
import unittest
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"custom_components"/"ariabox"/"defrost_tracking.py"
spec=importlib.util.spec_from_file_location("defrost_tracking_test",P)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class DefrostTests(unittest.TestCase):
    def setUp(self):
        self.first=datetime(2026,12,16,6,30,tzinfo=timezone.utc)
        self.next=datetime(2026,12,16,7,30,tzinfo=timezone.utc)

    def test_idle_without_history(self):
        self.assertEqual(m.observe_defrost(None,0,None,self.first),(False,None,False))

    def test_first_start(self):
        self.assertEqual(m.observe_defrost(False,1,None,self.first),(True,self.first,True))

    def test_restart_does_not_replace_restored_date(self):
        self.assertEqual(m.observe_defrost(None,1,self.first,self.next),(True,self.first,False))

    def test_running_does_not_replace_date(self):
        self.assertEqual(m.observe_defrost(True,1,self.first,self.next),(True,self.first,False))

    def test_new_start_after_stop(self):
        self.assertEqual(m.observe_defrost(False,1,self.first,self.next),(True,self.next,True))

    def test_unavailable_register_does_not_change_state(self):
        self.assertEqual(m.observe_defrost(True,999,self.first,self.next),(True,self.first,False))
