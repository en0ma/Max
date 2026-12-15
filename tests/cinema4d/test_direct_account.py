import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d.direct_account import probe

class DirectAccountTests(unittest.TestCase):
    def test_direct_login_and_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            exe=root/"c4dpy.exe"
            exe.touch()
            cfg=root/"resource"/"config.txt"
            cfg.parent.mkdir()
            original=b"g_hideaccountmode=true\r\n"
            cfg.write_bytes(original)
            report=root/"report.json"
            def fake(args,**kw):
                self.assertEqual(args[1],str(Path("fixture.py").resolve()))
                self.assertEqual(args[2:],["g_licenseModel=LICENSEMODEL::MAXONACCOUNT",
                    "g_licenseUsername=fixture@example.invalid","g_licensePassword=fixture-password"])
                self.assertNotIn("MAXON_PASSWORD",kw["env"])
                self.assertNotIn("MAXON_EMAIL",kw["env"])
                self.assertIn(b"g_hideaccountmode=false",cfg.read_bytes())
                self.assertNotIn(b"fixture-password",cfg.read_bytes())
                report.write_text('{"evidence":"live_headless_host","cube_roundtrip":true}')
                return subprocess.CompletedProcess(args,0,b"fixture-password",b"")
            with patch("host.cinema4d.trial_lab.subprocess.run",side_effect=fake):
                result=probe(exe,"fixture.py",{"MAXON_EMAIL":"fixture@example.invalid","MAXON_PASSWORD":"fixture-password"},
                             ("fixture@example.invalid","fixture-password"),report)
            self.assertTrue(result["host_baseline_verified"])
            self.assertTrue(result["config_restored"])
            self.assertEqual(cfg.read_bytes(),original)
            self.assertNotIn("fixture-password",json.dumps(result))
    def test_restore_on_launch_error(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); exe=root/"c4dpy.exe"; exe.touch()
            cfg=root/"resource"/"config.txt"; cfg.parent.mkdir(); cfg.write_bytes(b"original")
            with patch("host.cinema4d.trial_lab.subprocess.run",side_effect=OSError("private")):
                result=probe(exe,"fixture.py",{},("fixture","password"),root/"report.json")
            self.assertFalse(result["host_baseline_verified"])
            self.assertEqual(cfg.read_bytes(),b"original")
            self.assertEqual(result["diagnostics"]["status"],"launch_failed")
    def test_native_evidence_requires_all_markers(self):
        from host.cinema4d.trial_lab import MARKERS
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); exe=root/"c4dpy.exe"; exe.touch()
            cfg=root/"resource"/"config.txt"; cfg.parent.mkdir(); cfg.write_bytes(b"original")
            data={"evidence":"headless_native_command_probe","plugin_found":True,"command_returned":True}
            for count in (len(MARKERS)-1,len(MARKERS)):
                raw="\n".join(MARKERS[:count]).encode()
                with patch("host.cinema4d.direct_account.run_host",return_value=(True,data,raw,{"status":"exited"})):
                    result=probe(exe,"fixture.py",{},("fixture","password"),root/"report.json",native=True)
                self.assertEqual(result["native_sync_smoke_verified"],count==len(MARKERS))
                self.assertFalse(result["mailbox_event_verified"])
                self.assertTrue(result["config_restored"])
                self.assertEqual(cfg.read_bytes(),b"original")
if __name__=="__main__": unittest.main()
