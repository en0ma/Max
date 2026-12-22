import unittest
from host.cinema4d.native_license import authorize,TRIAL_IDS,COMMERCIAL_IDS

class LicenseTest(unittest.TestCase):
    def run_case(self,mode="trial",start=False,existing=True,refused=False,runtime=True):
        calls=[]
        def invoke(args,env):
            calls.append(args[:3] if args[:2]!=["user","login"] else ["user","login"])
            if args==["license","list"]:
                value=TRIAL_IDS[0] if mode=="trial" else COMMERCIAL_IDS[0]
                return True,value.encode() if existing or ["license","trial","start"] in calls else b""
            if args==["license","trial","start"]:return not refused,b""
            return True,b""
        ok,report=authorize(mode,COMMERCIAL_IDS[0],start,("email","password"),{},lambda:runtime,invoke=invoke)
        return ok,report,calls
    def test_existing_trial_never_restarted(self):
        ok,report,calls=self.run_case()
        self.assertTrue(ok);self.assertTrue(report["runtime_verified"])
        self.assertNotIn(["license","trial","start"],calls)
        self.assertIn(["user","logout"],calls)
        self.assertFalse(any(x[:2]==["license","release"] for x in calls))
        ok,report,calls=self.run_case(start=True)
        self.assertFalse(ok);self.assertFalse(report["trial_start_attempted"])
    def test_first_activation_explicit_and_vendor_refusal(self):
        self.assertFalse(self.run_case(existing=False)[0])
        self.assertTrue(self.run_case(existing=False,start=True)[0])
        ok,report,calls=self.run_case(existing=False,start=True,refused=True)
        self.assertFalse(ok);self.assertEqual(calls.count(["license","trial","start"]),1)
        self.assertFalse(report["runtime_verified"])
    def test_commercial_cleanup_even_on_failed_runtime(self):
        ok,report,calls=self.run_case(mode="commercial",runtime=False)
        self.assertFalse(ok);self.assertTrue(report["release_ok"])
        self.assertTrue(report["logout_ok"]);self.assertFalse(report["release_verified"])
