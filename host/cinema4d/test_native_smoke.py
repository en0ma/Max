"""License-free tests for the native Python wrapper; no real C4D execution."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock,patch

class NativeSmokeTests(unittest.TestCase):
    def run_probe(self,command_result=True,error=None):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"native.json"
            c4d=types.SimpleNamespace(
                GetC4DVersion=lambda:2027101,PLUGINTYPE_COMMAND=1,Ocube=2,
                plugins=types.SimpleNamespace(FindPlugin=Mock(return_value=types.SimpleNamespace(GetName=lambda:"OmniBridge Native Probe"))),
                documents=types.SimpleNamespace(BaseDocument=Mock(return_value=Mock()),
                    InsertBaseDocument=Mock(),SetActiveDocument=Mock(side_effect=RuntimeError("invalid old document")),
                    KillDocument=Mock(side_effect=RuntimeError("disposal failed"))),
                BaseObject=Mock(return_value=object()),
                CallCommand=Mock(return_value=command_result,side_effect=error))
            with patch.dict(sys.modules,{"c4d":c4d}),patch.dict(os.environ,{"OMNIBRIDGE_REPORT":str(dest),"OMNI_PLUGIN_ID":"1000001"}):
                code=runpy.run_path(str(Path(__file__).with_name("native_smoke.py")))["main"]()
            c4d.documents.SetActiveDocument.assert_not_called()
            c4d.documents.KillDocument.assert_not_called()
            return code,json.loads(dest.read_text(encoding="utf-8"))
    def test_success_without_invalid_restore(self):
        code,r=self.run_probe()
        self.assertEqual(code,0)
        self.assertTrue(r["plugin_found"])
        self.assertTrue(r["command_returned"])
        self.assertEqual(r["stage"],"command_complete")
    def test_command_failure_is_not_success(self):
        code,r=self.run_probe(command_result=False)
        self.assertEqual(code,1)
        self.assertTrue(r["plugin_found"])
        self.assertFalse(r["command_returned"])
    def test_exception_preserves_stage_and_partial_evidence(self):
        code,r=self.run_probe(error=RuntimeError("private fixture message"))
        self.assertEqual(code,1)
        self.assertTrue(r["plugin_found"])
        self.assertFalse(r["command_returned"])
        self.assertEqual(r["stage"],"command_dispatch")
        self.assertEqual(r["error_type"],"RuntimeError")
        self.assertNotIn("private fixture message",str(r))
if __name__=="__main__": unittest.main()
