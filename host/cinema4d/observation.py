"""Bounded evaluated scene observations, using a disposable document clone.

Cache objects are ephemeral; never expose their pointers or pretend they have
persistent handles. Bounds are local to each evaluated mesh, not world bounds.
A single evaluated frame is not evidence of deterministic simulation replay.
"""
import hashlib
import json
import math
from host.cinema4d.external_editor import Rejected,observed_state,vec
MAX_NODES=4096
MAX_POINTS=1_000_000
MAX_POLYGONS=1_000_000

def evaluate_geometry(editor,ident,frame):
    editor.check()
    if editor.transaction is not None: raise Rejected("evaluate at a committed boundary")
    c4d=editor.c4d
    editor.locate(ident)
    before=observed_state(editor.doc,c4d)
    clone=editor.doc.GetClone(c4d.COPYFLAGS_NONE)
    if clone is None:raise RuntimeError("evaluation clone failed")
    source=editor.locate(ident,doc=clone)
    fps=clone.GetFps()
    if not 1<=fps<=1000:raise Rejected("invalid document FPS")
    clone.SetTime(c4d.BaseTime(frame,fps))
    if clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE) is False:
        raise RuntimeError("scene evaluation failed")
    leaves=[];nodes=0;points=0;polygons=0
    def visit(obj,depth,origin):
        nonlocal nodes,points,polygons
        if depth>64 or nodes>=MAX_NODES:raise Rejected("evaluated hierarchy limit")
        nodes+=1
        # Deformation replaces the generator/source geometry where available.
        deformed=obj.GetDeformCache()
        generated=None if deformed is not None else obj.GetCache()
        cache=deformed if deformed is not None else generated
        if cache is not None:
            while cache is not None:
                visit(cache,depth+1,"deform_cache" if deformed is not None else "generator_cache")
                cache=cache.GetNext()
            return
        if isinstance(obj,c4d.PointObject):
            count=obj.GetPointCount()
            n_poly=obj.GetPolygonCount() if isinstance(obj,c4d.PolygonObject) else 0
            points+=count;polygons+=n_poly
            if count<0 or n_poly<0 or points>MAX_POINTS or polygons>MAX_POLYGONS:raise Rejected("evaluated geometry budget")
            coords=[vec(p) for p in obj.GetAllPoints()]
            if len(coords)!=count or any(not math.isfinite(v) for p in coords for v in p):raise RuntimeError("invalid evaluated points")
            faces=[]
            if isinstance(obj,c4d.PolygonObject):
                faces=[[p.a,p.b,p.c,p.d] for p in obj.GetAllPolygons()]
                if len(faces)!=n_poly or any(not 0<=i<count for f in faces for i in f):raise RuntimeError("invalid evaluated polygons")
            bounds={"minimum":[min(p[i] for p in coords) for i in range(3)],"maximum":[max(p[i] for p in coords) for i in range(3)]} if coords else None
            leaves.append({"type":obj.GetType(),"origin":origin,"points":count,"polygons":n_poly,
                "local_bounds":bounds,"geometry_sha256":hashlib.sha256(json.dumps([coords,faces],separators=(",",":"),allow_nan=False).encode()).hexdigest()})
        child=obj.GetDown()
        while child is not None:
            visit(child,depth+1,origin)
            child=child.GetNext()
    visit(source,0,"source")
    if observed_state(editor.doc,c4d)!=before:raise RuntimeError("evaluation changed source scene")
    return {"object_id":ident,"frame":frame,"fps":fps,"points":points,"polygons":polygons,
            "evaluated_nodes":nodes,"geometry":leaves,"simulation_replay_verified":False}
