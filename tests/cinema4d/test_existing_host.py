import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from host.cinema4d.existing_host import assess, run_native_app, preflight_native
from capability_registry.scene_catalog import build, contracts

def fixture_catalog(path):
    labels=[{"kind":"function_declarator","label":s} for r in contracts() for s in r["native_symbols"]]
    reflection={"IsPure","GetMembers","Invoke"}
    manifest=build([{"header":"cinema.framework/fixture.h","symbols":[s for s in labels if s["label"] not in reflection]},
                    {"header":"core.framework/source/maxon/reflectionbase.h","symbols":[s for s in labels if s["label"] in reflection]}],"a"*64)
    path.write_text(json.dumps(manifest),encoding="utf-8")
    return manifest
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
    def test_native_app_requires_fresh_report_and_restores_config(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            exe=root/"c4dpy.exe"; exe.touch()
            module=root/"plugins"; module.mkdir()
            (module/"omnibridge_probe.xdl64").touch()
            resource=root/"resource"; resource.mkdir()
            config=resource/"config.txt"; config.write_bytes(b"original=true")
            env={"OMNI_MODULE_PATH":str(module),"OMNI_PLUGIN_ID":"1000001","MAXON_PASSWORD":"fixture"}
            catalog=root/"catalog.json"; fixture_catalog(catalog)
            env["OMNI_SCENE_CATALOG"]=str(catalog)
            for matches,receipt,harness,process_ok in ((True,True,0,True),(False,True,0,True),(True,False,0,True),(True,True,1,True),(True,True,None,True),(True,True,0,False)):
                def fake(exe,script,child,path,**kwargs):
                    self.assertNotIn("MAXON_PASSWORD",child)
                    self.assertEqual(Path(child["g_additionalModulePath"]),module.resolve())
                    self.assertIn(b"LICENSEMODEL::MAXONAPP",config.read_bytes())
                    self.assertTrue(kwargs["existing_license"])
                    self.assertEqual(kwargs["timeout"],45)
                    data={"evidence":"single_process_native_integration","baseline_verified":True,
                          "plugin_found":True,"command_returned":False,"native_completion_verified":receipt,"harness_result":harness,"host_version":2027101,
                          "pid":42,"nonce":child["OMNI_NATIVE_NONCE"] if matches else "stale"}
                    return process_ok,data,("\n".join(MARKERS)+"\nOmniBridge: native challenge completion passed").encode(),{"status":"exited","return_code":0 if process_ok else 1}
                with patch("host.cinema4d.existing_host.run_host",side_effect=fake):
                    r=run_native_app(exe,env,45,2027101)
                self.assertEqual(r["native_sync_smoke_verified"],matches and receipt and harness==0 and process_ok)
                self.assertTrue(r["config_restored"])
                self.assertEqual(config.read_bytes(),b"original=true")
    def test_native_preflight_requires_valid_catalog(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"omnibridge_probe.xdl64").touch()
            env={"OMNI_MODULE_PATH":str(root),"OMNI_PLUGIN_ID":"1000001"}
            with self.assertRaises(ValueError): preflight_native(env)
            p=root/"catalog.json"; env["OMNI_SCENE_CATALOG"]=str(p)
            with self.assertRaises(OSError): preflight_native(env)
            p.write_text("null")
            with self.assertRaises(ValueError): preflight_native(env)
            m=fixture_catalog(p)
            self.assertEqual(preflight_native(env),root.resolve())
            archive=root/"sdk.zip"; archive.write_bytes(b"wrong")
            with self.assertRaises(ValueError): preflight_native({**env,"C4D_SDK_ARCHIVE":str(archive)})
            m["capabilities"][0]["opcode"]=99
            p.write_text(json.dumps(m))
            with self.assertRaises(ValueError): preflight_native(env)
    def test_headless_mailbox_marker_is_independent_of_gui_event(self):
        data={"evidence":"single_process_native_integration","baseline_verified":True,
              "plugin_found":True,"nonce":"a"*32,"native_completion_verified":True,"harness_result":0}
        native=("\n".join(MARKERS)+"\nOmniBridge: native challenge completion passed").encode()
        mailbox=b"\nOmniBridge: headless worker owner mailbox roundtrip passed"
        for ok,raw,expected in ((True,native+mailbox,True),(True,native,False),
                                (False,native+mailbox,False),
                                (True,native+mailbox+b"\nOmniBridge: headless worker owner mailbox roundtrip failed",False)):
            result=assess(ok,data,raw,{"status":"exited"})
            self.assertEqual(result["headless_mailbox_roundtrip_verified"],expected)
            self.assertFalse(result["mailbox_event_verified"])
    def test_rpc_evidence_requires_two_native_batches_and_distinct_client(self):
        data={"evidence":"single_process_native_integration","baseline_verified":True,
              "plugin_found":True,"nonce":"a"*32,"native_completion_verified":True,"harness_result":0,"pid":9,
              "rpc_result":{"verified":True,"auth_rejected":True,"batches":2,"client_pid":10}}
        raw=("".join(MARKERS)+"OmniBridge: native challenge completion passed").encode()
        marker=b"OmniBridge: external RPC native mailbox batch completed"
        self.assertTrue(assess(True,data,raw+marker*2,{})["external_rpc_verified"])
        self.assertFalse(assess(True,data,raw+marker,{})["external_rpc_verified"])
        self.assertFalse(assess(False,data,raw+marker*2,{})["external_rpc_verified"])
        self.assertFalse(assess(True,{**data,"rpc_result":{**data["rpc_result"],"client_pid":9}},raw+marker*2,{})["external_rpc_verified"])
        self.assertFalse(assess(True,{**data,"rpc_result":{**data["rpc_result"],"auth_rejected":False}},raw+marker*2,{})["external_rpc_verified"])
    def test_mcp_requires_separate_verified_exchange_and_four_native_batches(self):
        data={"evidence":"single_process_native_integration","baseline_verified":True,
              "plugin_found":True,"nonce":"a"*32,"native_completion_verified":True,"harness_result":0,"pid":9,
              "rpc_result":{"verified":True,"auth_rejected":True,"batches":2,"client_pid":10},
              "mcp_result":{"verified":True,"auth_rejected":True,"batches":2,"client_pid":11}}
        raw=("".join(MARKERS)+"OmniBridge: native challenge completion passed").encode()
        marker=b"OmniBridge: external RPC native mailbox batch completed"
        self.assertTrue(assess(True,data,raw+marker*4,{})["mcp_roundtrip_verified"])
        self.assertFalse(assess(True,data,raw+marker*3,{})["mcp_roundtrip_verified"])
        for change in ({"verified":False},{"client_pid":10},{"auth_rejected":False},{"batches":1}):
            altered={**data,"mcp_result":{**data["mcp_result"],**change}}
            self.assertFalse(assess(True,altered,raw+marker*4,{})["mcp_roundtrip_verified"])
    def test_city_requires_distinct_mcp_client_and_native_save_markers(self):
        data={"evidence":"single_process_native_integration","baseline_verified":True,
              "plugin_found":True,"nonce":"a"*32,"native_completion_verified":True,"harness_result":0,"pid":9,
              "rpc_result":{"verified":True,"auth_rejected":True,"batches":2,"client_pid":10},
              "mcp_result":{"verified":True,"auth_rejected":True,"batches":2,"client_pid":11},
              "city_result":{"verified":True,"auth_rejected":True,"batches":1,"client_pid":12}}
        raw=("".join(MARKERS)+"OmniBridge: native challenge completion passed").encode()+b"OmniBridge: external RPC native mailbox batch completed"*4
        native=b"OmniBridge: native city generated and verified"
        saved=b"OmniBridge: city scene saved and reopened"
        self.assertTrue(assess(True,data,raw+native+saved,{})["city_mcp_verified"])
        self.assertFalse(assess(True,data,raw+native,{})["city_mcp_verified"])
        self.assertFalse(assess(True,{**data,"city_result":{**data["city_result"],"client_pid":11}},raw+native+saved,{})["city_mcp_verified"])
if __name__=="__main__": unittest.main()
