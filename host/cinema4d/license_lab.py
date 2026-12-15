"""Manual Maxon entitlement check and optional commercial-license smoke.

No trial activation, transfer, password storage or account output. Run only on
a disposable, trusted Windows CI machine. The optional smoke requires an
explicitly selected, available, transferable commercial license.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import hashlib
import secrets
import shutil
import tempfile

LICENSE = re.compile(r"net\.maxon\.license\.app\.[a-zA-Z0-9_.-]+~commercial")
MX1 = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Maxon" / "Tools" / "mx1.exe"

def call(args, env, timeout=90):
    # Do not echo arguments, exception strings, or vendor stdout/stderr.
    try:
        p=subprocess.run(args, env=env, capture_output=True, timeout=timeout, check=False)
        return p.returncode == 0, p.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False, b""

def listed_license(raw, license_id):
    # Fail closed on unknown output formats. Match an entire identifier.
    text=raw.decode("utf-8", errors="replace")
    return bool(re.search(r"(?<![\w.~+-])"+re.escape(license_id)+r"(?![\w.~+-])",text))

RUNTIME_LICENSES=("net.maxon.license.app.cinema4d-release~commercial",
                  "net.maxon.license.app.bundle_maxonone-release~commercial")

def runtime_evidence_valid(ok,data,nonce,scene):
    return (ok and data.get("evidence")=="live_cinema4d_runtime"
            and data.get("nonce")==nonce and type(data.get("version")) is int
            and data["version"]>0 and type(data.get("pid")) is int and data["pid"]>0
            and data.get("cube_roundtrip") is True and data.get("scene_saved") is True
            and scene.is_file() and scene.stat().st_size>0)

def run_runtime(c4dpy,env):
    from host.cinema4d.trial_lab import run_host
    timeout=int(env.get("OMNI_HOST_TIMEOUT_SECONDS","1800"))
    if not 180<=timeout<=1800:
        raise ValueError("invalid host timeout")
    env={k:v for k,v in env.items() if k!="g_additionalModulePath"}
    nonce=secrets.token_hex(16)
    output=Path.cwd()/"cinema4d-runtime-proof.c4d"
    if output.exists():
        raise ValueError("runtime artifact already exists")
    config=c4dpy.parent/"resource"/"config.txt"
    original=config.read_bytes()
    updated=re.sub(rb"(?mi)^[ \t]*(?:g_licenseModel|g_disableConsoleOutput)[ \t]*=.*$",b"",original)
    result={"runtime_verified":False,"config_restored":False}
    try:
        config.write_bytes(updated+b"\r\ng_licenseModel=LICENSEMODEL::MAXONAPP\r\ng_disableConsoleOutput=false\r\n")
        with tempfile.TemporaryDirectory(prefix="omni-runtime-") as tmp:
            root=Path(tmp)
            scene=root/"proof.c4d"
            child={**env,"OMNI_RUNTIME_NONCE":nonce,"OMNI_RUNTIME_SCENE":str(scene),
                   "OMNI_CAPTURE_STARTUP_LOG":"true"}
            script=Path(__file__).resolve().with_name("runtime_proof.py")
            ok,data,_,diag=run_host(c4dpy,str(script),child,root/"report.json",
                                   existing_license=True,timeout=timeout)
            result["host_diagnostics"]=diag
            if runtime_evidence_valid(ok,data,nonce,scene):
                shutil.copyfile(scene,output)
                result.update(runtime_verified=True,host_version=data["version"],
                              host_pid=data["pid"],cube_roundtrip=True,
                              scene_saved=True,scene_bytes=output.stat().st_size,
                              scene_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    finally:
        config.write_bytes(original)
        result["config_restored"]=config.read_bytes()==original
    return result

def main():
    report={"mode":"entitlement_check","login_ok":False,"list_ok":False,
            "commercial_identifier_listed":False,"assignment_attempted":False,
            "assignment_ok":False,"host_smoke_ok":False,"release_ok":None,"logout_ok":None}
    email=os.environ.pop("MAXON_EMAIL","")
    password=os.environ.pop("MAXON_PASSWORD","")
    mode=os.environ.get("OMNI_LICENSE_MODE","check")
    selected=os.environ.get("OMNI_LICENSE_ID","")
    env=os.environ.copy()
    exit_code=1
    attempted=False
    try:
        if mode not in ("check","commercial_smoke","commercial_runtime") or not LICENSE.fullmatch(selected):
            raise ValueError("invalid configuration")
        if mode in ("commercial_smoke","commercial_runtime"):
            report["mode"]=mode
            if mode=="commercial_runtime": report["runtime_verified"]=False
            if mode=="commercial_runtime" and selected not in RUNTIME_LICENSES:
                raise ValueError("select a Cinema 4D commercial entitlement")
            if os.environ.get("OMNI_CONFIRM_AVAILABLE")!="true":
                raise ValueError("commercial seat confirmation required")
        if not MX1.is_file() or not email or not password:
            raise ValueError("MX1 or credentials unavailable")
        attempted=True
        report["login_ok"],_=call([str(MX1),"user","login","-u",email,"-p",password],env)
        del email,password
        if not report["login_ok"]:
            raise ValueError("login failed")
        report["list_ok"],raw=call([str(MX1),"license","list"],env)
        if not report["list_ok"]:
            raise ValueError("license list failed")
        report["commercial_identifier_listed"]=listed_license(raw,selected)
        # Publish only booleans for known public product identifiers, never
        # raw account data, seat counts, machine names, or unique license IDs.
        report["cinema4d_commercial_listed"]=listed_license(raw,"net.maxon.license.app.cinema4d-release~commercial")
        report["maxonone_commercial_listed"]=listed_license(raw,"net.maxon.license.app.bundle_maxonone-release~commercial")
        report["maxonone_trial_listed"]=(
            listed_license(raw,"net.maxon.license.app.bundle_maxonone~trial") or
            listed_license(raw,"net.maxon.license.app.bundle_maxonone-release~trial"))
        del raw
        if mode=="check" and os.environ.get("OMNI_QUERY_TRIAL")=="true":
            # Successful query is not proof of trial eligibility or activation.
            report["trial_query_ok"],_=call([str(MX1),"license","trial","query"],env)
        if mode=="check":
            exit_code=0
        else:
            if not report["commercial_identifier_listed"]:
                raise ValueError("selected commercial identifier not listed")
            c4dpy=Path(env.get("OMNI_C4DPY","")).resolve()
            if not c4dpy.is_file():
                raise ValueError("Cinema 4D unavailable")
            host_report=Path(env["RUNNER_TEMP"])/"omni-licensed-host.json"
            if host_report.exists(): host_report.unlink()
            env["OMNIBRIDGE_REPORT"]=str(host_report)
            if mode=="commercial_runtime":
                report["service_info_ok"],_=call([str(MX1),"service","info"],env)
            report["assignment_attempted"]=True
            report["assignment_ok"],_=call([str(MX1),"license","assign",selected],env)
            if not report["assignment_ok"]:
                raise ValueError("assignment failed")
            if mode=="commercial_runtime":
                report.update(run_runtime(c4dpy,env))
                report["host_smoke_ok"]=report["runtime_verified"] and report["config_restored"]
                exit_code=0 if report["host_smoke_ok"] else 1
            else:
                # c4dpy is a disposable process; subprocess.run waits for exit
                # and kills the direct process on timeout. Do not publish host logs.
                # Import lazily: trial_lab also imports the shared MX1 helper.
                from host.cinema4d.trial_lab import run_host
                ok,data,_,diagnostics=run_host(c4dpy,"host/cinema4d/smoke.py",env,host_report)
                report["host_diagnostics"]=diagnostics
                report["host_smoke_ok"]=(ok and data.get("evidence")=="live_headless_host" and
                                         data.get("cube_roundtrip") is True)
                if report["host_smoke_ok"] and type(data.get("version")) is int:
                    report["host_version"]=data["version"]
                exit_code=0 if report["host_smoke_ok"] else 1
    except Exception:
        if mode=="commercial_runtime": report["runtime_probe_failed"]=True
        # Only fixed status fields are printed. Never dump exceptions.
        exit_code=1
    finally:
        if report["assignment_attempted"] and not report["assignment_ok"]:
            report["assignment_state_uncertain"]=True
        if report["assignment_ok"]:
            report["release_ok"],_=call([str(MX1),"license","release",selected],env)
            if not report["release_ok"]: exit_code=1
        if attempted:
            report["logout_ok"],_=call([str(MX1),"user","logout"],env)
            if not report["logout_ok"]: exit_code=1
        print(json.dumps(report,indent=2))
        Path("maxon-license-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return exit_code

if __name__=="__main__":
    sys.exit(main())
