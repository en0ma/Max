"""Explicit single-device Maxon trial evaluation. Never transfer a trial.

Run only after the application and native module have been built successfully.
No retries of trial start, no device identity changes, no account data in logs.
A release command result is not evidence of eligibility on another device.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from host.cinema4d.license_lab import MX1, call, listed_license

TRIAL_IDS=("net.maxon.license.app.bundle_maxonone~trial",
           "net.maxon.license.app.bundle_maxonone-release~trial")
MARKERS=(
    "OmniBridge: runtime reflection probe passed",
    "OmniBridge: installed registry probe passed",
    "OmniBridge: scratch wire protocol probe passed",
    "OmniBridge: isolated parameter write/undo probe passed",
    "OmniBridge: command-scoped handle, scene and parameter probe passed",
)

def run_host(exe, script, env, report_path):
    if report_path.exists():
        report_path.unlink()
    env={**env,"OMNIBRIDGE_REPORT":str(report_path)}
    try:
        p=subprocess.run([str(exe),str(Path(script).resolve())],env=env,
                         capture_output=True,timeout=180,check=False)
        data=json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
        return p.returncode==0,data,p.stdout+p.stderr
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return False,{},b""
    finally:
        if report_path.exists(): report_path.unlink()

def main():
    env=os.environ.copy()
    email=env.pop("MAXON_EMAIL","")
    password=env.pop("MAXON_PASSWORD","")
    os.environ.pop("MAXON_EMAIL",None)
    os.environ.pop("MAXON_PASSWORD",None)
    runner=env.get("OMNI_TRIAL_RUNNER","")
    start=env.get("OMNI_START_TRIAL")=="true"
    report={"evidence":"single_device_trial_evaluation","runner_kind":runner,
            "login_ok":False,"trial_query_ok":False,"trial_start_attempted":False,
            "trial_start_ok":False,"refresh_ok":False,"trial_identifier_listed":False,
            "baseline_ok":False,"native_plugin_found":False,"native_command_returned":False,
            "native_markers":{str(i):False for i in range(len(MARKERS))},
            "mailbox_event_verified":False,"release_command_ok":None,
            "cross_device_transfer_tested":False,"logout_ok":None}
    login_attempted=False
    trial_id=None
    success=False
    try:
        if runner not in ("one_shot","persistent") or env.get("OMNI_CONFIRM_TRIAL")!="true":
            raise ValueError("single device confirmation required")
        if runner=="one_shot" and not start:
            raise ValueError("disposable runner cannot reuse a trial")
        exe=Path(env["OMNI_C4DPY"])
        module=Path(env["OMNI_MODULE_PATH"])
        if not (MX1.is_file() and exe.is_file() and module.is_dir() and
                list(module.rglob("omnibridge_probe*.xdl64")) and email and password):
            raise ValueError("preflight failed")
        login_attempted=True
        report["login_ok"],_=call([str(MX1),"user","login","-u",email,"-p",password],env)
        del email,password
        if not report["login_ok"]: raise ValueError("login failed")
        report["trial_query_ok"],_=call([str(MX1),"license","trial","query"],env)
        ok,raw=call([str(MX1),"license","list"],env)
        if not ok: raise ValueError("license query failed")
        existing=[x for x in TRIAL_IDS if listed_license(raw,x)]
        del raw
        if start:
            if existing or not report["trial_query_ok"]:
                raise ValueError("existing trial or unavailable status")
            report["trial_start_attempted"]=True
            report["trial_start_ok"],_=call([str(MX1),"license","trial","start"],env)
            if not report["trial_start_ok"]: raise ValueError("start failed; no retry")
            report["refresh_ok"],_=call([str(MX1),"user","refresh"],env)
            if not report["refresh_ok"]: raise ValueError("refresh failed")
            ok,raw=call([str(MX1),"license","list"],env)
            if not ok: raise ValueError("post-start list failed")
            existing=[x for x in TRIAL_IDS if listed_license(raw,x)]
            del raw
        report["trial_identifier_listed"]=len(existing)==1
        if len(existing)!=1: raise ValueError("exact trial identifier not found")
        trial_id=existing[0]
        # Trial start normally activates locally. Do not assign or transfer a
        # trial to a different device. The host baseline determines usability.
        root=Path(env["RUNNER_TEMP"])
        ok,data,_=run_host(exe,"host/cinema4d/smoke.py",env,root/"trial-baseline.json")
        report["baseline_ok"]=ok and data.get("cube_roundtrip") is True
        if not report["baseline_ok"]: raise ValueError("baseline failed")
        env["g_additionalModulePath"]=str(module)
        ok,data,console=run_host(exe,"host/cinema4d/native_smoke.py",env,root/"trial-native.json")
        report["native_plugin_found"]=data.get("plugin_found") is True
        report["native_command_returned"]=data.get("command_returned") is True
        for i,marker in enumerate(MARKERS):
            report["native_markers"][str(i)]=marker.encode() in console
        report["mailbox_event_verified"]=b"OmniBridge: worker-to-main-thread mailbox probe passed" in console
        success=ok and report["native_plugin_found"] and report["native_command_returned"] and all(report["native_markers"].values())
    except Exception:
        success=False
    finally:
        # Optional single-machine cleanup only, never interpreted as a transfer.
        if runner=="one_shot" and report["trial_start_ok"] and trial_id:
            report["release_command_ok"],_=call([str(MX1),"license","release",trial_id],env)
        if login_attempted:
            report["logout_ok"],_=call([str(MX1),"user","logout"],env)
            success=success and report["logout_ok"]
        report["native_sync_smoke_verified"]=bool(success)
        print(json.dumps(report,indent=2))
        Path("maxon-trial-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if success else 1

if __name__=="__main__":
    sys.exit(main())
