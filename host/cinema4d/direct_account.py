"""Direct Maxon Account login on an already authorized, dedicated device.

No trial start, license transfer, or device identity modification. Run only
where the account's license permits use. Secrets are passed to the vendor
process via documented CLI options; do not run on a shared machine.
"""
import json
import os
from pathlib import Path
import re
from host.cinema4d.trial_lab import run_host

def probe(exe, script, env, account, report_path):
    config=exe.parent/"resource"/"config.txt"
    original=config.read_bytes()
    updated=re.sub(rb"(?m)^[ \t]*g_hideaccountmode[ \t]*=.*$",b"",original)
    try:
        config.write_bytes(updated+b"\r\ng_hideaccountmode=false\r\n")
        ok,data,_,diagnostics=run_host(exe,script,env,report_path,account=account)
    finally:
        config.write_bytes(original)
    return {"host_baseline_verified":ok and data.get("evidence")=="live_headless_host" and data.get("cube_roundtrip") is True,
            "config_restored":config.read_bytes()==original,"diagnostics":diagnostics}

def main():
    env=os.environ.copy()
    account=(env.pop("MAXON_EMAIL",""),env.pop("MAXON_PASSWORD",""))
    for key in ("MAXON_EMAIL","MAXON_PASSWORD"):
        os.environ.pop(key,None)
    report={"evidence":"direct_account_host_probe","host_baseline_verified":False,
            "trial_start_attempted":False,"transfer_attempted":False}
    try:
        if env.get("OMNI_AUTHORIZED_DEVICE")!="true" or not all(account):
            raise ValueError("authorization or credentials missing")
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        if not exe.is_file():
            raise ValueError("host missing")
        report.update(probe(exe,"host/cinema4d/smoke.py",env,account,
                            Path(env["RUNNER_TEMP"])/"direct-account-host.json"))
    except Exception:
        report["probe_failed"]=True
    print(json.dumps(report,indent=2))
    Path("direct-account-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if report["host_baseline_verified"] and report.get("config_restored") else 1

if __name__=="__main__":
    raise SystemExit(main())
