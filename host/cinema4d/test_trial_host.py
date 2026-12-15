"""Test host launch diagnostics without a Maxon installation or credentials."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d.trial_lab import run_host,console_categories,startup_phrases,startup_snapshot

class TrialHostDiagnosticsTests(unittest.TestCase):
    def run_fixture(self,side_effect):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            report=root/"host.json"
            with patch("host.cinema4d.trial_lab.subprocess.run",side_effect=side_effect) as launch:
                result=run_host(root/"c4dpy.exe","fixture.py",{},report)
            self.assertFalse(report.exists())
            args,kwargs=launch.call_args
            self.assertIn("-g_licenseModel",args[0])
            self.assertIn("LICENSEMODEL::MAXONAPP",args[0])
            self.assertEqual(kwargs["stdin"],subprocess.DEVNULL)
            self.assertEqual(kwargs["timeout"],180)
            return result
    def test_success(self):
        def fake(*args,**kw):
            Path(kw["env"]["OMNIBRIDGE_REPORT"]).write_text('{"cube_roundtrip":true}',encoding="utf-8")
            return subprocess.CompletedProcess(args,0,b"fixture",b"")
        ok,data,raw,d=self.run_fixture(fake)
        self.assertTrue(ok)
        self.assertTrue(data["cube_roundtrip"])
        self.assertEqual(d["status"],"exited")
        self.assertTrue(d["report_present"])
    def test_timeout(self):
        def fake(*args,**kw):
            raise subprocess.TimeoutExpired(args,180,output=b"Enter the license method: private output")
        ok,data,raw,d=self.run_fixture(fake)
        self.assertFalse(ok)
        self.assertEqual(d["status"],"timed_out")
        self.assertTrue(d["license_prompt"])
        self.assertNotIn("private output",json.dumps(d))
    def test_launch_error(self):
        ok,data,raw,d=self.run_fixture(OSError("private path"))
        self.assertFalse(ok)
        self.assertEqual(d["status"],"launch_failed")
        self.assertNotIn("private path",json.dumps(d))
    def test_bad_report(self):
        def fake(*args,**kw):
            Path(kw["env"]["OMNIBRIDGE_REPORT"]).write_text("invalid",encoding="utf-8")
            return subprocess.CompletedProcess(args,0,b"",b"")
        ok,data,raw,d=self.run_fixture(fake)
        self.assertFalse(ok)
        self.assertEqual(d["status"],"invalid_report")
    def test_categories(self):
        d=console_categories(b"No license. Failed to load plugin. Traceback (most recent call last)")
        self.assertTrue(d["license_error"])
        self.assertTrue(d["plugin_error"])
        self.assertTrue(d["python_traceback"])
        self.assertFalse(d["license_prompt"])

    def test_vendor_log_categories_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            paths=[]
            def fake(args,**kw):
                log=Path(next(x.split("=",1)[1] for x in args if x.startswith("g_logfile=")))
                paths.append(log)
                log.write_bytes(b"x"*131072+b"No license. private fixture token")
                raise subprocess.TimeoutExpired(args,180,output=b"OmniBridge: script entered")
            with patch("host.cinema4d.trial_lab.subprocess.run",side_effect=fake):
                ok,data,raw,d=run_host(root/"c4dpy.exe","fixture.py",{"OMNI_CAPTURE_STARTUP_LOG":"true"},root/"host.json")
            self.assertFalse(ok)
            self.assertTrue(d["script_entered"])
            self.assertFalse(d["c4d_imported"])
            self.assertTrue(d["vendor_log_present"])
            self.assertTrue(d["vendor_log_tail_only"])
            self.assertTrue(d["vendor_log_categories"]["license_error"])
            self.assertNotIn("private fixture token",json.dumps(d))
            self.assertFalse(paths[0].parent.exists())

    def test_allowlisted_startup_messages(self):
        raw=b"License error: no license. Another device. private fixture value"
        messages=startup_phrases(raw)
        self.assertIn("no license",messages)
        self.assertIn("another device",messages)
        self.assertNotIn("private fixture value",json.dumps(messages))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"startup.log"
            path.write_bytes(raw)
            self.assertEqual(startup_snapshot(path),{"bytes":len(raw),"messages":messages})

if __name__=="__main__": unittest.main()
