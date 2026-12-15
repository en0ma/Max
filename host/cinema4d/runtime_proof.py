"""Executed only by real licensed c4dpy; create a fresh scene as runtime proof."""
import json
import os
from pathlib import Path

print("OmniBridge: script entered", flush=True)
import c4d
print("OmniBridge: c4d imported", flush=True)

def main():
    nonce=os.environ["OMNI_RUNTIME_NONCE"]
    scene=Path(os.environ["OMNI_RUNTIME_SCENE"])
    doc=c4d.documents.BaseDocument()
    cube=c4d.BaseObject(c4d.Ocube)
    if cube is None:
        raise RuntimeError("cube allocation failed")
    cube.SetName("OmniBridge Runtime Proof "+nonce)
    doc.InsertObject(cube)
    cube[c4d.PRIM_CUBE_LEN]=c4d.Vector(20,30,40)
    actual=cube[c4d.PRIM_CUBE_LEN]
    if (actual.x,actual.y,actual.z)!=(20,30,40):
        raise RuntimeError("cube readback failed")
    print("OmniBridge: cube readback verified", flush=True)
    if not c4d.documents.SaveDocument(doc,str(scene),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("scene save failed")
    report={"evidence":"live_cinema4d_runtime","nonce":nonce,"version":c4d.GetC4DVersion(),
            "pid":os.getpid(),"cube_roundtrip":True,"scene_saved":True}
    Path(os.environ["OMNIBRIDGE_REPORT"]).write_text(json.dumps(report,indent=2),encoding="utf-8")

if __name__=="__main__":
    main()
