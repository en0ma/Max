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
            "baseline_verified":False,"plugin_found":False,"command_returned":False,
            "nonce":os.environ.get("OMNI_NATIVE_NONCE"),"pid":os.getpid()}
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
            result=runpy.run_path(str(here/"native_smoke.py"))["main"]()
            data=json.loads(native.read_text(encoding="utf-8"))
            if data.get("evidence")=="headless_native_command_probe":
                report["plugin_found"]=data.get("plugin_found") is True
                report["command_returned"]=data.get("command_returned") is True
            return 0 if result==0 and report["plugin_found"] and report["command_returned"] else 1
    finally:
        os.environ["OMNIBRIDGE_REPORT"]=str(destination)
        destination.write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    raise SystemExit(main())
