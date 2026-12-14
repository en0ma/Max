"""Candidate live native command probe for a dedicated licensed c4dpy process.

Load the locally compiled OmniBridge module before running this script.
Never use this script inside an artist's interactive Cinema 4D session.
The command's asynchronous mailbox event is NOT verified here.
"""
import json
import os
from pathlib import Path
import c4d

def main():
    plugin_id=int(os.environ.get("OMNI_PLUGIN_ID","1000001"))
    destination=Path(os.environ["OMNIBRIDGE_REPORT"])
    report={"evidence":"headless_native_command_probe",
            "version":c4d.GetC4DVersion(),"plugin_found":False,
            "command_returned":False,"mailbox_event_verified":False}
    doc=None
    inserted=False
    old=c4d.documents.GetActiveDocument()
    try:
        plugin=c4d.plugins.FindPlugin(plugin_id,c4d.PLUGINTYPE_COMMAND)
        if plugin is None or plugin.GetName()!="OmniBridge Native Probe":
            return 1
        report["plugin_found"]=True
        doc=c4d.documents.BaseDocument()
        cube=c4d.BaseObject(c4d.Ocube)
        if cube is None:
            return 1
        doc.InsertObject(cube)
        c4d.documents.InsertBaseDocument(doc)
        inserted=True
        c4d.documents.SetActiveDocument(doc)
        report["command_returned"]=bool(c4d.CallCommand(plugin_id))
        # Dispatch success alone cannot prove each internal native assertion.
        # The launcher must separately verify native console markers.
        return 0 if report["command_returned"] else 1
    finally:
        if inserted:
            if old is not None: c4d.documents.SetActiveDocument(old)
            c4d.documents.KillDocument(doc)
        destination.write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    raise SystemExit(main())
