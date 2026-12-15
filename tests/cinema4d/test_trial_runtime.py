import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d import trial_runtime as lab
from host.cinema4d.trial_lab import TRIAL_IDS

class TrialRuntimeTests(unittest.TestCase):
    def simulate(self,existing=True,start=False,fail=None,host_ok=True,native=False,native_ok=True,build_ok=True):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); exe=root/"c4dpy.exe"; mx=root/"mx1.exe"
            exe.touch(); mx.touch()
            env={"MAXON_EMAIL":"fixture@example.invalid","MAXON_PASSWORD":"fixture",
                 "OMNI_C4DPY":str(exe),"OMNI_CONFIRM_TRIAL":"true",
                 "OMNI_START_TRIAL":str(start).lower()}
            env["OMNI_RUN_TRIAL_NATIVE"]=str(native).lower()
            commands=[]
            active=existing
            def call(args,child,timeout=90):
                nonlocal active
                self.assertNotIn("MAXON_PASSWORD",child)
                op=tuple(args[1:]); op=op[:2] if op[:1]==("user",) or op[:2]==("license","release") else op
                commands.append(op)
                if op==fail: return False,b""
                if op==("license","trial","start"): active=True
                return True,TRIAL_IDS[0].encode() if active and op==("license","list") else b""
            def fake_native(*args):
                commands.append(("host","native"))
                return {"native_sync_smoke_verified":native_ok,"mailbox_event_verified":False,"config_restored":True}
            old=Path.cwd()
            try:
                os.chdir(root)
                with patch.dict(os.environ,env,clear=True),patch.object(lab,"MX1",mx),patch.object(lab,"call",side_effect=call),patch.object(lab,"preflight_native",side_effect=None if build_ok else ValueError("missing build")),patch.object(lab,"run_native_app",side_effect=fake_native),patch.object(lab,"run_runtime",return_value={"runtime_verified":host_ok,"config_restored":True,"host_version":2027101}) as runtime,contextlib.redirect_stdout(io.StringIO()):
                    code=lab.main()
                report=json.loads((root/"maxon-trial-runtime-summary.json").read_text())
                return code,report,commands,runtime.call_count
            finally: os.chdir(old)
    def test_existing_trial_normal_launch_no_assignment_or_release(self):
        code,r,c,n=self.simulate()
        self.assertEqual(code,0)
        self.assertTrue(r["runtime_verified"])
        self.assertEqual(n,1)
        self.assertFalse(any(x[:2] in (("license","assign"),("license","release")) for x in c))
        self.assertNotIn(("license","trial","start"),c)
    def test_existing_trial_not_restarted(self):
        code,r,c,n=self.simulate(start=True)
        self.assertEqual(code,1)
        self.assertEqual(n,0)
        self.assertNotIn(("license","trial","start"),c)
    def test_first_activation_explicit_only(self):
        code,r,c,n=self.simulate(existing=False,start=True)
        self.assertEqual(code,0)
        self.assertEqual(c.count(("license","trial","start")),1)
        self.assertEqual(n,1)
        code,r,c,n=self.simulate(existing=False)
        self.assertEqual(code,1)
        self.assertEqual(n,0)
        self.assertNotIn(("license","trial","start"),c)
    def test_new_trial_cleanup_release_before_logout(self):
        code,r,c,n=self.simulate(existing=False,start=True)
        self.assertEqual(code,0)
        self.assertTrue(r["release_attempted"])
        self.assertTrue(r["release_command_ok"])
        self.assertTrue(r["post_release_trial_identifier_listed"])
        self.assertFalse(r["release_verified"])
        self.assertEqual(c[-4:],[("license","release"),("user","refresh"),("license","list"),("user","logout")])
    def test_failed_release_still_logs_out(self):
        code,r,c,n=self.simulate(existing=False,start=True,fail=("license","release"))
        self.assertTrue(r["release_attempted"])
        self.assertFalse(r["release_command_ok"])
        self.assertFalse(r["release_verified"])
        self.assertEqual(c[-1],("user","logout"))
    def test_failed_runtime_still_attempts_local_cleanup(self):
        code,r,c,n=self.simulate(existing=False,start=True,host_ok=False)
        self.assertEqual(code,1)
        self.assertTrue(r["release_attempted"])
        self.assertEqual(c[-1],("user","logout"))
    def test_failed_activation_no_retry(self):
        code,r,c,n=self.simulate(existing=False,start=True,fail=("license","trial","start"))
        self.assertEqual(code,1)
        self.assertEqual(c.count(("license","trial","start")),1)
        self.assertEqual(n,0)
    def test_runtime_failure_not_success(self):
        code,r,c,n=self.simulate(host_ok=False)
        self.assertEqual(code,1)
        self.assertFalse(r["runtime_verified"])
        self.assertEqual(c[-1],("user","logout"))
    def test_native_requires_preflight_before_any_login(self):
        code,r,c,n=self.simulate(native=True,build_ok=False)
        self.assertEqual(code,1)
        self.assertEqual(c,[])
        self.assertEqual(n,0)
    def test_missing_real_catalog_prevents_login(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); exe=root/"c4dpy.exe"; mx=root/"mx1.exe"
            exe.touch(); mx.touch(); (root/"omnibridge_probe.xdl64").touch()
            env={"MAXON_EMAIL":"fixture@example.invalid","MAXON_PASSWORD":"fixture","OMNI_C4DPY":str(exe),"OMNI_CONFIRM_TRIAL":"true","OMNI_RUN_TRIAL_NATIVE":"true","OMNI_MODULE_PATH":str(root),"OMNI_PLUGIN_ID":"1000001"}
            old=Path.cwd()
            try:
                os.chdir(root)
                with patch.dict(os.environ,env,clear=True),patch.object(lab,"MX1",mx),patch.object(lab,"call") as call,patch.object(lab,"run_runtime") as runtime,contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(lab.main(),1)
                call.assert_not_called()
                runtime.assert_not_called()
                report=json.loads((root/"maxon-trial-runtime-summary.json").read_text())
                self.assertEqual(report["status"],"native_build_preflight")
            finally: os.chdir(old)
    def test_native_success_before_cleanup(self):
        code,r,c,n=self.simulate(existing=False,start=True,native=True)
        self.assertEqual(code,0)
        self.assertTrue(r["native_sync_smoke_verified"])
        self.assertFalse(r["mailbox_event_verified"])
        self.assertLess(c.index(("host","native")),c.index(("license","release")))
    def test_native_failure_preserves_runtime_evidence(self):
        code,r,c,n=self.simulate(native=True,native_ok=False)
        self.assertEqual(code,1)
        self.assertTrue(r["runtime_verified"])
        self.assertFalse(r["native_sync_smoke_verified"])
    def test_stock_failure_skips_native(self):
        code,r,c,n=self.simulate(native=True,host_ok=False)
        self.assertEqual(code,1)
        self.assertFalse(r["native_attempted"])
        self.assertNotIn(("host","native"),c)
if __name__=="__main__": unittest.main()
