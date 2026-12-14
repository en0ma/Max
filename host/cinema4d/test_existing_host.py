import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d.existing_host import assess
from host.cinema4d.trial_lab import MARKERS, run_host

class ExistingHostTests(unittest.TestCase):
    def test_no_license_override(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def fake(args,**kw):
                self.assertEqual(args[:2],[str(root/"c4dpy.exe"),str(Path("fixture.py").resolve())])
                self.assertFalse(any("license" in x.lower() for x in args[2:]))
                self.assertNotIn("MAXON_EMAIL",kw["env"])
                self.assertNotIn("MAXON_PASSWORD",kw["env"])
                return subprocess.CompletedProcess(args,0,b"",b"")
            with patch("host.cinema4d.trial_lab.subprocess.run",side_effect=fake):
                ok,_,_,diag=run_host(root/"c4dpy.exe","fixture.py",{"MAXON_EMAIL":"fixture","MAXON_PASSWORD":"fixture"},root/"out.json",existing_license=True)
            self.assertTrue(ok)
            self.assertEqual(diag["argument_form"],"existing_license")
    def test_credentials_conflict_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch("host.cinema4d.trial_lab.subprocess.run") as launch:
                ok,_,_,_=run_host(root/"c4dpy.exe","fixture.py",{},root/"out.json",existing_license=True,account=("fixture","fixture"))
            self.assertFalse(ok)
            launch.assert_not_called()
    def test_evidence_requires_baseline_and_markers(self):
        data={"evidence":"single_process_native_integration","baseline_verified":True,
              "plugin_found":True,"command_returned":True}
        raw="\n".join(MARKERS).encode()
        for ok,d,console,expected in [
            (True,data,raw,True),
            (False,data,raw,False),
            (True,{**data,"baseline_verified":False},raw,False),
            (True,data,b"",False),
            (True,{**data,"evidence":"fixture"},raw,False),
        ]:
            r=assess(ok,d,console,{"status":"exited"})
            self.assertEqual(r["native_sync_smoke_verified"],expected)
            self.assertFalse(r["mailbox_event_verified"])
        r=assess(True,data,raw+b"\nOmniBridge: worker-to-main-thread mailbox probe passed",{})
        self.assertTrue(r["mailbox_event_verified"])
if __name__=="__main__": unittest.main()
