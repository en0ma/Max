"""One authorized trial-device runtime check using Maxon's official MX1 commands.

No assignment, transfer, device identity changes or trial reset.
One vendor-controlled local release attempt only for a trial started by this job.
An existing trial is never restarted; vendor licensing decides usability.
"""
import json
import os
from time import monotonic
from pathlib import Path
from host.cinema4d.license_lab import MX1, call, listed_license, run_runtime
from host.cinema4d.trial_lab import TRIAL_IDS
from host.cinema4d.existing_host import preflight_native, run_native_app

def main():
    env=os.environ.copy()
    account=tuple(env.pop(k,"") for k in ("MAXON_EMAIL","MAXON_PASSWORD"))
    for k in ("MAXON_EMAIL","MAXON_PASSWORD"): os.environ.pop(k,None)
    report={"evidence":"maxon_trial_runtime","runtime_verified":False,
            "login_ok":False,"trial_query_ok":False,"trial_identifier_listed":False,
            "trial_start_attempted":False,"trial_start_ok":False,
            "assignment_attempted":False,"transfer_attempted":False,
            "release_attempted":False,"release_command_ok":None,
            "post_release_refresh_ok":None,"post_release_list_ok":None,
            "post_release_trial_identifier_listed":None,
            "release_verified":False,"logout_ok":None,"status":"preflight"}
    native=env.get("OMNI_RUN_TRIAL_NATIVE")=="true"
    report.update(native_requested=native,native_attempted=False,native_sync_smoke_verified=False,mailbox_event_verified=False,headless_mailbox_roundtrip_verified=False,external_rpc_verified=False,mcp_roundtrip_verified=False,city_mcp_verified=False,composed_mcp_verified=False)
    login_attempted=False
    success=False
    try:
        if env.get("OMNI_CONFIRM_TRIAL")!="true" or not all(account):
            raise ValueError("authorized trial device required")
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        if not (MX1.is_file() and exe.is_file()):
            raise ValueError("installed tools required")
        if native:
            report["status"]="native_build_preflight"
            preflight_native(env)
            report["native_build_preflight_ok"]=True
        timeout=int(env.get("OMNI_HOST_TIMEOUT_SECONDS","1800"))
        if not 180<=timeout<=1800: raise ValueError("invalid timeout")
        login_attempted=True
        report["status"]="login"
        report["login_ok"],_=call([str(MX1),"user","login","-u",account[0],"-p",account[1]],env)
        if not report["login_ok"]: raise ValueError("login failed")
        report["status"]="trial_query"
        report["trial_query_ok"],_=call([str(MX1),"license","trial","query"],env)
        ok,raw=call([str(MX1),"license","list"],env)
        report["list_ok"]=ok
        if not ok: raise ValueError("license list failed")
        existing=[x for x in TRIAL_IDS if listed_license(raw,x)]
        report["trial_identifier_listed"]=bool(existing)
        if len(existing)>1:
            report["status"]="ambiguous_trial"
            raise ValueError("ambiguous trial")
        if not existing:
            if env.get("OMNI_START_TRIAL")!="true" or not report["trial_query_ok"]:
                report["status"]="no_trial_or_activation_not_confirmed"
                raise ValueError("no authorized first activation")
            report["status"]="trial_start"
            report["trial_start_attempted"]=True
            report["trial_start_ok"],_=call([str(MX1),"license","trial","start"],env)
            if not report["trial_start_ok"]: raise ValueError("vendor refused trial; no retry")
        elif env.get("OMNI_START_TRIAL")=="true":
            report["status"]="existing_trial_not_restarted"
            raise ValueError("existing trial must not be restarted")
        report["status"]="refresh"
        report["refresh_ok"],_=call([str(MX1),"user","refresh"],env)
        if not report["refresh_ok"]: raise ValueError("refresh failed")
        ok,raw=call([str(MX1),"license","list"],env)
        report["post_refresh_list_ok"]=ok
        existing=[x for x in TRIAL_IDS if listed_license(raw,x)] if ok else []
        report["trial_identifier_listed"]=len(existing)==1
        if not report["trial_identifier_listed"]: raise ValueError("trial unavailable")
        report["status"]="host_runtime"
        report["service_info_ok"],_=call([str(MX1),"service","info"],env)
        print("Trial entitlement listed after refresh; launching stock host",flush=True)
        env["OMNI_LIVE_STARTUP_TRACE"]="true"
        deadline=monotonic()+timeout
        report.update(run_runtime(exe,env))
        success=report["runtime_verified"] and report["config_restored"]
        report["status"]="runtime_verified" if success else "host_runtime_unverified"
        if native and success:
            success=False
            remaining=int(deadline-monotonic())
            if remaining<1:
                report["status"]="native_budget_exhausted"
            else:
                report["status"]="native_runtime"
                report["native_attempted"]=True
                result=run_native_app(exe,env,remaining,report.get("host_version"))
                report["native_result"]=result
                report["native_sync_smoke_verified"]=result["native_sync_smoke_verified"]
                report["mailbox_event_verified"]=result["mailbox_event_verified"]
                report["headless_mailbox_roundtrip_verified"]=result.get("headless_mailbox_roundtrip_verified") is True
                report["external_rpc_verified"]=result.get("external_rpc_verified") is True
                report["mcp_roundtrip_verified"]=result.get("mcp_roundtrip_verified") is True
                report["city_mcp_verified"]=result.get("city_mcp_verified") is True
                report["composed_mcp_verified"]=result.get("composed_mcp_verified") is True
                success=result["native_sync_smoke_verified"] and result["config_restored"]
                report["status"]="native_verified" if success else "native_unverified"
    except Exception:
        success=False
    finally:
        if login_attempted:
            try:
                # Only clean up a trial successfully started by this very job.
                # Do not touch a pre-existing or ambiguously assigned entitlement.
                if report["trial_start_ok"]:
                    ok,raw=call([str(MX1),"license","list"],env)
                    report["cleanup_list_ok"]=ok
                    ids=[x for x in TRIAL_IDS if listed_license(raw,x)] if ok else []
                    if len(ids)==1:
                        report["release_attempted"]=True
                        report["release_command_ok"],_=call([str(MX1),"license","release",ids[0]],env)
                        report["post_release_refresh_ok"],_=call([str(MX1),"user","refresh"],env)
                        ok,raw=call([str(MX1),"license","list"],env)
                        report["post_release_list_ok"]=ok
                        if ok:
                            report["post_release_trial_identifier_listed"]=any(listed_license(raw,x) for x in TRIAL_IDS)
                        # Entitlement listing is not authoritative assignment status.
                        # Never infer release or transfer eligibility from these calls.
                    else:
                        report["release_skipped_reason"]="exact_local_trial_identifier_unavailable"
            except Exception:
                report["release_cleanup_error"]=True
            finally:
                report["logout_ok"],_=call([str(MX1),"user","logout"],env)
                success=success and report["logout_ok"]
        print(json.dumps(report,indent=2))
        Path("maxon-trial-runtime-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return 0 if success else 1

if __name__=="__main__":
    raise SystemExit(main())
