"""Live native command probe for a dedicated disposable c4dpy process.

Never use inside an artist's interactive session. Document disposal is owned
by process shutdown; do not restore a potentially invalid headless document.
The asynchronous mailbox event is verified separately by the launcher.
"""
import json
import os
import re
from pathlib import Path
import c4d

ERROR_TYPES=("RuntimeError","TypeError","ValueError","AttributeError","ReferenceError",
             "OSError","SystemError","MemoryError","AssertionError","NotImplementedError")

def main():
    plugin_id=int(os.environ.get("OMNI_PLUGIN_ID","1000001"))
    destination=Path(os.environ["OMNIBRIDGE_REPORT"])
    report={"evidence":"headless_native_command_probe",
            "version":c4d.GetC4DVersion(),"plugin_found":False,
            "command_returned":False,"native_completion_verified":False,"mailbox_event_verified":False,
            "stage":"plugin_lookup","error_type":None,
            "document_disposal":"dedicated_process_shutdown"}
    try:
        plugin=c4d.plugins.FindPlugin(plugin_id,c4d.PLUGINTYPE_COMMAND)
        if plugin is None or plugin.GetName()!="OmniBridge Native Probe":
            return 1
        report["plugin_found"]=True
        report["stage"]="document_create"
        doc=c4d.documents.BaseDocument()
        cube=c4d.BaseObject(c4d.Ocube)
        if cube is None:
            return 1
        nonce=os.environ.get("OMNI_NATIVE_NONCE")
        if nonce is not None and not re.fullmatch(r"[0-9a-f]{32}",nonce):
            raise ValueError("invalid native challenge")
        challenge="OmniBridge Native Challenge "+nonce if nonce is not None else None
        if challenge is not None: cube.SetName(challenge)
        doc.InsertObject(cube)
        report["stage"]="document_insert"
        # InsertBaseDocument implicitly activates the document (Maxon SDK).
        c4d.documents.InsertBaseDocument(doc)
        report["stage"]="command_dispatch"
        returned=c4d.CallCommand(plugin_id)
        report["command_returned"]=bool(returned)
        report["dispatcher_result_type"]=type(returned).__name__ if type(returned).__name__ in ("bool","NoneType","int") else "other"
        report["stage"]="command_complete"
        if challenge is not None:
            report["stage"]="completion_readback"
            report["native_completion_verified"]=cube.GetName()==challenge+" [native completed]"
            return 0 if report["native_completion_verified"] else 1
        return 0 if report["command_returned"] else 1
    except Exception as exc:
        name=type(exc).__name__
        report["error_type"]=name if name in ERROR_TYPES else "OtherException"
        return 1
    finally:
        # Preserve all partial evidence before c4dpy owns final document disposal.
        destination.write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    raise SystemExit(main())
