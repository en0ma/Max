"""Bounded evaluated scene observations, using a disposable document clone.

Cache objects are ephemeral; never expose their pointers or pretend they have
persistent handles. Bounds are local to each evaluated mesh, not world bounds.
A single evaluated frame is not evidence of deterministic simulation replay.
"""
import hashlib
import json
import math
from host.cinema4d.external_editor import Rejected,observed_state,vec
from host.cinema4d.external_document import matrix
MAX_NODES=4096
MAX_POINTS=1_000_000
MAX_POLYGONS=1_000_000
MAX_SAMPLE_FRAMES=8
MAX_SAMPLE_NODES=8192
MAX_SAMPLE_POINTS=2_000_000
MAX_SAMPLE_POLYGONS=2_000_000

def evaluate_geometry(editor,ident,frame,*,limits=None,include_transform=False):
    node_limit,point_limit,polygon_limit=(MAX_NODES,MAX_POINTS,MAX_POLYGONS)
    if limits is not None:
        node_limit,point_limit,polygon_limit=(min(a,b) for a,b in zip(limits,(node_limit,point_limit,polygon_limit)))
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
    result=observe_cache(c4d,source,(node_limit,point_limit,polygon_limit))
    if observed_state(editor.doc,c4d)!=before:raise RuntimeError("evaluation changed source scene")
    result.update(object_id=ident,frame=frame,fps=fps,simulation_replay_verified=False)
    if include_transform:
        transform=list(matrix(source.GetMg()))
        if len(transform)!=12 or any(not math.isfinite(v) for v in transform):
            raise RuntimeError("invalid evaluated transform")
        result["source_global_matrix"]=transform
    return result


def observe_cache(c4d,source,limits):
    node_limit,point_limit,polygon_limit=limits
    leaves=[];nodes=0;points=0;polygons=0
    def visit(obj,depth,origin):
        nonlocal nodes,points,polygons
        if depth>64 or nodes>=node_limit:raise Rejected("evaluated hierarchy limit")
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
            if count<0 or n_poly<0 or points>point_limit or polygons>polygon_limit:raise Rejected("evaluated geometry budget")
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
    return {"points":points,"polygons":polygons,"evaluated_nodes":nodes,"geometry":leaves}


def sample_sequential_geometry(editor,ident,first,last,*,warmup_first=None):
    """Compare two consecutive-frame replays from equivalent fresh clones.

    This verifies repeatability of observed geometry/matrices in this bounded
    interval, not solver correctness, cache baking, or every simulation state.
    """
    from host.cinema4d.external_editor import topology
    editor.check()
    if editor.transaction is not None:raise Rejected("evaluate at a committed boundary")
    if type(first) is not int or type(last) is not int or not -100000<=first<=last<=100000 or last-first>=16:
        raise Rejected("sequential evaluation frame budget")
    explicit_warmup=warmup_first is not None
    start=warmup_first if explicit_warmup else first
    if type(start) is not int or not -100000<=start<=first or first-start>16:
        raise Rejected("sequential evaluation warm-up budget")
    c4d=editor.c4d;editor.locate(ident)
    before=observed_state(editor.doc,c4d);expected_topology=topology(editor.doc)
    fps=editor.doc.GetFps()
    if not 1<=fps<=1000:raise Rejected("invalid document FPS")
    runs=[];totals=[0,0,0]
    for repeat in range(2):
        clone=editor.doc.GetClone(c4d.COPYFLAGS_NONE)
        if clone is None or clone is editor.doc or topology(clone)!=expected_topology:
            raise RuntimeError("invalid sequential evaluation clone")
        source=editor.locate(ident,doc=clone);samples=[]
        for frame in range(start,last+1):
            limits=tuple(min(maximum,budget-used) for maximum,budget,used in zip(
                (MAX_NODES,MAX_POINTS,MAX_POLYGONS),(MAX_SAMPLE_NODES,MAX_SAMPLE_POINTS,MAX_SAMPLE_POLYGONS),totals))
            if min(limits)<1:raise Rejected("sequential aggregate evaluation budget")
            clone.SetTime(c4d.BaseTime(frame,fps))
            if clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE) is False:
                raise RuntimeError("sequential evaluation failed")
            if topology(clone)!=expected_topology:raise RuntimeError("sequential evaluated topology changed")
            result=observe_cache(c4d,source,limits)
            for i,k in enumerate(("evaluated_nodes","points","polygons")):totals[i]+=result[k]
            transform=list(matrix(source.GetMg()))
            if len(transform)!=12 or any(not math.isfinite(v) for v in transform):
                raise RuntimeError("invalid sequential transform")
            fingerprint=hashlib.sha256(json.dumps(result["geometry"],sort_keys=True,
                separators=(",",":"),allow_nan=False).encode()).hexdigest()
            samples.append({"frame":frame,"geometry_sha256":fingerprint,"points":result["points"],
                "polygons":result["polygons"],"source_global_matrix":transform})
        runs.append(samples)
    if observed_state(editor.doc,c4d)!=before:raise RuntimeError("sequential evaluation changed source scene")
    mismatches=[a["frame"] for a,b in zip(*runs) if a!=b]
    skip=first-start
    result={"object_id":ident,"fps":fps,"first":first,"last":last,"samples":runs[0][skip:],
            "comparison_samples":runs[1][skip:],"mismatched_frames":[f for f in mismatches if f>=first],
            "observed_replay_matches":not mismatches,"evaluation_mode":"two_sequential_clone_passes",
            "simulation_solver_verified":False,"cache_bake_verified":False}
    if explicit_warmup:
        result.update(warmup_first=start,warmup_frames=skip,
            warmup_mismatched_frames=[f for f in mismatches if f<first])
    return result


def sample_evaluated_geometry(editor,ident,frames):
    """Independent frame observations, not sequential simulation or bake.

    Each frame evaluates a fresh clone, with both per-frame and aggregate
    work limits. Only compact summaries leave the owner thread.
    """
    editor.check()
    if editor.transaction is not None:raise Rejected("evaluate at a committed boundary")
    if (type(frames) is not list or not 1<=len(frames)<=MAX_SAMPLE_FRAMES or
        any(type(frame) is not int or not -100000<=frame<=100000 for frame in frames) or
        any(a>=b for a,b in zip(frames,frames[1:]))):
        raise Rejected("sample frames must be strictly increasing")
    nodes=points=polygons=0
    samples=[]
    for frame in frames:
        result=evaluate_geometry(editor,ident,frame,include_transform=True,
            limits=(MAX_SAMPLE_NODES-nodes,MAX_SAMPLE_POINTS-points,MAX_SAMPLE_POLYGONS-polygons))
        nodes+=result["evaluated_nodes"];points+=result["points"];polygons+=result["polygons"]
        # Fingerprint includes each leaf's local bounds, topology and geometry
        # digest, but not the selected source object's evaluated transform.
        geometry_hash=hashlib.sha256(json.dumps(result["geometry"],sort_keys=True,
            separators=(",",":"),allow_nan=False).encode()).hexdigest()
        samples.append({"frame":frame,"points":result["points"],"polygons":result["polygons"],
                        "evaluated_nodes":result["evaluated_nodes"],"mesh_leaves":len(result["geometry"]),
                        "geometry_sha256":geometry_hash,"source_global_matrix":result["source_global_matrix"]})
    return {"object_id":ident,"fps":editor.doc.GetFps(),"samples":samples,
            "total_evaluated_nodes":nodes,"total_points":points,"total_polygons":polygons,
            "evaluation_mode":"independent_document_clones","simulation_replay_verified":False}


MAX_JOINTS=128

def sample_joint_pose(editor,ident,frames):
    """Sample an editable joint-only hierarchy; not skinning/IK evidence."""
    from host.cinema4d.external_document import inventory
    from host.cinema4d.external_editor import topology
    editor.check()
    if editor.transaction is not None:raise Rejected("evaluate at a committed boundary")
    if (type(frames) is not list or not 1<=len(frames)<=MAX_SAMPLE_FRAMES or
        any(type(f) is not int or not -100000<=f<=100000 for f in frames) or
        any(a>=b for a,b in zip(frames,frames[1:]))):raise Rejected("sample frames must be strictly increasing")
    c4d=editor.c4d
    root=editor.locate(ident)
    if root.GetType()!=getattr(c4d,"Ojoint",None):raise Rejected("joint root required")
    rows,_,_=inventory(editor.doc)
    root_index=next(i for i,(obj,_) in enumerate(rows) if obj==root)+1
    selected=[];included=set()
    for obj,row in rows:
        if row["id"]!=root_index and row["parent"] not in included:continue
        if obj.GetType()!=c4d.Ojoint:raise Rejected("joint-only subtree required")
        if len(selected)>=MAX_JOINTS:raise Rejected("joint sample budget")
        included.add(row["id"])
        selected.append((row["id"],row["parent"] if row["parent"] in included else 0))
    before=observed_state(editor.doc,c4d);expected_topology=topology(editor.doc)
    fps=editor.doc.GetFps()
    if not 1<=fps<=1000:raise Rejected("invalid document FPS")
    samples=[]
    for frame in frames:
        clone=editor.doc.GetClone(c4d.COPYFLAGS_NONE)
        if clone is None:raise RuntimeError("joint sample clone failed")
        clone.SetTime(c4d.BaseTime(frame,fps))
        if clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE) is False:
            raise RuntimeError("joint evaluation failed")
        if topology(clone)!=expected_topology:raise RuntimeError("evaluated joint topology changed")
        clone_rows,_,_=inventory(clone);joints=[]
        for index,parent in selected:
            obj,_=clone_rows[index-1]
            transform=list(matrix(obj.GetMg()))
            if len(transform)!=12 or any(not math.isfinite(v) for v in transform):raise RuntimeError("invalid joint matrix")
            joints.append({"object_id":editor.oid(editor.object_order[index-1]),
                "parent_id":editor.oid(editor.object_order[parent-1]) if parent else "",
                "global_matrix":transform})
        samples.append({"frame":frame,"joints":joints})
    if observed_state(editor.doc,c4d)!=before:raise RuntimeError("joint observation changed source scene")
    return {"object_id":ident,"fps":fps,"joint_count":len(selected),"samples":samples,
            "evaluation_mode":"independent_document_clones","skin_deformation_verified":False}


MAX_MOGRAPH_CLONES=4096

def observe_mograph_clones(editor,ident,frame,offset,limit):
    """Observe native MoData, not persistent clone IDs or world-space bounds."""
    editor.check()
    if editor.transaction is not None:raise Rejected("evaluate at a committed boundary")
    if (type(frame) is not int or not -100000<=frame<=100000 or type(offset) is not int or
        not 0<=offset<=MAX_MOGRAPH_CLONES or type(limit) is not int or not 1<=limit<=128):
        raise Rejected("invalid MoGraph observation bounds")
    c4d=editor.c4d
    source=editor.locate(ident)
    if source.GetType()!=getattr(c4d,"Omgcloner",None):raise Rejected("reviewed cloner required")
    before=observed_state(editor.doc,c4d)
    clone=editor.doc.GetClone(c4d.COPYFLAGS_NONE)
    if clone is None:raise RuntimeError("MoGraph clone failed")
    cloner=editor.locate(ident,doc=clone)
    fps=clone.GetFps()
    if not 1<=fps<=1000:raise Rejected("invalid document FPS")
    clone.SetTime(c4d.BaseTime(frame,fps))
    if clone.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE) is False:
        raise RuntimeError("MoGraph evaluation failed")
    mograph=getattr(getattr(c4d,"modules",None),"mograph",None)
    if mograph is None:
        from c4d.modules import mograph
    data=mograph.GeGetMoData(cloner)
    if data is None:raise Rejected("evaluated MoData unavailable")
    count=data.GetCount()
    if type(count) is not int or not 0<=count<=MAX_MOGRAPH_CLONES:raise Rejected("MoGraph clone budget")
    native=data.GetArray(c4d.MODATA_MATRIX)
    if native is None or len(native)!=count:raise RuntimeError("MoGraph matrix count mismatch")
    matrices=[list(matrix(item)) for item in native]
    if any(len(item)!=12 or any(not math.isfinite(v) for v in item) for item in matrices):
        raise RuntimeError("invalid MoGraph clone matrix")
    if observed_state(editor.doc,c4d)!=before:raise RuntimeError("MoGraph observation changed source scene")
    return {"object_id":ident,"frame":frame,"fps":fps,"count":count,
            "matrix_sha256":hashlib.sha256(json.dumps(matrices,separators=(",",":"),allow_nan=False).encode()).hexdigest(),
            "clones":[{"index":i,"matrix":matrices[i]} for i in range(offset,min(offset+limit,count))],
            "next_offset":offset+limit if offset+limit<count else None,
            "coordinate_space":"native_modata_matrix","persistent_clone_handles":False,
            "simulation_replay_verified":False}
