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
import tempfile
import threading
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

def console_categories(raw):
    """Only fixed categories; never expose raw console, paths or credentials."""
    if isinstance(raw,str):
        raw=raw.encode("utf-8",errors="replace")
    raw=(raw or b"").lower()
    return {
        "license_prompt":any(x in raw for x in (b"enter the license method",b"select license method",b"choose license",b"select licensing")),
        "license_error":any(x in raw for x in (b"no license",b"license not found",b"licensing failed",b"license error",b"not licensed",b"license unavailable")),
        "python_traceback":b"traceback (most recent call last)" in raw,
        "plugin_error":any(x in raw for x in (b"failed to load plugin",b"cannot load plugin",b"plugin could not be loaded")),
    }

# Publish only fixed vendor diagnostic phrases; never echo arbitrary log lines.
STARTUP_PHRASES=(
    "no license","license not found","licensing failed","license error",
    "not licensed","license unavailable","license not available",
    "no valid license","invalid license","license expired","trial expired",
    "trial already activated","trial already started","not eligible",
    "different machine","another machine","different device","another device",
    "device limit","machine mismatch","device mismatch","not activated",
    "license not assigned","license already assigned","license activation failed",
    "connection refused","connection failed","connection timed out",
    "service unavailable","service not running","could not connect",
    "authentication failed","login failed","unsupported version","update required",
    "maxon app","maxon service","red giant service","initializing",
    "loading modules","loading plugins","enter the license method",
    "script entered","c4d imported","cube readback verified",
)
def startup_phrases(raw):
    if isinstance(raw,bytes):
        raw=raw.decode("utf-8",errors="replace")
    raw=(raw or "").lower()
    return [phrase for phrase in STARTUP_PHRASES if phrase in raw]

def startup_snapshot(path):
    try:
        with path.open("rb") as fp:
            size=fp.seek(0,2)
            fp.seek(max(0,size-131072))
            return {"bytes":size,"messages":startup_phrases(fp.read(131072))}
    except OSError:
        return {"bytes":0,"messages":[]}

def run_host(exe, script, env, report_path, *, account=None, existing_license=False, timeout=180):
    from time import monotonic
    if report_path.exists():
        report_path.unlink()
    env={**env,"OMNIBRIDGE_REPORT":str(report_path)}
    diagnostic={"status":"not_started","return_code":None,"report_present":False}
    began=monotonic()
    raw=b""
    data={}
    log_dir=None
    log_path=None
    monitor=None
    done=threading.Event()
    live_trace=env.pop("OMNI_LIVE_STARTUP_TRACE","")=="true"
    samples=[]
    def watch():
        while not done.wait(5 if not samples else 30):
            snapshot={"elapsed_seconds":round(monotonic()-began,2),**startup_snapshot(log_path)}
            samples.append(snapshot)
            print(json.dumps({"cinema4d_startup":snapshot}),flush=True)
    try:
        if env.pop("OMNI_CAPTURE_STARTUP_LOG","")=="true":
            log_dir=tempfile.TemporaryDirectory(prefix="omni-startup-")
            log_path=Path(log_dir.name)/"host.log"
        # MX1 has already authenticated; select the documented Maxon App
        # license model rather than waiting on first-run interactive input.
        if existing_license:
            if account is not None:
                raise ValueError("existing license mode cannot take credentials")
            args=[str(exe),str(Path(script).resolve())]
        elif account is None:
            args=[str(exe),"-g_licenseModel","LICENSEMODEL::MAXONAPP"]
        else:
            username,password=account
            if not username or not password:
                raise ValueError("missing account credentials")
            # Match the Maxon SDK support subprocess example: script first,
            # global settings as single name=value arguments, without a dash.
            args=[str(exe),str(Path(script).resolve()),
                  "g_licenseModel=LICENSEMODEL::MAXONACCOUNT",
                  "g_licenseUsername="+username,"g_licensePassword="+password]
        env.pop("MAXON_EMAIL",None)
        env.pop("MAXON_PASSWORD",None)
        module_path=env.get("g_additionalModulePath")
        if module_path:
            args.append("g_additionalModulePath="+module_path)
        if account is None and not existing_license:
            args.append(str(Path(script).resolve()))
        if log_path is not None:
            args.append("g_logfile="+str(log_path))
        diagnostic["argument_form"]="existing_license" if existing_license else ("sdk_support_name_value" if account is not None else "sdk_manual_flags")
        if live_trace and log_path is not None:
            print("Cinema 4D process launch; monitoring vendor startup output",flush=True)
            monitor=threading.Thread(target=watch,daemon=True)
            monitor.start()
        p=subprocess.run(args,cwd=exe.resolve().parent,
                         env=env,stdin=subprocess.DEVNULL,
                         capture_output=True,timeout=timeout,check=False)
        raw=p.stdout+p.stderr
        diagnostic["return_code"]=p.returncode
        diagnostic["status"]="exited"
        if report_path.is_file():
            diagnostic["report_present"]=True
            data=json.loads(report_path.read_text(encoding="utf-8"))
            if not isinstance(data,dict):
                diagnostic["status"]="invalid_report"
                data={}
        return p.returncode==0 and diagnostic["status"]=="exited",data,raw,diagnostic
    except subprocess.TimeoutExpired as exc:
        raw=(exc.stdout or b"")+(exc.stderr or b"")
        diagnostic["status"]="timed_out"
        diagnostic["report_present"]=report_path.is_file()
        return False,{},raw,diagnostic
    except OSError:
        diagnostic["status"]="launch_failed"
        return False,{},raw,diagnostic
    except (ValueError,UnicodeError):
        diagnostic["status"]="invalid_report"
        return False,{},raw,diagnostic
    finally:
        done.set()
        if monitor is not None: monitor.join(timeout=2)
        diagnostic["elapsed_seconds"]=round(monotonic()-began,2)
        diagnostic.update(console_categories(raw))
        diagnostic["console_bytes"]=len(raw)
        diagnostic["console_messages"]=startup_phrases(raw)
        if live_trace: diagnostic["startup_timeline"]=samples
        diagnostic["script_entered"]=b"OmniBridge: script entered" in raw
        diagnostic["c4d_imported"]=b"OmniBridge: c4d imported" in raw
        diagnostic["cube_readback"]=b"OmniBridge: cube readback verified" in raw
        if log_dir is not None:
            diagnostic["vendor_log_present"]=False
            diagnostic["vendor_log_bytes"]=0
            try:
                if log_path.is_file():
                    diagnostic["vendor_log_present"]=True
                    with log_path.open("rb") as fp:
                        size=fp.seek(0,2)
                        diagnostic["vendor_log_bytes"]=size
                        fp.seek(max(0,size-131072))
                        tail=fp.read(131072)
                    diagnostic["vendor_log_categories"]=console_categories(tail)
                    diagnostic["vendor_log_messages"]=startup_phrases(tail)
                    diagnostic["vendor_log_tail_only"]=size>131072
            except OSError:
                diagnostic["vendor_log_read_failed"]=True
            finally:
                try: log_dir.cleanup()
                except OSError: diagnostic["vendor_log_cleanup_failed"]=True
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
        ok,data,_,report["baseline_diagnostics"]=run_host(exe,"host/cinema4d/smoke.py",env,root/"trial-baseline.json")
        report["baseline_ok"]=ok and data.get("cube_roundtrip") is True
        if not report["baseline_ok"]: raise ValueError("baseline failed")
        env["g_additionalModulePath"]=str(module)
        ok,data,console,report["native_diagnostics"]=run_host(exe,"host/cinema4d/native_smoke.py",env,root/"trial-native.json")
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
