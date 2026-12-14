"""Direct Maxon Account login on an already authorized, dedicated device.

No trial start, license transfer, or device identity modification. Run only
where the account's license permits use. Secrets are passed to the vendor
process via documented CLI options; do not run on a shared machine.
"""
import json
import os
from pathlib import Path
import re
from host.cinema4d.trial_lab import run_host, MARKERS

def probe(exe, script, env, account, report_path, *, native=False):
    config=exe.parent/"resource"/"config.txt"
    original=config.read_bytes()
    updated=re.sub(rb"(?m)^[ \t]*g_hideaccountmode[ \t]*=.*$",b"",original)
    try:
        config.write_bytes(updated+b"\r\ng_hideaccountmode=false\r\n")
        ok,data,console,diagnostics=run_host(exe,script,env,report_path,account=account)
    finally:
        config.write_bytes(original)
    if native:
        marker_results={str(i):marker.encode() in console for i,marker in enumerate(MARKERS)}
        plugin_found=data.get("plugin_found") is True
        command_returned=data.get("command_returned") is True
        return {"native_plugin_found":plugin_found,"native_command_returned":command_returned,
                "native_markers":marker_results,
                "native_sync_smoke_verified":ok and data.get("evidence")=="headless_native_command_probe" and plugin_found and command_returned and all(marker_results.values()),
                "mailbox_event_verified":b"OmniBridge: worker-to-main-thread mailbox probe passed" in console,
                "config_restored":config.read_bytes()==original,"diagnostics":diagnostics}
    return {"host_baseline_verified":ok and data.get("evidence")=="live_headless_host" and data.get("cube_roundtrip") is True,
            "config_restored":config.read_bytes()==original,"diagnostics":diagnostics}

def main():
    env=os.environ.copy()
    account=(env.pop("MAXON_EMAIL",""),env.pop("MAXON_PASSWORD",""))
    for key in ("MAXON_EMAIL","MAXON_PASSWORD"):
        os.environ.pop(key,None)
    report={"evidence":"direct_account_host_probe","host_baseline_verified":False,
            "trial_start_attempted":False,"transfer_attempted":False,
            "native_requested":env.get("OMNI_RUN_NATIVE")=="true","native_sync_smoke_verified":False}
    try:
        if env.get("OMNI_AUTHORIZED_DEVICE")!="true" or not all(account):
            raise ValueError("authorization or credentials missing")
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        if not exe.is_file():
            raise ValueError("host missing")
        root=Path(env["RUNNER_TEMP"])
        module=None
        if report["native_requested"]:
            module=Path(env["OMNI_MODULE_PATH"]).resolve(strict=True)
            if not module.is_dir() or not list(module.rglob("omnibridge_probe*.xdl64")):
                raise ValueError("compiled module missing")
        env.pop("g_additionalModulePath",None)
        report.update(probe(exe,"host/cinema4d/smoke.py",env,account,
                            root/"direct-account-host.json"))
        if report["host_baseline_verified"] and report["config_restored"] and module is not None:
            native_env={**env,"g_additionalModulePath":str(module)}
            result=probe(exe,"host/cinema4d/native_smoke.py",native_env,account,
                         root/"direct-account-native.json",native=True)
            report["native_result"]=result
            report["native_sync_smoke_verified"]=result["native_sync_smoke_verified"] and result["config_restored"]
    except Exception:
        report["probe_failed"]=True
    print(json.dumps(report,indent=2))
    Path("direct-account-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    verified=report["host_baseline_verified"] and report.get("config_restored") and not report.get("probe_failed")
    if report["native_requested"]: verified=verified and report["native_sync_smoke_verified"]
    return 0 if verified else 1

if __name__=="__main__":
    raise SystemExit(main())
