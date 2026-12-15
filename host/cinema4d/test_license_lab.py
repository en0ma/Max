"""Exercise the actual licensing orchestration with a fake MX1.
No real credentials, subprocesses, activation, or network requests."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d import license_lab as lab

LICENSE="net.maxon.license.app.bundle_maxonone-release~commercial"
class LicenseLifecycleTests(unittest.TestCase):
    def simulate(self,mode="check",confirm="false",selected=LICENSE,listed=LICENSE,
                 fail=None,host_result=True,credentials=True):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            mx1=root/"mx1.exe"; mx1.touch()
            c4d=root/"c4dpy.exe"; c4d.touch()
            env={"RUNNER_TEMP":d,"OMNI_LICENSE_MODE":mode,"OMNI_LICENSE_ID":selected,
                 "OMNI_CONFIRM_AVAILABLE":confirm,"OMNI_C4DPY":str(c4d)}
            if credentials:
                env.update(MAXON_EMAIL="fixture@example.invalid",MAXON_PASSWORD="fixture-password")
            commands=[]
            def fake(args,child_env,timeout=90):
                self.assertNotIn("MAXON_PASSWORD",child_env)
                self.assertNotIn("MAXON_EMAIL",child_env)
                op=tuple(args[1:3]) if args[0]==str(mx1) else ("host","smoke")
                commands.append(op)
                if op==fail: return False,b"private fixture output"
                if op==("license","list"): return True,listed.encode()
                if op==("host","smoke") and host_result:
                    Path(child_env["OMNIBRIDGE_REPORT"]).write_text(
                        json.dumps({"evidence":"live_headless_host","cube_roundtrip":True,"version":2027000}))
                return True,b"private fixture output"
            def fake_host(exe,script,child_env,report_path):
                self.assertNotIn("MAXON_PASSWORD",child_env)
                self.assertNotIn("MAXON_EMAIL",child_env)
                commands.append(("host","smoke"))
                ok=fail!=("host","smoke")
                data={"evidence":"live_headless_host","cube_roundtrip":True,"version":2027000} if ok and host_result else {}
                return ok,data,b"private fixture output",{"status":"exited","report_present":bool(data)}
            old=Path.cwd()
            try:
                os.chdir(root)
                output=io.StringIO()
                with patch.dict(os.environ,env,clear=True),patch.object(lab,"MX1",mx1),patch.object(lab,"call",side_effect=fake),patch.object(lab,"run_runtime",return_value={"runtime_verified":host_result,"config_restored":True}),patch("host.cinema4d.trial_lab.run_host",side_effect=fake_host),contextlib.redirect_stdout(output):
                    code=lab.main()
                report=json.loads((root/"maxon-license-summary.json").read_text())
                self.assertEqual(json.loads(output.getvalue()),report)
                self.assertNotIn("fixture-password",output.getvalue())
                self.assertNotIn("fixture@example.invalid",output.getvalue())
                self.assertNotIn("private fixture output",output.getvalue())
                return code,report,commands
            finally:
                os.chdir(old)
    def test_check_only(self):
        code,r,c=self.simulate()
        self.assertEqual(code,0)
        self.assertTrue(r["commercial_identifier_listed"])
        self.assertEqual(c,[("user","login"),("license","list"),("user","logout")])
    def test_no_entitlement(self):
        code,r,c=self.simulate(listed="")
        self.assertEqual(code,0)
        self.assertFalse(r["commercial_identifier_listed"])
        self.assertNotIn(("license","assign"),c)
    def test_trial_rejected(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true",selected=LICENSE.replace("commercial","trial"))
        self.assertEqual(code,1)
        self.assertEqual(c,[])
    def test_confirmation_required(self):
        code,r,c=self.simulate(mode="commercial_smoke")
        self.assertEqual(code,1)
        self.assertEqual(c,[])
    def test_missing_credentials(self):
        code,r,c=self.simulate(credentials=False)
        self.assertEqual(code,1)
        self.assertEqual(c,[])
    def test_success_and_cleanup_order(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true")
        self.assertEqual(code,0)
        self.assertTrue(r["host_smoke_ok"])
        self.assertEqual(c,[("user","login"),("license","list"),("license","assign"),("host","smoke"),("license","release"),("user","logout")])
    def test_login_failure(self):
        code,r,c=self.simulate(fail=("user","login"))
        self.assertEqual(code,1)
        self.assertEqual(c,[("user","login"),("user","logout")])
    def test_list_failure(self):
        code,r,c=self.simulate(fail=("license","list"))
        self.assertEqual(code,1)
        self.assertEqual(c[-1],("user","logout"))
        self.assertNotIn(("license","assign"),c)
    def test_assignment_failure(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true",fail=("license","assign"))
        self.assertEqual(code,1)
        self.assertEqual(c[-1],("user","logout"))
        self.assertTrue(r["assignment_state_uncertain"])
        self.assertNotIn(("license","release"),c)
        self.assertNotIn(("host","smoke"),c)
    def test_host_failure(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true",fail=("host","smoke"))
        self.assertEqual(code,1)
        self.assertEqual(c[-2:],[("license","release"),("user","logout")])
    def test_missing_host_report(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true",host_result=False)
        self.assertEqual(code,1)
        self.assertEqual(c[-2:],[("license","release"),("user","logout")])
    def test_release_failure(self):
        code,r,c=self.simulate(mode="commercial_smoke",confirm="true",fail=("license","release"))
        self.assertEqual(code,1)
        self.assertFalse(r["release_ok"])
        self.assertEqual(c[-1],("user","logout"))
    def test_logout_failure(self):
        code,r,c=self.simulate(fail=("user","logout"))
        self.assertEqual(code,1)
        self.assertFalse(r["logout_ok"])
    def test_exact_match(self):
        self.assertFalse(lab.listed_license((LICENSE+"-other").encode(),LICENSE))
        self.assertFalse(lab.listed_license(("prefix."+LICENSE).encode(),LICENSE))
        self.assertTrue(lab.listed_license(('["'+LICENSE+'"]').encode(),LICENSE))
    def test_runtime_requires_assignment_and_real_runtime_evidence(self):
        code,r,c=self.simulate(mode="commercial_runtime",confirm="true")
        self.assertEqual(code,0)
        self.assertTrue(r["runtime_verified"])
        self.assertEqual(c,[( "user","login"),("license","list"),("service","info"),("license","assign"),("license","release"),("user","logout")])
        code,r,c=self.simulate(mode="commercial_runtime",confirm="true",host_result=False)
        self.assertEqual(code,1)
        self.assertFalse(r["runtime_verified"])
        self.assertEqual(c[-2:],[("license","release"),("user","logout")])
    def test_runtime_proof_requires_matching_nonce_and_scene(self):
        with tempfile.TemporaryDirectory() as d:
            scene=Path(d)/"proof.c4d"
            data={"evidence":"live_cinema4d_runtime","nonce":"challenge","version":2027000,
                  "pid":123,"cube_roundtrip":True,"scene_saved":True}
            self.assertFalse(lab.runtime_evidence_valid(True,data,"challenge",scene))
            scene.write_bytes(b"fixture")
            self.assertTrue(lab.runtime_evidence_valid(True,data,"challenge",scene))
            self.assertFalse(lab.runtime_evidence_valid(True,data,"wrong",scene))
            self.assertFalse(lab.runtime_evidence_valid(False,data,"challenge",scene))
            self.assertFalse(lab.runtime_evidence_valid(True,{**data,"version":True},"challenge",scene))
    def test_runtime_rejects_trial_or_unrelated_product(self):
        for selected in (LICENSE.replace("commercial","trial"),"net.maxon.license.app.zbrush~commercial"):
            code,r,c=self.simulate(mode="commercial_runtime",confirm="true",selected=selected)
            self.assertEqual(code,1)
            self.assertEqual(c,[])
if __name__=="__main__": unittest.main()
