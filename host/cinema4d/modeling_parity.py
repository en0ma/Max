"""Compare independent raw SDK observations with external MCP readback."""
from collections import Counter, defaultdict
from itertools import product
from time import perf_counter_ns
from host.cinema4d.modeling_comparison import EXTRA
from math import floor, isfinite, prod, pi
from capability_registry.modeling_commands import COMMANDS

STEPS={
    "all":"MCOMMAND_SELECTALL","none":"MCOMMAND_DESELECTALL",
    "inverse":"MCOMMAND_SELECTINVERSE","grow":"MCOMMAND_SELECTGROW",
    "shrink":"MCOMMAND_SELECTSHRINK","connected":"MCOMMAND_SELECTCONNECTED",
    "reverse":"MCOMMAND_REVERSENORMALS","delete":"MCOMMAND_DELETE",
    "extrude":"ID_MODELING_EXTRUDE_TOOL","triangulate":"MCOMMAND_TRIANGULATE",
    "subdivide":"MCOMMAND_SUBDIVIDE",
}
FIXTURES={**STEPS,**EXTRA}
CHAIN=("extrude","triangulate","subdivide")
EPSILON=1e-7

# Public MCOMMAND declarations identify candidates. Each remaining family
# needs a specific observable postcondition before registration.
PENDING_CONTRACTS={
    "verify point and polygon visibility, hidden selections and edge propagation":
        ("HIDESELECTED","HIDEUNSELECTED","HIDEINVERT","UNHIDE"),
    "verify unique shared edge IDs and the exact Phong break mask":
        ("BREAKPHONG","UNBREAKPHONG","PHONGTOSELECTION"),
    "define source and destination modes, adjacency and mixed selection semantics":
        ("CONVERTSELECTION","GENERATESELECTION","MIRRORSELECTION","SELECTADJACENT"),
    "verify result ownership, hierarchy and source retention":
        ("EDGE_TO_SPLINE","EXPLODESEGMENTS"),
    "verify transform order, generated topology and attribute remapping":("MATRIXEXTRUDE",),
    "verify world-space invariance and child transforms":("RESETSYSTEM",),
    "verify spline point remapping, segment boundaries and resulting handles":
        ("SPLINE_ADDPOINT","SPLINE_BREAKSEGMENT","SPLINE_CREATEOUTLINE","SPLINE_JOINSEGMENT",
         "SPLINE_MOVEDOWN","SPLINE_MOVEUP","SPLINE_REORDER","SPLINE_REVERSE"),
    "verify selected knot interpolation, tangent constraints and projection space":
        ("SPLINE_EQUALDIRECTION","SPLINE_EQUALLENGTH","SPLINE_HARDINTERPOLATION",
         "SPLINE_LINEUP","SPLINE_PROJECT","SPLINE_SOFTINTERPOLATION"),
}
COMMAND_GAPS={"MCOMMAND_"+suffix:reason for reason,names in PENDING_CONTRACTS.items() for suffix in names}

def inventory(symbols=None,passed=()):
    observed=set(symbols or ())
    passed=set(passed)
    if not passed<=FIXTURES.keys():raise ValueError("unknown reference case")
    rows=[]
    for name in sorted(observed|COMMANDS.keys()):
        labels=[k for k,v in FIXTURES.items() if v==name]
        rows.append({"symbol":name,"observed_in_headers":None if symbols is None else name in observed,
            "bound":name in COMMANDS,"modes":list(COMMANDS.get(name,{}).get("modes",())),
            "reference_cases":labels,"matched_cases":[k for k in labels if k in passed],
            "gap":COMMAND_GAPS.get(name,"review invocation contract") if name not in COMMANDS else
                  "add independent fixture" if not labels else
                  "run licensed comparison" if not set(labels)<=passed else "other modes and parameters unverified"})
    return {"scope":"SDK identifier candidates and reviewed command policies",
            "bound":len(COMMANDS),"reference_commands":len(set(FIXTURES.values())),
            "matched_commands":sum(bool(r["reference_cases"]) and r["matched_cases"]==r["reference_cases"] for r in rows),
            "workflow_matched":set(CHAIN)<=passed,"commands":rows}

def decode(path):
    if path.is_symlink() or path.stat().st_size>2**20:raise ValueError("reference artifact bounds")
    result={}
    for line in path.read_text(encoding="ascii").splitlines():
        label,n,m,*values=line.split()
        n,m=int(n),int(m)
        if label in result or not (3<=n<=1365 and 1<=m<=1024 and len(values)==3*n+5*m):
            raise ValueError("reference snapshot shape")
        bits=list(map(int,values[-m:]))
        if not set(bits)<={0,1}:raise ValueError("reference selection")
        row={"points":list(map(float,values[:3*n])),"faces":list(map(int,values[3*n:-m])),
             "selected":[i for i,b in enumerate(bits) if b],"groups":list(range(m))}
        validate(row)
        result[label]=row
    if list(result)!=["input",*STEPS]:raise ValueError("incomplete or unordered reference run")
    return result

def validate(row):
    xyz,faces,selected,groups=(row[k] for k in ("points","faces","selected","groups"))
    n,m=len(xyz)//3,len(faces)//4
    if not (3<=n<=1365 and len(xyz)==3*n and 1<=m<=1024 and len(faces)==4*m):
        raise ValueError("geometry dimensions")
    if any(type(v) not in (float,int) or not isfinite(v) or abs(v)>1e7 for v in xyz):
        raise ValueError("point coordinate")
    if any(type(v) is not int or not 0<=v<n for v in faces):raise ValueError("corner index")
    if len(groups)!=m or any(type(v) is not int or not 0<=v<m for v in groups):
        raise ValueError("group membership")
    if len(set(selected))!=len(selected) or any(type(v) is not int or not 0<=v<m for v in selected):
        raise ValueError("polygon selection")
    for i in range(0,len(faces),4):
        a,b,c,d=faces[i:i+4]
        if len({a,b,c})!=3 or d in (a,b):raise ValueError("collapsed face")
    return list(zip(xyz[::3],xyz[1::3],xyz[2::3]))

def topology(row,mapping):
    selected=set(row["selected"])
    groups=defaultdict(list)
    for i,group in enumerate(row["groups"]):
        face=tuple(mapping[v] for v in row["faces"][4*i:4*i+4])
        if face[2]==face[3]:face=face[:3]
        oriented=min(face[j:]+face[:j] for j in range(len(face)))
        groups[group].append((oriented,i in selected))
    return Counter(tuple(sorted(group)) for group in groups.values())

def compare(expected,actual):
    """Require a bijection, preserving shared points even at coincident seams."""
    a,b=validate(expected),validate(actual)
    if len(a)!=len(b):raise ValueError("point count")
    if len(expected["faces"])!=len(actual["faces"]):raise ValueError("face count")
    def cell(point):return tuple(floor(x/EPSILON) for x in point)
    bins=defaultdict(list)
    for i,p in enumerate(a):bins[cell(p)].append(i)
    target=topology(expected,range(len(a)))
    def close(p,q):return all(abs(x-y)<=EPSILON for x,y in zip(p,q))
    if all(close(p,q) for p,q in zip(a,b)) and topology(actual,range(len(b)))==target:return
    choices=[]
    for i,p in enumerate(b):
        adjacent=product(*(range(v-1,v+2) for v in cell(p)))
        options=[j for key in adjacent for j in bins.get(key,()) if close(a[j],p)]
        if not options:raise ValueError(f"point {i} position")
        choices.append(options)
    if prod(map(len,choices))>4096:raise ValueError("ambiguous point correspondence exceeds comparison budget")
    for mapping in product(*choices):
        if len(set(mapping))==len(a) and topology(actual,mapping)==target:return
    raise ValueError("connectivity, winding, groups or polygon selection")

def read_mesh(call,mesh):
    from host.cinema4d.native_external_acceptance import value
    n=value(call,"mesh_point_count",mesh)
    m=value(call,"mesh_face_count",mesh)
    selection=value(call,"mesh_selection_slice",mesh,"polygon",0,1024)
    if selection["count"]!=len(selection["indices"]):raise ValueError("truncated polygon selection")
    return {"points":value(call,"mesh_point_slice",mesh,0,n),
            "faces":value(call,"mesh_face_slice",mesh,0,m),
            "groups":value(call,"mesh_group_slice",mesh,0,m),"selected":selection["indices"]}

def run(call,doc,reference):
    from host.cinema4d.native_external_acceptance import value
    from host.cinema4d.native_modeling_cases import grid,settings
    def make():
        points,faces=grid()
        owned=value(call,"alloc_polygon",doc,16,9,points,faces)
        mesh=value(call,"insert_object",doc,owned,None,None,False,True)
        compare(reference["input"],read_mesh(call,mesh))
        return mesh
    timings={}
    workflow=make()
    for label,symbol in STEPS.items():
        mesh=workflow if label in CHAIN else make()
        mode="all" if label in ("triangulate","subdivide") else "polygon"
        indices=[] if mode=="all" or label=="all" else [4]
        options={} if label!="extrude" else dict(MDATA_EXTRUDE_OFFSET=-10.,MDATA_EXTRUDE_SUBDIVISION=2.,
            MDATA_EXTRUDE_PRESERVEGROUPS=True,MDATA_EXTRUDE_ANGLE=pi)
        params=settings(symbol,**options)
        start=perf_counter_ns()
        receipt=value(call,"modeling_command",mesh,symbol,mode,indices,params)
        timings[label]={"mcp_ns":perf_counter_ns()-start}
        try:
            observed=read_mesh(call,mesh)
            compare(reference[label],observed)
            if COMMANDS[symbol]["post"].startswith("selection_"):
                if receipt!=observed["selected"]:raise ValueError("selection receipt")
            elif receipt is not True:raise ValueError("mutation receipt")
        except ValueError as error:
            raise RuntimeError(f"reference mismatch at {symbol} ({label}) — {error}") from error
        if label not in CHAIN or label==CHAIN[-1]:call("set_name",mesh,"Parity "+label,True)

    return timings

def reopened(call,doc,reference):
    from host.cinema4d.native_external_acceptance import value
    pending=set(STEPS)-set(CHAIN[:-1])
    item=value(call,"first_object",doc)
    while item:
        name=value(call,"get_name",item)
        if name.startswith("Parity "):
            label=name[7:]
            if label not in pending:raise ValueError("unexpected reference result")
            compare(reference[label],read_mesh(call,item))
            pending.remove(label)
        item=value(call,"next_object",item)
    if pending:raise ValueError("missing reopened reference result")

def licensed(args,source,identity):
    """Run only from the authorized fixture harness, in a dedicated session."""
    from copy import copy
    from pathlib import Path
    from hashlib import sha256
    from host.cinema4d.native_mcp import launch
    from host.cinema4d.native_external_acceptance import bind
    local=copy(args)
    local.input=Path(source)
    local.resume=None
    local.modeling_reference=True
    with launch(local) as (worker,manifest,current):
        if identity!=current:raise RuntimeError("reference binary mismatch")
        call,doc=bind(worker,manifest,current)
        path=worker.directory/"reference.txt"
        reference=decode(path)
        digest=sha256(path.read_bytes()).hexdigest()
        timings=run(call,doc,reference)
        for label,ns in zip(STEPS,(worker.directory/"reference.ns").read_text(encoding="ascii").split(),strict=True):
            if not ns.isdecimal():raise ValueError("invalid SDK timing")
            timings[label]["sdk_ns"]=int(ns)
        receipt=call("save_copy",doc)
        if receipt["value"] is not True:raise RuntimeError("comparison scene save failed")
        local.input=Path(receipt["artifact"]["path"])
    local.modeling_reference=False
    with launch(local) as (worker,manifest,current):
        if identity!=current:raise RuntimeError("comparison reopen binary mismatch")
        call,doc=bind(worker,manifest,current)
        reopened(call,doc,reference)
    return {"timings":timings,"reference_sha256":digest,"scene_sha256":receipt["artifact"]["sha256"],
            "dimensions":["positions","oriented faces","shared vertices","polygon selections","groups"],
            "fresh_process":True,**inventory(passed=STEPS)}
