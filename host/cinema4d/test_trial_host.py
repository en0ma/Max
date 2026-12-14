"""Test host launch diagnostics without a Maxon installation or credentials."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d.trial_lab import run_host,console_categories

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

if __name__=="__main__": unittest.main()
