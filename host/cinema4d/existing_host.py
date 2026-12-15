"""Run a prebuilt module on a dedicated already-licensed host.

No credential use, license assignment, release or logout. Leave an existing
license untouched. The caller must authorize this host and its license.
"""
import json
import hashlib
import shutil
import os
import re
import secrets
import sys
from pathlib import Path
import tempfile
from host.cinema4d.trial_lab import run_host, MARKERS
from host.cinema4d.rpc_lab import STAGES, ERROR_TYPES, BROKER_STAGES, SCENE_CALLS, SCENE_OBJECTS

def safe_error(value):
    return value if value in ("RuntimeError","TypeError","ValueError","AttributeError","ReferenceError","OSError","SystemError","MemoryError","AssertionError","NotImplementedError","FileNotFoundError","JSONDecodeError","OtherException") else None

def assess(ok,data,console,diagnostics):
    markers={str(i):m.encode() in console for i,m in enumerate(MARKERS)}
    evidence=data.get("evidence")=="single_process_native_integration"
    baseline=evidence and data.get("baseline_verified") is True
    plugin=evidence and data.get("plugin_found") is True
    command=evidence and data.get("command_returned") is True
    completion=evidence and data.get("native_completion_verified") is True and b"OmniBridge: native challenge completion passed" in console
    harness_result=data.get("harness_result")
    harness_success=type(harness_result) is int and harness_result==0
    completed=(completion and harness_success) if data.get("nonce") is not None else command
    mailbox=b"OmniBridge: worker-to-main-thread mailbox probe passed" in console
    headless_mailbox=(b"OmniBridge: headless worker owner mailbox roundtrip passed" in console
                      and b"OmniBridge: headless worker owner mailbox roundtrip failed" not in console)
    rpc=data.get("rpc_result") if isinstance(data.get("rpc_result"),dict) else {}
    rpc_pid=rpc.get("client_pid")
    rpc_verified=(ok and evidence and completed and rpc.get("verified") is True and
                  rpc.get("auth_rejected") is True and rpc.get("batches")==2 and
                  type(rpc_pid) is int and rpc_pid>0 and rpc_pid!=data.get("pid") and
                  console.count(b"OmniBridge: external RPC native mailbox batch completed")>=2)
    mcp=data.get("mcp_result") if isinstance(data.get("mcp_result"),dict) else {}
    mcp_pid=mcp.get("client_pid")
    mcp_verified=(rpc_verified and mcp.get("verified") is True and mcp.get("auth_rejected") is True and
                  mcp.get("batches")==2 and type(mcp_pid) is int and mcp_pid>0 and
                  mcp_pid not in (rpc_pid,data.get("pid")) and
                  console.count(b"OmniBridge: external RPC native mailbox batch completed")>=4)
    city=data.get("city_result") if isinstance(data.get("city_result"),dict) else {}
    city_pid=city.get("client_pid")
    city_verified=(mcp_verified and city.get("verified") is True and city.get("auth_rejected") is True and city.get("batches")==1 and
                   type(city_pid) is int and city_pid>0 and city_pid not in (data.get("pid"),rpc_pid,mcp_pid) and
                   b"OmniBridge: native city generated and verified" in console and b"OmniBridge: city scene saved and reopened" in console)
    composed=data.get("composed_result") if isinstance(data.get("composed_result"),dict) else {}
    composed_pid=composed.get("client_pid")
    composed_verified=(city_verified and composed.get("verified") is True and composed.get("session_closed") is True and composed.get("auth_rejected") is True and composed.get("batches")==SCENE_CALLS and composed.get("routed_batches")==SCENE_CALLS and type(composed_pid) is int and composed_pid>0 and composed_pid not in (data.get("pid"),rpc_pid,mcp_pid,city_pid) and console.count(b"OmniBridge: persistent native operation completed")>=SCENE_CALLS and b"OmniBridge: composed scene saved and reopened" in console and b"OmniBridge: preview rendered and decoded" in console)
    return {"composed_mcp_verified":bool(composed_verified),
            "composed_client_stage":composed.get("client_stage") if composed.get("client_stage") in STAGES else None,
            "composed_client_error_type":composed.get("client_error_type") if composed.get("client_error_type") in ERROR_TYPES else None,
            "composed_broker_stage":composed.get("broker_stage") if composed.get("broker_stage") in BROKER_STAGES else None,
            "composed_broker_error_type":composed.get("broker_error_type") if composed.get("broker_error_type") in ERROR_TYPES else None,
            "city_mcp_verified":bool(city_verified),
            "city_client_stage":city.get("client_stage") if city.get("client_stage") in STAGES else None,
            "city_client_error_type":city.get("client_error_type") if city.get("client_error_type") in ERROR_TYPES else None,
            "city_broker_stage":city.get("broker_stage") if city.get("broker_stage") in BROKER_STAGES else None,
            "city_broker_error_type":city.get("broker_error_type") if city.get("broker_error_type") in ERROR_TYPES else None,
            "mcp_roundtrip_verified":bool(mcp_verified),
            "mcp_client_stage":mcp.get("client_stage") if mcp.get("client_stage") in STAGES else None,
            "mcp_client_error_type":mcp.get("client_error_type") if mcp.get("client_error_type") in ERROR_TYPES else None,
            "mcp_broker_stage":mcp.get("broker_stage") if mcp.get("broker_stage") in BROKER_STAGES else None,
            "mcp_broker_error_type":mcp.get("broker_error_type") if mcp.get("broker_error_type") in ERROR_TYPES else None,
            "mcp_client_exit_code":mcp.get("client_exit_code") if type(mcp.get("client_exit_code")) is int else None,
            "mcp_client_pid":mcp_pid if type(mcp_pid) is int and mcp_pid>0 else None,
            "mcp_native_batches":mcp.get("batches") if type(mcp.get("batches")) is int and 0<=mcp["batches"]<=2 else None,
            "mcp_auth_rejected":mcp.get("auth_rejected") is True,
            "external_rpc_verified":bool(rpc_verified),
            "rpc_client_pid":rpc_pid if type(rpc_pid) is int and rpc_pid>0 else None,
            "rpc_auth_rejected":rpc.get("auth_rejected") is True,
            "rpc_native_batches":rpc.get("batches") if type(rpc.get("batches")) is int and 0<=rpc["batches"]<=2 else None,
            "baseline_verified":baseline,"native_plugin_found":plugin,
            "native_command_returned":command,"native_completion_verified":bool(completion),
            "dispatcher_result_type":data.get("dispatcher_result_type") if data.get("dispatcher_result_type") in ("bool","NoneType","int","other") else None,
            "native_markers":markers,
            "harness_result":harness_result if type(harness_result) is int and harness_result in (0,1) else None,
            "native_sync_smoke_verified":bool(ok and baseline and plugin and completed and all(markers.values())),
            "mailbox_event_verified":bool(evidence and mailbox),
            "headless_mailbox_roundtrip_verified":bool(ok and evidence and baseline and plugin and completed and all(markers.values()) and headless_mailbox),
            "harness_stage":data.get("harness_stage") if data.get("harness_stage") in ("baseline","native_command","native_complete") else None,
            "native_stage":data.get("native_stage") if data.get("native_stage") in ("plugin_lookup","document_create","document_insert","command_dispatch","command_complete","completion_readback") else None,
            "harness_error_type":safe_error(data.get("harness_error_type")),
            "native_error_type":safe_error(data.get("native_error_type")),
            "diagnostics":diagnostics}

def preflight_native(env):
    module=Path(env["OMNI_MODULE_PATH"]).resolve(strict=True)
    binaries=list(module.rglob("omnibridge_probe*.xdl64"))
    plugin_id=int(env["OMNI_PLUGIN_ID"])
    if not module.is_dir() or len(binaries)!=1 or not binaries[0].is_file() or not 0<plugin_id<=2147483647:
        raise ValueError("invalid native module or lab plugin ID")
    from capability_registry.scene_catalog import load_manifest
    load_manifest(env.get("OMNI_SCENE_CATALOG"),env.get("C4D_SDK_ARCHIVE"))
    return module

def run_native_app(exe,env,timeout,expected_version):
    """Use the same authorized Maxon App session as stock runtime; no license operations."""
    module=preflight_native(env)
    nonce=secrets.token_hex(16)
    result={"native_sync_smoke_verified":False,"mailbox_event_verified":False,"config_restored":False}
    config=exe.parent/"resource"/"config.txt"
    original=config.read_bytes()
    updated=re.sub(rb"(?mi)^[ \t]*(?:g_licenseModel|g_disableConsoleOutput)[ \t]*=.*$",b"",original)
    try:
        config.write_bytes(updated+b"\r\ng_licenseModel=LICENSEMODEL::MAXONAPP\r\ng_disableConsoleOutput=false\r\n")
        child={**env,"g_additionalModulePath":str(module),"OMNI_NATIVE_NONCE":nonce,
               "OMNI_CAPTURE_STARTUP_LOG":"true","OMNI_RPC_CLIENT_PYTHON":sys.executable}
        for key in ("MAXON_EMAIL","MAXON_PASSWORD","OMNI_START_TRIAL"):
            child.pop(key,None)
        script=Path(__file__).resolve().with_name("integration_smoke.py")
        with tempfile.TemporaryDirectory(prefix="omni-native-") as tmp:
            city_scene=Path(tmp)/"city.c4d"
            city_receipt=Path(tmp)/"city.json"
            child.update(OMNI_CITY_SCENE=str(city_scene),OMNI_CITY_RECEIPT=str(city_receipt))
            composed_scene=Path(tmp)/"composed.c4d"
            composed_receipt=Path(tmp)/"composed.json"
            preview=Path(tmp)/"preview.png"
            child.update(OMNI_COMPOSED_SCENE=str(composed_scene),OMNI_COMPOSED_RECEIPT=str(composed_receipt),OMNI_PREVIEW_PNG=str(preview))
            ok,data,console,diag=run_host(exe,str(script),child,Path(tmp)/"report.json",
                                        existing_license=True,timeout=timeout)
            result.update(assess(ok,data,console,diag))
            receipt={}
            if city_receipt.is_file():
                try: receipt=json.loads(city_receipt.read_text(encoding="utf-8"))
                except (ValueError,OSError): pass
            city_file_ok=(result["city_mcp_verified"] and data.get("nonce")==nonce and data.get("host_version")==expected_version and
                          receipt=={"nonce":nonce,"buildings":36,"saved":True,"reopened":True} and city_scene.is_file() and city_scene.stat().st_size>0)
            result["city_mcp_verified"]=bool(city_file_ok)
            if city_file_ok:
                output=Path("omnibridge-city.c4d")
                shutil.copyfile(city_scene,output)
                result.update(city_buildings=36,city_scene_bytes=output.stat().st_size,city_scene_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
            receipt={}
            if composed_receipt.is_file():
                try: receipt=json.loads(composed_receipt.read_text(encoding="utf-8"))
                except (ValueError,OSError): pass
            from host.cinema4d.preview import png_receipt
            try: preview_info=png_receipt(preview,128,96)
            except (OSError,ValueError): preview_info=None
            from capability_registry.scene_catalog import load_manifest
            from capability_registry.scene_evidence import validate
            manifest=load_manifest(env.get("OMNI_SCENE_CATALOG"),env.get("C4D_SDK_ARCHIVE"))
            binaries=list(module.rglob("omnibridge_probe*.xdl64"))
            identity=(manifest["sdk_archive_sha256"],str(expected_version),hashlib.sha256(binaries[0].read_bytes()).hexdigest()) if len(binaries)==1 else None
            observed=data.get("composed_result",{}).get("capability_execution") if isinstance(data.get("composed_result"),dict) else None
            execution_ok=identity is not None and validate(observed,identity,SCENE_CALLS)
            composed_ok=(execution_ok and preview_info is not None and city_file_ok and result["composed_mcp_verified"] and type(data.get("pid")) is int and data["pid"]>0 and receipt=={"nonce":nonce,"objects":SCENE_OBJECTS,"materials":1,"calls":SCENE_CALLS,"saved":True,"reopened":True,"preview":preview_info} and composed_scene.is_file() and composed_scene.stat().st_size>0)
            result["composed_mcp_verified"]=bool(composed_ok)
            if composed_ok:
                result["capability_execution"]=observed
                output=Path("omnibridge-composed.c4d")
                shutil.copyfile(composed_scene,output)
                shutil.copyfile(preview,Path("omnibridge-preview.png"))
                result.update(preview_verified=True,preview_bytes=preview_info["bytes"],preview_sha256=preview_info["sha256"],preview_width=128,preview_height=96)
                result.update(composed_objects=SCENE_OBJECTS,composed_materials=1,composed_scene_bytes=output.stat().st_size,composed_scene_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
        fresh=(data.get("nonce")==nonce and type(data.get("pid")) is int and data["pid"]>0
               and type(expected_version) is int and expected_version>0
               and type(data.get("host_version")) is int and data["host_version"]==expected_version)
        result["fresh_native_report"]=fresh
        result["native_sync_smoke_verified"]=bool(fresh and result["native_completion_verified"] and result["native_sync_smoke_verified"])
        result["mailbox_event_verified"]=bool(fresh and result["mailbox_event_verified"])
        result["headless_mailbox_roundtrip_verified"]=bool(fresh and result["native_sync_smoke_verified"] and result["headless_mailbox_roundtrip_verified"])
        result["external_rpc_verified"]=bool(fresh and result["native_sync_smoke_verified"] and result["headless_mailbox_roundtrip_verified"] and result["external_rpc_verified"])
        result["mcp_roundtrip_verified"]=bool(fresh and result["external_rpc_verified"] and result["mcp_roundtrip_verified"])
        result["city_mcp_verified"]=bool(fresh and result["mcp_roundtrip_verified"] and result["city_mcp_verified"])
        result["composed_mcp_verified"]=bool(fresh and result["city_mcp_verified"] and result["composed_mcp_verified"])
        if fresh:
            result["native_host_pid"]=data["pid"]
            result["native_host_version"]=data["host_version"]
    finally:
        config.write_bytes(original)
        result["config_restored"]=config.read_bytes()==original
    return result

def main():
    env=os.environ.copy()
    for key in ("MAXON_EMAIL","MAXON_PASSWORD","OMNI_START_TRIAL"):
        env.pop(key,None)
    report={"evidence":"authorized_existing_license_host","license_operations_attempted":False,
            "native_sync_smoke_verified":False,"mailbox_event_verified":False}
    try:
        if env.get("OMNI_AUTHORIZED_DEVICE")!="true":
            raise ValueError("authorized device confirmation required")
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        module=Path(env["OMNI_MODULE_PATH"]).resolve(strict=True)
        if not exe.is_file() or not module.is_dir() or not list(module.rglob("omnibridge_probe*.xdl64")):
            raise ValueError("host or module missing")
        env["g_additionalModulePath"]=str(module)
        env["OMNI_CAPTURE_STARTUP_LOG"]="true"
        script=Path(__file__).resolve().with_name("integration_smoke.py")
        with tempfile.TemporaryDirectory(prefix="omni-integration-") as tmp:
            ok,data,console,diagnostics=run_host(exe,str(script),env,Path(tmp)/"report.json",existing_license=True)
        report.update(assess(ok,data,console,diagnostics))
    except Exception:
        report["probe_failed"]=True
    print(json.dumps(report,indent=2))
    Path("existing-host-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if report["native_sync_smoke_verified"] else 1

if __name__=="__main__":
    raise SystemExit(main())
