"""One c4dpy process: isolated baseline, then native command. No licensing code."""
import json
import os
from pathlib import Path
import runpy
import tempfile

def main():
    destination=Path(os.environ["OMNIBRIDGE_REPORT"]).resolve()
    here=Path(__file__).resolve().parent
    report={"evidence":"single_process_native_integration",
            "baseline_verified":False,"plugin_found":False,"command_returned":False,"native_completion_verified":False,
            "nonce":os.environ.get("OMNI_NATIVE_NONCE"),"pid":os.getpid(),
            "harness_stage":"baseline","harness_error_type":None,"harness_result":1}
    try:
        with tempfile.TemporaryDirectory(prefix="omni-host-probes-") as d:
            root=Path(d)
            baseline=root/"baseline.json"
            os.environ["OMNIBRIDGE_REPORT"]=str(baseline)
            runpy.run_path(str(here/"smoke.py"))
            data=json.loads(baseline.read_text(encoding="utf-8"))
            report["baseline_verified"]=data.get("evidence")=="live_headless_host" and data.get("cube_roundtrip") is True
            if type(data.get("version")) is int: report["host_version"]=data["version"]
            if not report["baseline_verified"]: return 1
            native=root/"native.json"
            os.environ["OMNIBRIDGE_REPORT"]=str(native)
            report["harness_stage"]="native_command"
            result=1
            try:
                result=runpy.run_path(str(here/"native_smoke.py"))["main"]()
            finally:
                if native.is_file():
                    data=json.loads(native.read_text(encoding="utf-8"))
                    if data.get("evidence")=="headless_native_command_probe":
                        report["plugin_found"]=data.get("plugin_found") is True
                        report["command_returned"]=data.get("command_returned") is True
                        report["native_completion_verified"]=data.get("native_completion_verified") is True
                        report["dispatcher_result_type"]=data.get("dispatcher_result_type")
                        report["native_stage"]=data.get("stage")
                        report["native_error_type"]=data.get("error_type")
                        report["document_disposal"]=data.get("document_disposal")
            report["harness_stage"]="native_complete"
            completed=report["native_completion_verified"] if report["nonce"] is not None else report["command_returned"]
            report["harness_result"]=0 if result==0 and report["plugin_found"] and completed else 1
            if report["harness_result"]==0 and os.environ.get("OMNI_RPC_CLIENT_PYTHON"):
                live=runpy.run_path(str(here/"rpc_lab.py"))["run_live"]
                report["rpc_result"]=live()
                if report["rpc_result"].get("verified") is True:
                    report["mcp_result"]=live(mcp=True)
                    if report["mcp_result"].get("verified") is True and os.environ.get("OMNI_CITY_SCENE"):
                        report["city_result"]=live(mcp=True,city=True)
                        if report["city_result"].get("verified") is True and os.environ.get("OMNI_COMPOSED_SCENE"):
                            report["composed_result"]=live(mcp=True,scene=True)
        return report["harness_result"]
    except Exception as exc:
        report["harness_result"]=1
        name=type(exc).__name__
        report["harness_error_type"]=name if name in ("RuntimeError","TypeError","ValueError","AttributeError","ReferenceError","OSError","SystemError","MemoryError","AssertionError","NotImplementedError","FileNotFoundError","JSONDecodeError") else "OtherException"
        return 1
    finally:
        os.environ["OMNIBRIDGE_REPORT"]=str(destination)
        destination.write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    # c4dpy owns process shutdown. A successful script must return normally,
    # as runtime_proof.py does; do not throw SystemExit(0) into the host.
    if main()!=0:
        raise RuntimeError("OmniBridge integration smoke failed; see report")
    print("OmniBridge: integration harness returned normally",flush=True)
