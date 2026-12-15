"""Real host smoke; never run against an active artist document."""
import json, os
from pathlib import Path
print("OmniBridge: script entered", flush=True)
import c4d
print("OmniBridge: c4d imported", flush=True)
doc = c4d.documents.BaseDocument()
cube = c4d.BaseObject(c4d.Ocube)
assert cube is not None
doc.InsertObject(cube)
cube[c4d.PRIM_CUBE_LEN] = c4d.Vector(20, 30, 40)
actual = cube[c4d.PRIM_CUBE_LEN]
assert (actual.x, actual.y, actual.z) == (20, 30, 40)
print("OmniBridge: cube readback verified", flush=True)
def present(path):
    value = c4d
    for part in path.split("."):
        value = getattr(value, part, None)
        if value is None:
            return False
    return True
report = {"evidence":"live_headless_host", "version":c4d.GetC4DVersion(), "cube_roundtrip":True,
          "python_symbols":{p:present(p) for p in ["BaseDraw.GetViewportImage","plugins.SceneHookData","utils.Modeling.GetOriginalEdgePoints","plugins.FieldData"]}}
Path(os.environ["OMNIBRIDGE_REPORT"]).write_text(json.dumps(report,indent=2),encoding="utf-8")
