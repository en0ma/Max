"""Inspect c4dpy startup on a fresh, unlicensed machine.

No Maxon account login, trial start, license assignment, or release. This
preflight does not expect successful host execution and cannot validate a
licensed plugin. It measures whether startup fails cleanly or times out.
"""
import json
import os
from pathlib import Path
from host.cinema4d.trial_lab import run_host

def main():
    env=os.environ.copy()
    for key in ("MAXON_EMAIL","MAXON_PASSWORD","OMNI_START_TRIAL","g_additionalModulePath"):
        env.pop(key,None)
    exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
    report_path=Path(env["RUNNER_TEMP"])/"unlicensed-host-probe.json"
    # This runner is disposable. Restore the official config after the probe.
    config=exe.parent/"resource"/"config.txt"
    original=config.read_bytes()
    setting=b"g_licenseModel=LICENSEMODEL::MAXONAPP"
    import re
    updated=re.sub(rb"(?m)^[ \t]*g_licenseModel[ \t]*=.*$",b"",original)
    try:
        config.write_bytes(updated+b"\r\n"+setting+b"\r\n")
        ok,data,_,diagnostics=run_host(exe,"host/cinema4d/smoke.py",env,report_path)
    finally:
        config.write_bytes(original)
    report={"evidence":"unlicensed_startup_observation",
            "account_login_attempted":False,"activation_attempted":False,
            "host_baseline_verified":ok and data.get("cube_roundtrip") is True,
            "config_model_applied":True,"config_restored":config.read_bytes()==original,
            "diagnostics":diagnostics}
    print(json.dumps(report,indent=2))
    Path("startup-preflight-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    # An unlicensed host failure is an observation, not a test regression.
    return 0 if diagnostics["status"] in ("exited","timed_out","invalid_report") else 1
if __name__=="__main__":
    raise SystemExit(main())
