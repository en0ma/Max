"""One bounded interactive first-run login experiment. Never log terminal output.

Use the vendor's real console menu, not licensing CLI flags. No trial start,
device changes, explicit reassignment, or repeated credential submissions.
"""
import json
import os
from pathlib import Path
import queue
import re
import tempfile
import threading
import time
from host.cinema4d.license_lab import MX1, call, listed_license
from host.cinema4d.trial_lab import TRIAL_IDS, console_categories, run_host
from host.cinema4d.existing_host import assess

ANSI=re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
MENU=re.compile(r"(?im)^\s*[\[(]?\s*(\d{1,2})\s*(?:[\])\].:\-]|\s)\s*(?:license(?:model)?::)?maxon\s*account\b")
EMAIL=re.compile(r"(?i)(?:account\s+)?(?:e-?mail(?:\s+address)?|user\s*name)(?:\s*\[[^\]\r\n]*\])?\s*:\s*$")
PASSWORD=re.compile(r"(?i)(?:account\s+)?password(?:\s*\[[^\]\r\n]*\])?\s*:\s*$")
SELECT=re.compile(r"(?i)(?:please\s+select|enter\s+the\s+license\s+method|select\s+licen[cs](?:e|ing)\s+method|choose\s+licen[cs]e)\s*[:?]?\s*$")
DENIAL=re.compile(r"(?i)(?:invalid\s+(?:password|credentials)|authentication\s+failed|login\s+failed|no\s+license|license\s+(?:not\s+found|unavailable)|not\s+licensed)")
OTHER=re.compile(r"(?i)(?:please\s+choose\s+one\s+of\s+the\s+following\s+options|select\s+(?:a\s+)?license\s+type|assign\s+(?:a\s+)?license|transfer\s+(?:a\s+)?license|verification\s+code|two.factor|captcha)\s*[:?]?\s*$")

class PromptFlow:
    def __init__(self):
        self.buffer=""
        self.stage="menu"
        self.report={"menu_seen":False,"account_option_seen":False,"account_option_sent":False,
                     "email_prompt_seen":False,"email_sent":False,"password_prompt_seen":False,
                     "password_sent":False,"license_selection_required":False,"denial_seen":False}
    def halt(self):
        self.stage="stopped"
        self.buffer=""
        return ("stop",None)
    def feed(self,chunk):
        if self.stage=="stopped":
            return ("stop",None)
        self.buffer=(self.buffer+chunk)[-32768:]
        text=ANSI.sub("",self.buffer).replace("\r","\n")
        if DENIAL.search(text):
            self.report["denial_seen"]=True
            return self.halt()
        if OTHER.search(text):
            self.report["license_selection_required"]=True
            return self.halt()
        # A prompt from an earlier stage means the vendor is asking again.
        # Stop instead of retrying credentials or guessing another menu choice.
        if self.stage!="menu" and SELECT.search(text):
            return self.halt()
        if self.stage in ("password","result") and EMAIL.search(text):
            return self.halt()
        if self.stage=="menu":
            if SELECT.search(text):
                self.report["menu_seen"]=True
                matches=set(MENU.findall(text))
                if len(matches)==1:
                    self.report["account_option_seen"]=True
                    self.stage="email"; self.buffer=""
                    return ("menu",matches.pop())
            if EMAIL.search(text):
                self.report["email_prompt_seen"]=True
                self.stage="password"; self.buffer=""
                return ("email",None)
        elif self.stage=="email" and EMAIL.search(text):
            self.report["email_prompt_seen"]=True
            self.stage="password"; self.buffer=""
            return ("email",None)
        elif self.stage=="password" and PASSWORD.search(text):
            self.report["password_prompt_seen"]=True
            self.stage="result"; self.buffer=""
            return ("password",None)
        elif self.stage=="result" and PASSWORD.search(text):
            return self.halt()
        return None
    def sent(self,action):
        self.report[{"menu":"account_option_sent","email":"email_sent","password":"password_sent"}[action]]=True

def assess_prompt_report(status,return_code,data,tail,native):
    ok=status=="exited" and return_code==0
    if native:
        result=assess(ok,data,ANSI.sub("",tail).encode("utf-8"),{"status":status,"return_code":return_code})
        return {k:v for k,v in result.items() if k!="diagnostics"}
    return {"baseline_verified":bool(ok and data.get("evidence")=="live_headless_host" and data.get("cube_roundtrip") is True)}

DEFAULT_HOST_TIMEOUT_SECONDS=1800
MAX_HOST_TIMEOUT_SECONDS=1800

def host_timeout_seconds(env):
    timeout=int(env.get("OMNI_HOST_TIMEOUT_SECONDS",str(DEFAULT_HOST_TIMEOUT_SECONDS)))
    if not 180<=timeout<=MAX_HOST_TIMEOUT_SECONDS:
        raise ValueError("host timeout outside supported range")
    return timeout

def run_prompt(exe,script,env,account,destination,timeout=DEFAULT_HOST_TIMEOUT_SECONDS,*,native=False):
    from winpty import PtyProcess
    flow=PromptFlow()
    report={"status":"not_started","baseline_verified":False,"return_code":None,
            "script_entered":False,"c4d_imported":False,"cube_readback":False,"report_present":False}
    report["host_timeout_seconds"]=timeout
    began=time.monotonic()
    proc=None
    chunks=queue.Queue(maxsize=128)
    stop=threading.Event()
    tail=""
    config=exe.parent/"resource"/"config.txt"
    original=config.read_bytes()
    updated=re.sub(rb"(?m)^[ \t]*g_hideaccountmode[ \t]*=.*$",b"",original)
    def reader():
        try:
            while not stop.is_set():
                chunk=proc.read(4096)
                if not chunk: break
                while not stop.is_set():
                    try: chunks.put(chunk,timeout=.2); break
                    except queue.Full: pass
        except Exception:
            pass
        finally:
            try: chunks.put(None,timeout=.2)
            except queue.Full: pass
    try:
        config.write_bytes(updated+b"\r\ng_hideaccountmode=false\r\n")
        args=[str(exe),str(script)]
        if native: args.append("g_additionalModulePath="+env["g_additionalModulePath"])
        proc=PtyProcess.spawn(args,cwd=str(exe.parent),
                              env={**env,"OMNIBRIDGE_REPORT":str(destination)},dimensions=(40,160))
        thread=threading.Thread(target=reader,daemon=True); thread.start()
        report["status"]="running"
        deadline=time.monotonic()+timeout
        exited_at=None
        while time.monotonic()<deadline:
            if not proc.isalive():
                if exited_at is None: exited_at=time.monotonic()
                if time.monotonic()-exited_at>=2: break
            try: chunk=chunks.get(timeout=.25)
            except queue.Empty:
                continue
            if chunk is None: break
            tail=(tail+chunk)[-65536:]
            action=flow.feed(chunk)
            if not proc.isalive():
                if action and action[0]=="stop": report["status"]="stopped_at_unhandled_or_denied_prompt"
                elif action: report["unanswered_prompt_at_exit"]=True
                continue
            if action:
                kind,value=action
                if kind=="stop":
                    report["status"]="stopped_at_unhandled_or_denied_prompt"; break
                if kind=="email": value=account[0]
                elif kind=="password": value=account[1]
                proc.write(value+"\r")
                flow.sent(kind)
        if report["status"]=="running":
            report["status"]="timed_out" if proc.isalive() else "exited"
        if not proc.isalive():
            report["return_code"]=proc.exitstatus
        report["report_present"]=destination.is_file()
        if report["report_present"]:
            data=json.loads(destination.read_text(encoding="utf-8"))
            if not isinstance(data,dict): raise ValueError("invalid host report")
            report.update(assess_prompt_report(report["status"],report["return_code"],data,tail,native))
    except Exception:
        report["status"]="probe_failed"
    finally:
        stop.set()
        if proc is not None:
            try:
                if proc.isalive() and not proc.terminate(force=True): report["termination_failed"]=True
            except Exception: report["termination_failed"]=True
        config.write_bytes(original)
        report["config_restored"]=config.read_bytes()==original
        report["elapsed_seconds"]=round(time.monotonic()-began,2)
        report.update(flow.report)
        cleaned=ANSI.sub("",tail)
        report.update(console_categories(cleaned))
        report["denial_seen"]=report["denial_seen"] or bool(DENIAL.search(cleaned))
        report["license_selection_required"]=report["license_selection_required"] or bool(OTHER.search(cleaned))
        report["repl_prompt_seen"]=bool(re.search(r"(?m)^\s*>>>\s*$",cleaned))
        report["console_characters"]=len(tail)
        for key,marker in (("script_entered","script entered"),("c4d_imported","c4d imported"),("cube_readback","cube readback verified")):
            report[key]="OmniBridge: "+marker in tail
    return report

def should_probe_existing_session(first):
    """One normal launch only; never resend credentials or override a denial."""
    return (first.get("status")=="exited" and first.get("return_code")==0
            and first.get("password_sent") is True and first.get("config_restored") is True
            and first.get("report_present") is False and first.get("script_entered") is False
            and not any(first.get(k) for k in ("denial_seen","license_error",
                "license_selection_required","unanswered_prompt_at_exit","termination_failed",
                "python_traceback","plugin_error")))

def probe_existing_session(exe,script,env,destination,timeout,*,native):
    env={**env,"OMNI_CAPTURE_STARTUP_LOG":"true"}
    ok,data,raw,diag=run_host(exe,str(script),env,destination,existing_license=True,timeout=timeout)
    result=assess_prompt_report(diag["status"],diag["return_code"],data,
                                raw.decode("utf-8",errors="replace"),native)
    if not ok:
        result["baseline_verified"]=False
        if native: result["native_sync_smoke_verified"]=False
    return {**result,"diagnostics":diag}

def run_phases(exe,env,account,root,timeout,module,report):
    """Prove a stock host before exposing it to our additional module."""
    env={k:v for k,v in env.items() if k!="g_additionalModulePath"}
    script=Path(__file__).resolve().with_name("smoke.py")
    began=time.monotonic()
    report["native_attempted"]=False
    report["existing_session_attempted"]=False
    try:
        first=run_prompt(exe,script,env,account,root/"report.json",timeout=timeout,native=False)
        report.update(first)
        report["first_process"]=dict(first)
        remaining=int(timeout-(time.monotonic()-began))
        if should_probe_existing_session(first) and remaining>=1:
            report["existing_session_attempted"]=True
            follow=probe_existing_session(exe,script,env,root/"existing.json",remaining,native=False)
            report["existing_session"]=follow
            report["baseline_verified"]=follow["baseline_verified"]
            for k in ("status","return_code","report_present","script_entered","c4d_imported","cube_readback"):
                if k in follow["diagnostics"]: report[k]=follow["diagnostics"][k]
        report["stock_host_verified"]=bool(report["baseline_verified"] and report.get("status")=="exited"
                                            and report.get("return_code")==0 and report.get("config_restored")
                                            and not report.get("termination_failed"))
        remaining=int(timeout-(time.monotonic()-began))
        if module is not None and report["stock_host_verified"] and remaining>=1:
            report["native_attempted"]=True
            native_env={**env,"g_additionalModulePath":str(module)}
            native_script=script.with_name("integration_smoke.py")
            result=probe_existing_session(exe,native_script,native_env,root/"native.json",remaining,native=True)
            report["native_process"]=result
            for k in ("native_plugin_found","native_command_returned","native_markers",
                      "native_sync_smoke_verified","mailbox_event_verified"):
                if k in result: report[k]=result[k]
    finally:
        report["total_host_elapsed_seconds"]=round(time.monotonic()-began,2)

def main():
    env=os.environ.copy()
    account=tuple(env.pop(k,"") for k in ("MAXON_EMAIL","MAXON_PASSWORD"))
    for k in ("MAXON_EMAIL","MAXON_PASSWORD"): os.environ.pop(k,None)
    report={"evidence":"interactive_first_run_login","release_ok":None,"logout_ok":None,
            "trial_start_attempted":False,"explicit_assignment_attempted":False,"baseline_verified":False,
            "native_requested":env.get("OMNI_RUN_NATIVE")=="true","native_sync_smoke_verified":False}
    try:
        if env.get("OMNI_AUTHORIZED_DEVICE")!="true": raise ValueError("authorization required")
        if not all(account) or any(any(ord(c)<32 for c in x) for x in account):
            raise ValueError("invalid credentials")
        exe=Path(env["OMNI_C4DPY"]).resolve(strict=True)
        timeout=host_timeout_seconds(env)
        report["host_timeout_seconds"]=timeout
        native=report["native_requested"]
        env.pop("g_additionalModulePath",None)
        if native:
            module=Path(env["OMNI_MODULE_PATH"]).resolve(strict=True)
            if not module.is_dir() or not list(module.rglob("omnibridge_probe*.xdl64")):
                raise ValueError("compiled module missing")
        else:
            module=None
        with tempfile.TemporaryDirectory(prefix="omni-prompt-") as tmp:
            run_phases(exe,env,account,Path(tmp),timeout,module,report)
    except Exception:
        report["status"]="preflight_or_probe_failed"
    finally:
        # Local cleanup only, after sending credentials to the vendor prompt.
        # If exact entitlement is ambiguous, do not guess which seat to release.
        if report.get("password_sent") and MX1.is_file():
            try:
                login,_=call([str(MX1),"user","login","-u",account[0],"-p",account[1]],env)
                report["cleanup_login_ok"]=login
                if login:
                    ok,raw=call([str(MX1),"license","list"],env)
                    ids=[x for x in TRIAL_IDS+("net.maxon.license.app.cinema4d-release~commercial","net.maxon.license.app.bundle_maxonone-release~commercial") if listed_license(raw,x)]
                    if ok and len(ids)==1:
                        report["release_ok"],_=call([str(MX1),"license","release",ids[0]],env)
                    else: report["cleanup_entitlement_ambiguous"]=True
            finally:
                report["logout_ok"],_=call([str(MX1),"user","logout"],env)
        print(json.dumps(report,indent=2))
        Path("interactive-login-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    verified=report["baseline_verified"] and report.get("status")=="exited" and report.get("return_code")==0 and report.get("config_restored") and not report.get("termination_failed")
    if report["native_requested"]: verified=verified and report["native_sync_smoke_verified"]
    return 0 if verified and report.get("release_ok") and report.get("logout_ok") else 1

if __name__=="__main__": raise SystemExit(main())
