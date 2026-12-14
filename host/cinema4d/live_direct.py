"""One live official account-login experiment on a clean CI runner.
No trial start, explicit reassignment, device spoofing, or retry.
Always attempt local cleanup after a host launch, and stop on denial.
"""
import json
import os
from pathlib import Path
from host.cinema4d.direct_account import probe
from host.cinema4d.license_lab import MX1, call, listed_license
from host.cinema4d.trial_lab import TRIAL_IDS

def main():
    env=os.environ.copy()
    account=tuple(env.pop(k,"") for k in ("MAXON_EMAIL","MAXON_PASSWORD"))
    for k in ("MAXON_EMAIL","MAXON_PASSWORD"): os.environ.pop(k,None)
    report={"evidence":"official_direct_login_live","login_ok":False,
            "license_list_ok":False,"host_attempted":False,
            "host_baseline_verified":False,"native_sync_smoke_verified":False,
            "release_ok":None,"logout_ok":None,"trial_start_attempted":False,
            "explicit_assignment_attempted":False}
    login_attempted=False
    selected=None
    try:
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        module=Path(env["OMNI_MODULE_PATH"]).resolve(strict=True)
        if not (all(account) and MX1.is_file() and exe.is_file() and module.is_dir() and list(module.rglob("omnibridge_probe*.xdl64"))):
            raise ValueError("preflight")
        login_attempted=True
        report["login_ok"],_=call([str(MX1),"user","login","-u",account[0],"-p",account[1]],env)
        if not report["login_ok"]: raise ValueError("login failed")
        report["license_list_ok"],raw=call([str(MX1),"license","list"],env)
        ids=[x for x in TRIAL_IDS+("net.maxon.license.app.cinema4d-release~commercial","net.maxon.license.app.bundle_maxonone-release~commercial") if listed_license(raw,x)]
        del raw
        if not report["license_list_ok"] or len(ids)!=1: raise ValueError("ambiguous entitlement")
        selected=ids[0]
        root=Path(env["RUNNER_TEMP"])
        report["host_attempted"]=True
        env.pop("g_additionalModulePath",None)
        report["baseline"]=probe(exe,"host/cinema4d/smoke.py",env,account,root/"direct-baseline.json")
        report["host_baseline_verified"]=report["baseline"]["host_baseline_verified"] and report["baseline"]["config_restored"]
        if report["host_baseline_verified"]:
            report["native"]=probe(exe,"host/cinema4d/native_smoke.py",{**env,"g_additionalModulePath":str(module)},account,root/"direct-native.json",native=True)
            report["native_sync_smoke_verified"]=report["native"]["native_sync_smoke_verified"] and report["native"]["config_restored"]
    except Exception:
        report["probe_failed"]=True
    finally:
        if report["host_attempted"] and selected:
            report["release_ok"],_=call([str(MX1),"license","release",selected],env)
        if login_attempted:
            report["logout_ok"],_=call([str(MX1),"user","logout"],env)
        print(json.dumps(report,indent=2))
        Path("live-direct-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if report["native_sync_smoke_verified"] and report["release_ok"] and report["logout_ok"] else 1

if __name__=="__main__":
    raise SystemExit(main())
