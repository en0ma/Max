"""Manual authorized Maxon App licensing for the native Commandline worker.

License commands are vendor operations, not SDK execution. No vendor logs,
credentials, trial reset, device transfer or automatic credentialed PR runs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

MX1=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Maxon"/"Tools"/"mx1.exe"
TRIAL_IDS=("net.maxon.license.app.bundle_maxonone~trial","net.maxon.license.app.bundle_maxonone-release~trial")
COMMERCIAL_IDS=("net.maxon.license.app.cinema4d-release~commercial","net.maxon.license.app.bundle_maxonone-release~commercial")

def call(args,env,timeout=90):
    try:
        p=subprocess.run([str(MX1),*args],env=env,capture_output=True,timeout=timeout,check=False)
        return p.returncode==0,p.stdout
    except (OSError,subprocess.TimeoutExpired):
        return False,b""

def listed(raw,ident):
    return bool(re.search(r"(?<![\w.~+-])"+re.escape(ident)+r"(?![\w.~+-])",raw.decode("utf-8",errors="replace")))

def authorize(mode,selected,start_trial,account,env,execute,*,invoke=call):
    # A report contains only fixed status fields. The caller does not publish
    # vendor stdout or exception messages. Do not retry a refused activation.
    report={"mode":mode,"login_ok":False,"trial_start_attempted":False,"trial_start_ok":False,
            "assignment_attempted":False,"assignment_ok":False,"runtime_verified":False,
            "release_ok":None,"release_verified":False,"logout_ok":None,"status":"preflight"}
    attempted=False;success=False
    try:
        if mode not in ("trial","commercial") or not all(account) or (mode=="commercial" and (selected not in COMMERCIAL_IDS or start_trial)):
            raise ValueError("invalid license configuration")
        attempted=True;report["status"]="login"
        report["login_ok"],_=invoke(["user","login","-u",account[0],"-p",account[1]],env)
        if not report["login_ok"]:raise ValueError("login failed")
        report["status"]="entitlement"
        if mode=="trial":
            report["trial_query_ok"],_=invoke(["license","trial","query"],env)
        ok,raw=invoke(["license","list"],env);report["list_ok"]=ok
        if not ok:raise ValueError("entitlement list failed")
        if mode=="trial":
            ids=[x for x in TRIAL_IDS if listed(raw,x)]
            if len(ids)>1 or (ids and start_trial):raise ValueError("ambiguous or existing trial")
            if not ids:
                if not start_trial or not report["trial_query_ok"]:raise ValueError("no authorized first activation")
                report["trial_start_attempted"]=True
                report["trial_start_ok"],_=invoke(["license","trial","start"],env)
                if not report["trial_start_ok"]:raise ValueError("vendor refused trial")
        elif not listed(raw,selected):raise ValueError("commercial entitlement unavailable")
        else:
            report["assignment_attempted"]=True
            report["assignment_ok"],_=invoke(["license","assign",selected],env)
            if not report["assignment_ok"]:raise ValueError("seat assignment failed")
        report["refresh_ok"],_=invoke(["user","refresh"],env)
        if not report["refresh_ok"]:raise ValueError("refresh failed")
        ok,raw=invoke(["license","list"],env)
        report["post_refresh_list_ok"]=ok
        if not ok or (mode=="trial" and sum(listed(raw,x) for x in TRIAL_IDS)!=1) or (mode=="commercial" and not listed(raw,selected)):
            raise ValueError("entitlement unavailable after refresh")
        report["service_info_ok"],_=invoke(["service","info"],env)
        report["status"]="native_runtime"
        report["runtime_verified"]=execute() is True
        success=report["runtime_verified"]
        report["status"]="native_verified" if success else "native_unverified"
    except Exception:
        success=False
    finally:
        if report["assignment_attempted"] and not report["assignment_ok"]:report["assignment_state_uncertain"]=True
        if report["assignment_ok"]:
            report["release_ok"],_=invoke(["license","release",selected],env)
            success=success and report["release_ok"]
        # A trial is device-bound. Never attempt transfer or release it here.
        if attempted:
            report["logout_ok"],_=invoke(["user","logout"],env)
            success=success and report["logout_ok"]
    return success,report

def run_native(args):
    from host.cinema4d.native_mcp import launch
    from host.cinema4d import rpc_lab
    config=args.commandline.parent/"resource"/"config.txt"
    if config.is_symlink() or not config.is_file():raise ValueError("missing vendor config")
    original=config.read_bytes()
    updated=re.sub(rb"(?mi)^[ \t]*(?:g_licenseModel|g_disableConsoleOutput)[ \t]*=.*$",b"",original)
    verified=False
    try:
        config.write_bytes(updated+b"\r\ng_licenseModel=LICENSEMODEL::MAXONAPP\r\ng_disableConsoleOutput=false\r\n")
        with launch(args) as (worker,manifest,identity):
            inventory_summary=None
            if getattr(args,"runtime_inventory",False):
                inventory_summary=worker.runtime_inventory["summary"]
                if not inventory_summary["commands"] or not inventory_summary["reflection_members"]:
                    raise RuntimeError("empty public runtime inventory")
                args.proof["runtime_inventory"]=inventory_summary
            result=rpc_lab.run_exchange(worker.execute,sys.executable,
                mcp_info={"host":"Cinema 4D","version":identity[1],"pid":worker.process.pid},
                scene=True,scene_catalog=manifest,scene_identity=identity,preview_bytes=lambda:worker.preview)
            verified=bool(result.get("verified") is True and worker.scene)
            if verified:
                # Only a freshly verified scene produced by this process counts.
                path=Path(worker.scene["path"])
                verified=path.is_file() and not path.is_symlink() and path.stat().st_size>0
                if verified:
                    args.proof={"execution_backend":"native_cpp","host_version":identity[1],
                                "scene_sha256":worker.scene["sha256"],"scene_bytes":path.stat().st_size}
                    if inventory_summary is not None:args.proof["runtime_inventory"]=inventory_summary
        if verified:
            from host.cinema4d.native_external_acceptance import run_external
            args.proof["managed_verified"]=True
            args.proof["external_verified"]=False
            args.proof["external"]=run_external(args,path,identity)
            args.proof["external_verified"]=True
            from host.cinema4d.modeling_parity import licensed
            args.proof["differential"]=licensed(args,path,identity)
            from host.cinema4d.native_modeling_acceptance import run_modeling
            args.proof["modeling"]=run_modeling(args,identity)
            from host.cinema4d.modeling_parity import inventory
            differential=args.proof["differential"]
            differential["timings"].update(args.proof["modeling"]["advanced"]["comparisons"])
            differential.update(inventory(passed=differential["timings"]))
            if getattr(args,"discovery_object_evidence",None):
                from host.cinema4d.native_generated_acceptance import run_generated
                args.proof["generated"]=run_generated(args,identity)
    finally:
        config.write_bytes(original)
    return verified and args.proof.get("external_verified") is True and config.read_bytes()==original

def main():
    parser=argparse.ArgumentParser()
    for key in ("commandline","module","catalog","archive","workspace"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--mode",choices=("trial","commercial"),required=True)
    parser.add_argument("--commercial-license",default="")
    parser.add_argument("--start-trial",action="store_true")
    parser.add_argument("--confirm-authorized-host",action="store_true")
    parser.add_argument("--startup-timeout",type=int,default=600)
    parser.add_argument("--runtime-inventory",action="store_true")
    parser.add_argument("--discovery-object-evidence",type=Path)
    parser.add_argument("--discovery-link-evidence",type=Path)
    args=parser.parse_args()
    if bool(args.discovery_object_evidence)!=bool(args.discovery_link_evidence):parser.error("paired discovery evidence required")
    if args.discovery_object_evidence:
        from host.cinema4d.native_discovery_session import read_evidence
        read_evidence(args.discovery_object_evidence);read_evidence(args.discovery_link_evidence)
    account=tuple(os.environ.pop(k,"") for k in ("MAXON_EMAIL","MAXON_PASSWORD"))
    env=os.environ.copy()
    if not args.confirm_authorized_host or not MX1.is_file() or not 1<=args.startup_timeout<=1800:
        parser.error("authorized installed native host required")
    # Check the matching build/catalog before making any licensing call.
    from capability_registry.scene_catalog import load_manifest
    load_manifest(args.catalog,args.archive)
    if args.commandline.name.lower()!="commandline.exe" or not args.commandline.is_file() or len(list(args.module.rglob("omnibridge_probe*.xdl64")))!=1:
        parser.error("matching native build required")
    args.proof={}
    ok,report=authorize(args.mode,args.commercial_license,args.start_trial,account,env,lambda:run_native(args))
    if args.proof:report["native_proof"]=args.proof
    print(json.dumps(report,indent=2))
    Path("native-license-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if ok else 1

if __name__=="__main__":raise SystemExit(main())
