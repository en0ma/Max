"""Trusted local external C4D inspection and managed-copy adoption.

Load only explicitly trusted files. Cinema 4D loaders/plugins are not a
sandbox. Arbitrary imported scene objects are inspectable, not automatically
authorized for native mutation. The original file is never saved over.
"""
from pathlib import Path
import math
from host.cinema4d.sessions import digest
from capability_registry.scene_catalog import SCENE_LIMIT,VECTOR_CODECS,SCALAR_PARAMETERS

MAX_FILE=512*1024*1024
MAX_INSPECT_NODES=4096

def load_external(c4d,path):
    path=Path(path)
    if path.is_symlink() or path.suffix.lower()!=".c4d" or not path.is_file() or not 0<path.stat().st_size<=MAX_FILE:
        raise ValueError("trusted local C4D file required")
    path=path.resolve(strict=True)
    sha=digest(path)
    doc=c4d.documents.LoadDocument(str(path),c4d.SCENEFILTER_OBJECTS|c4d.SCENEFILTER_MATERIALS,None)
    if doc is None or digest(path)!=sha: raise RuntimeError("external load failed or source changed")
    return doc,sha

def inventory(doc):
    rows=[]; top=[]
    def walk(node,parent,depth):
        if depth>64: raise ValueError("external hierarchy depth limit")
        while node is not None:
            if len(rows)>=MAX_INSPECT_NODES: raise ValueError("external object limit")
            ident=len(rows)+1
            name=node.GetName()
            if not isinstance(name,str) or len(name)>4096: raise ValueError("external object name limit")
            rows.append((node,{"id":ident,"parent":parent,"name":name,"type":node.GetType(),
                                "tags":[tag.GetType() for tag in node.GetTags()],"tracks":len(node.GetCTracks())}))
            if not parent: top.append(node)
            child=node.GetDown()
            if child is not None: walk(child,ident,depth+1)
            node=node.GetNext()
    walk(doc.GetFirstObject(),0,0)
    materials=doc.GetMaterials()
    if len(materials)>MAX_INSPECT_NODES: raise ValueError("external material limit")
    return rows,top,[{"name":m.GetName(),"type":m.GetType()} for m in materials]

def inspect_external(c4d,path):
    doc,sha=load_external(c4d,path)
    rows,_,materials=inventory(doc)
    return {"source_sha256":sha,"fps":doc.GetFps(),"objects":[row for _,row in rows],
            "materials":materials,"editable":False}

def quantized(value,minimum,maximum,factor):
    if type(value) not in (int,float) or not math.isfinite(value): raise ValueError("nonfinite imported value")
    raw=value*factor
    n=round(raw)
    if not minimum<=n<=maximum or not math.isclose(raw,n,rel_tol=0,abs_tol=1e-6):
        raise ValueError("imported value outside reviewed wire representation")
    return n

def vector(v,kind):
    codec=VECTOR_CODECS[kind]
    return tuple(quantized(x,codec["minimum"],codec["maximum"],codec["factor"]) for x in (v.x,v.y,v.z))

def matrix(m):
    return tuple(v for col in (m.off,m.v1,m.v2,m.v3) for v in (col.x,col.y,col.z))

def plan_adoption(c4d,doc):
    rows,top,materials=inventory(doc)
    if materials or doc.GetFps()!=24 or doc.GetCTracks():
        raise ValueError("editable external import requires 24 fps, no materials or document animation")
    if not rows or len(rows)>min(256,SCENE_LIMIT-4): raise ValueError("editable external object limit")
    # First editable subset. Preserve the loaded copy rather than reconstruct
    # primitives and silently discard untracked parameters.
    kinds={c4d.Onull:1,c4d.Ocube:2,c4d.Osphere:3}
    expected={}; names={}; matrices={}
    depths={}
    for obj,row in rows:
        ident,parent=row["id"],row["parent"]
        kind=kinds.get(row["type"])
        depths[ident]=depths.get(parent,0)+1
        if depths[ident]>16 or kind is None or row["tracks"] or any(t!=c4d.Tphong for t in row["tags"]) or obj.GetUserDataContainer():
            raise ValueError("unsupported external object, tag, animation or user data")
        entry={"kind":kind,"parent":parent,"position":vector(obj.GetRelPos(),"position3"),
               "rotation_mrad":vector(obj.GetRelRot(),"rotation3"),"scale_permille":vector(obj.GetRelScale(),"scale3"),"dimensions":None}
        if kind==2:
            v=obj[c4d.PRIM_CUBE_LEN]
            entry["dimensions"]=tuple(quantized(x,1,10000,1) for x in (v.x,v.y,v.z))
            entry["boolean_parameters"]={"cube.fillet":bool(obj[c4d.PRIM_CUBE_DOFILLET])}
        if kind==3:
            entry["scalar_parameters"]={}
            for name,spec in SCALAR_PARAMETERS.items():
                if spec["object_kind"]=="sphere":
                    entry["scalar_parameters"][name]=quantized(obj[getattr(c4d,spec["sdk_symbol"])],spec["minimum"],spec["maximum"],spec["factor"])
        expected[ident]=entry; names[str(ident)]=row["name"]; matrices[ident]=matrix(obj.GetMg())
    return rows,top,expected,names,matrices

def adopt_external(c4d,path):
    doc,sha=load_external(c4d,path)
    rows,top,expected,names,matrices=plan_adoption(c4d,doc)
    root=c4d.BaseObject(c4d.Onull)
    if root is None: raise RuntimeError("managed root allocation failed")
    root.SetName("OmniBridge Composed Scene")
    doc.InsertObject(root)
    for obj in top:
        obj.Remove()
        obj.InsertUnderLast(root)
    for obj,row in rows:
        ident=row["id"]
        obj.SetName("Object "+str(ident))
        if not all(math.isclose(a,b,abs_tol=1e-8,rel_tol=1e-12) for a,b in zip(matrix(obj.GetMg()),matrices[ident])):
            raise RuntimeError("external hierarchy world transform changed")
    return doc,root,expected,{"source_sha256":sha,"original_names":names}
