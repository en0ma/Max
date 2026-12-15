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
    def run_probe(self,command_result=True,error=None,challenge=False,receipt=False):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"native.json"
            cube=Mock()
            name=[""]
            cube.SetName.side_effect=lambda value:name.__setitem__(0,value)
            cube.GetName.side_effect=lambda:name[0]
            def dispatch(*args):
                if error: raise error
                if receipt: name[0]+=" [native completed]"
                return command_result
            c4d=types.SimpleNamespace(
                GetC4DVersion=lambda:2027101,PLUGINTYPE_COMMAND=1,Ocube=2,
                plugins=types.SimpleNamespace(FindPlugin=Mock(return_value=types.SimpleNamespace(GetName=lambda:"OmniBridge Native Probe"))),
                documents=types.SimpleNamespace(BaseDocument=Mock(return_value=Mock()),
                    InsertBaseDocument=Mock(),SetActiveDocument=Mock(side_effect=RuntimeError("invalid old document")),
                    KillDocument=Mock(side_effect=RuntimeError("disposal failed"))),
                BaseObject=Mock(return_value=cube),
                CallCommand=Mock(side_effect=dispatch))
            with patch.dict(sys.modules,{"c4d":c4d}),patch.dict(os.environ,{"OMNIBRIDGE_REPORT":str(dest),"OMNI_PLUGIN_ID":"1000001"}):
                os.environ.pop("OMNI_NATIVE_NONCE",None)
                if challenge: os.environ["OMNI_NATIVE_NONCE"]="a"*32
                code=runpy.run_path(str(Path(__file__).resolve().parents[2] / "host" / "cinema4d" / "native_smoke.py"))["main"]()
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
    def test_void_dispatch_with_native_receipt(self):
        code,r=self.run_probe(command_result=None,challenge=True,receipt=True)
        self.assertEqual(code,0)
        self.assertFalse(r["command_returned"])
        self.assertTrue(r["native_completion_verified"])
        self.assertEqual(r["dispatcher_result_type"],"NoneType")
    def test_truthy_dispatch_without_receipt_fails(self):
        code,r=self.run_probe(command_result=True,challenge=True,receipt=False)
        self.assertEqual(code,1)
        self.assertTrue(r["command_returned"])
        self.assertFalse(r["native_completion_verified"])
class IntegrationEntryPointTests(unittest.TestCase):
    def execute_entry(self,receipt=True,child_result=0,baseline_ok=True):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"integration.json"
            real_run_path=runpy.run_path
            def child_run(path,*args,**kwargs):
                out=Path(os.environ["OMNIBRIDGE_REPORT"])
                if Path(path).name=="smoke.py":
                    out.write_text(json.dumps({"evidence":"live_headless_host","cube_roundtrip":baseline_ok,
                                               "version":2027101}),encoding="utf-8")
                    return {}
                def native():
                    out.write_text(json.dumps({"evidence":"headless_native_command_probe","plugin_found":True,
                        "command_returned":False,"native_completion_verified":receipt,
                        "stage":"completion_readback","error_type":None}),encoding="utf-8")
                    return child_result
                return {"main":native}
            env={"OMNIBRIDGE_REPORT":str(dest),"OMNI_NATIVE_NONCE":"a"*32}
            with patch.dict(os.environ,env),patch("runpy.run_path",side_effect=child_run):
                if receipt and child_result==0 and baseline_ok:
                    real_run_path(str(Path(__file__).resolve().parents[2] / "host" / "cinema4d" / "integration_smoke.py"),run_name="__main__")
                else:
                    with self.assertRaisesRegex(RuntimeError,"integration smoke failed"):
                        real_run_path(str(Path(__file__).resolve().parents[2] / "host" / "cinema4d" / "integration_smoke.py"),run_name="__main__")
            return json.loads(dest.read_text(encoding="utf-8"))
    def test_successful_entry_returns_without_system_exit(self):
        report=self.execute_entry()
        self.assertTrue(report["native_completion_verified"])
        self.assertEqual(report["harness_result"],0)
        self.assertEqual(report["harness_stage"],"native_complete")
    def test_missing_receipt_fails_even_when_child_returns_zero(self):
        report=self.execute_entry(receipt=False)
        self.assertFalse(report["native_completion_verified"])
        self.assertEqual(report["harness_result"],1)
    def test_child_failure_fails_even_with_receipt(self):
        report=self.execute_entry(child_result=1)
        self.assertTrue(report["native_completion_verified"])
        self.assertEqual(report["harness_result"],1)
    def test_baseline_failure_preserves_report(self):
        report=self.execute_entry(baseline_ok=False)
        self.assertFalse(report["baseline_verified"])
        self.assertEqual(report["harness_result"],1)
if __name__=="__main__": unittest.main()
