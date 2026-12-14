"""Run a prebuilt module on a dedicated already-licensed host.

No credential use, license assignment, release or logout. Leave an existing
license untouched. The caller must authorize this host and its license.
"""
import json
import os
from pathlib import Path
import tempfile
from host.cinema4d.trial_lab import run_host, MARKERS

def assess(ok,data,console,diagnostics):
    markers={str(i):m.encode() in console for i,m in enumerate(MARKERS)}
    evidence=data.get("evidence")=="single_process_native_integration"
    baseline=evidence and data.get("baseline_verified") is True
    plugin=evidence and data.get("plugin_found") is True
    command=evidence and data.get("command_returned") is True
    mailbox=b"OmniBridge: worker-to-main-thread mailbox probe passed" in console
    return {"baseline_verified":baseline,"native_plugin_found":plugin,
            "native_command_returned":command,"native_markers":markers,
            "native_sync_smoke_verified":bool(ok and baseline and plugin and command and all(markers.values())),
            "mailbox_event_verified":bool(evidence and mailbox),
            "diagnostics":diagnostics}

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
