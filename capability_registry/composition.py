"""Compile reviewed typed DAG recipes into bounded primitive execution plans.

Conditions are strict Boolean recipe inputs/literals or verified results.
Static conditions are selected before the first native request. Result-dependent arguments use actual verified output,
not predicted identities. Nested recipes are flattened; no recursion, loops,
or unreviewed native commands are accepted.
"""
from dataclasses import dataclass
from capability_registry.registry import key_for
from capability_registry.scene_catalog import TRANSACTION_WRITES, TRANSACTION_READS

def inp(name): return ("input",name)
def res(step,field): return ("result",step,field)
def lit(kind,value): return ("literal",kind,value)
def step(capability,arguments,**options):
    return {"capability":capability,"arguments":arguments,**options}
def recipe(name,effect,description,inputs,steps,outputs):
    return {"name":name,"effect":effect,"description":description,"inputs":inputs,"steps":steps,"outputs":outputs}

TRANSFORM={"position":"position3","rotation_mrad":"rotation3","scale_permille":"scale3"}
RECIPES=(
    recipe("inspect_transform","read","Read local position, rotation and scale together.",
           {"object_id":"object_id"},
           {field:step(method,{"object_id":inp("object_id")}) for field,method in zip(TRANSFORM,("get_position","get_rotation","get_scale"))},
           {field:res(field,field) for field in TRANSFORM}),
    recipe("set_transform","write","Set and verify local position, rotation and scale inside an active transaction.",
           {"object_id":"object_id",**TRANSFORM},
           {field:step(method,{"object_id":inp("object_id"),field:inp(field)}) for field,method in zip(TRANSFORM,("set_position","set_rotation","set_scale"))},
           {field:res(field,field) for field in TRANSFORM}),
    recipe("create_transformed_cube","write","Allocate a cube, invoke the reviewed transform recipe, and optionally enable fillet.",
           {"parent_id":"root_or_object_id",**TRANSFORM,"enable_fillet":"boolean"},
           {"allocate":step("create_object",{"kind":lit("primitive_kind","cube"),"parent_id":inp("parent_id")}),
            "transform":step("set_transform",{"object_id":res("allocate","object_id"),**{field:inp(field) for field in TRANSFORM}}),
            "fillet":step("set_boolean_parameter",{"object_id":res("allocate","object_id"),"parameter":lit("boolean_parameter","cube.fillet"),"value":lit("boolean",True)},when=inp("enable_fillet"),after=["transform"])},
           {**{field:res("allocate",field) for field in ("object_id","kind","parent_id")},**{field:res("transform",field) for field in TRANSFORM}}),
    recipe("copy_position","write","Copy an independently read local position to another managed object.",
           {"source_id":"object_id","object_id":"object_id"},
           {"read":step("get_position",{"object_id":inp("source_id")}),
            "write":step("set_position",{"object_id":inp("object_id"),"position":res("read","position")})},
           {"position":res("write","position")}),
    recipe("clear_fillet_if_enabled","write","Read cube fillet and disable it only if enabled; verify the final value.",
           {"object_id":"object_id"},
           {"read":step("get_boolean_parameter",{"object_id":inp("object_id"),"parameter":lit("boolean_parameter","cube.fillet")}),
            "clear":step("set_boolean_parameter",{"object_id":inp("object_id"),"parameter":lit("boolean_parameter","cube.fillet"),"value":lit("boolean",False)},when=res("read","value")),
            "verify":step("get_boolean_parameter",{"object_id":inp("object_id"),"parameter":lit("boolean_parameter","cube.fillet")},after=["clear"])},
           {"value":res("verify","value")}),
)

def _order(steps):
    deps={}
    for alias,row in steps.items():
        if not alias or "." in alias: raise ValueError("invalid step alias")
        dep=set(row.get("after",[]))
        for expr in [*row["arguments"].values(), *([row["when"]] if "when" in row else [])]:
            if expr[0]=="result": dep.add(expr[1])
        if not dep<=set(steps): raise ValueError("unknown dependency")
        deps[alias]=dep
    ordered=[]
    while len(ordered)<len(steps):
        ready=next((a for a in steps if a not in ordered and deps[a]<=set(ordered)),None)
        if ready is None: raise ValueError("cyclic composition")
        ordered.append(ready)
    return ordered

def compile_recipe(native_rows,definition,nested=()):
    name,effect=definition["name"],definition["effect"]
    steps=definition["steps"]
    if effect not in ("read","write") or not 1<=len(steps)<=8: raise ValueError("invalid composition recipe")
    rows={r["name"]:r for r in [*native_rows,*nested]}
    if len(rows)!=len(native_rows)+len(nested) or name in rows: raise ValueError("duplicate capability name")
    inputs=dict(definition["inputs"])
    resolved={}
    flat=[]
    dependency_ids=[]
    def source(expr):
        if expr[0]=="input" and len(expr)==2 and expr[1] in inputs:
            return {"input":expr[1],"type":inputs[expr[1]]}
        if expr[0]=="literal" and len(expr)==3:
            if expr[1]=="boolean" and type(expr[2]) is not bool: raise ValueError("invalid Boolean literal")
            return {"literal":expr[2],"type":expr[1]}
        if expr[0]=="result" and len(expr)==3 and expr[1] in resolved and expr[2] in resolved[expr[1]]:
            return resolved[expr[1]][expr[2]]
        raise ValueError("unknown or invalid composition source")
    for alias in _order(steps):
        spec=steps[alias]
        row=rows.get(spec["capability"])
        if row is None or row.get("runtime_enabled") is not False or row.get("review_scope")!="isolated_scene_lab":
            raise ValueError("unreviewed composition dependency")
        if effect=="read" and row["effect"]!="read": raise ValueError("write in read composition")
        if row["effect"] not in ("read","write"): raise ValueError("unsupported effect")
        if set(spec["arguments"])!=set(row["input_types"]): raise ValueError("incomplete composition arguments")
        args={field:source(expr) for field,expr in spec["arguments"].items()}
        if any(args[f]["type"]!=kind for f,kind in row["input_types"].items()):
            raise ValueError("incompatible composition input")
        guards=[]
        if "when" in spec:
            guard=source(spec["when"])
            if guard["type"]!="boolean": raise ValueError("condition must be Boolean")
            guards=[guard]
        dependency_ids.append(row["id"])
        if row.get("execution_strategy")=="composition":
            def substitute(src):
                if "input" in src: return args[src["input"]]
                if "step" in src: return {**src,"step":alias+"."+src["step"]}
                return src
            for child in row["steps"]:
                child_guards=[substitute(g) for g in child["guards"]]
                flat.append({**child,"key":alias+"."+child["key"],
                             "arguments":{f:substitute(s) for f,s in child["arguments"].items()},
                             "guards":[*guards,*child_guards]})
            outputs={f:substitute(s) for f,s in row["outputs"].items()}
        else:
            op=row.get("opcode")
            allowed=TRANSACTION_READS if row["effect"]=="read" else TRANSACTION_WRITES
            if op not in allowed: raise ValueError("unsupported composition dependency")
            flat.append({"key":alias,"capability_id":row["id"],"arguments":args,"guards":guards,
                         "output_types":dict(row["output_types"])})
            outputs={f:{"step":alias,"field":f,"type":kind} for f,kind in row["output_types"].items()}
        resolved[alias]=outputs
    if not 1<=len(flat)<=8: raise ValueError("expanded composition limit")
    available={}
    for member in flat:
        for src in [*member["guards"],*member["arguments"].values()]:
            if "step" not in src: continue
            prior=available.get(src["step"])
            if prior is None or prior["output_types"].get(src["field"])!=src["type"] or any(g not in member["guards"] for g in prior["guards"]):
                raise ValueError("missing or conditionally unavailable dataflow")
        available[member["key"]]=member
    outputs={field:source(expr) for field,expr in definition["outputs"].items()}
    for src in outputs.values():
        if "step" not in src or available[src["step"]]["guards"]: raise ValueError("output must be an unconditional verified result")
    return {"id":key_for("scene.composition.v1:"+name),"name":name,"effect":effect,
            "description":definition["description"],"native_symbols":[],"review_scope":"isolated_scene_lab",
            "runtime_enabled":False,"execution_strategy":"composition","input_types":inputs,
            "output_types":{f:s["type"] for f,s in outputs.items()},"outputs":outputs,
            "steps":flat,"dependency_ids":dependency_ids,
            "native_request_count":len(flat),"requires_transaction":effect=="write"}

def composition_catalog(native_rows,recipes=RECIPES):
    pending={r["name"]:r for r in recipes}
    if len(pending)!=len(recipes): raise ValueError("duplicate recipe")
    compiled=[]
    while pending:
        ready=next((name for name,definition in pending.items() if not any(s["capability"] in pending for s in definition["steps"].values())),None)
        if ready is None: raise ValueError("recursive composition")
        compiled.append(compile_recipe(native_rows,pending.pop(ready),compiled))
    ids=[r["id"] for r in native_rows+compiled]
    if len(set(ids))!=len(ids): raise ValueError("duplicate composition identity")
    return compiled

@dataclass(frozen=True)
class ResultRef:
    step:str
    field:str

def expand(row,arguments):
    if row.get("execution_strategy")!="composition" or set(arguments)!=set(row["input_types"]):
        raise ValueError("invalid composition arguments")
    def value(src):
        if "input" in src: return arguments[src["input"]]
        if "literal" in src: return src["literal"]
        return ResultRef(src["step"],src["field"])
    expanded=[]
    for member in row["steps"]:
        guards=[value(g) for g in member["guards"]]
        if any(type(g) is not bool and not isinstance(g,ResultRef) for g in guards): raise ValueError("invalid composition condition")
        if not any(g is False for g in guards):
            expanded.append(({**member,"runtime_guards":[g for g in guards if isinstance(g,ResultRef)]},{f:value(src) for f,src in member["arguments"].items()}))
    if not expanded: raise ValueError("empty execution plan")
    return expanded

def should_execute(guards,results):
    for guard in guards:
        try:
            value=results[guard.step][guard.field]
        except KeyError as exc:
            raise ValueError("missing verified condition") from exc
        if type(value) is not bool: raise ValueError("non-Boolean verified condition")
        if not value: return False
    return True

def resolve(values,results):
    return {f:results[v.step][v.field] if isinstance(v,ResultRef) else v for f,v in values.items()}

def collect(row,results):
    try:
        return {f:results[src["step"]][src["field"]] for f,src in row["outputs"].items()}
    except KeyError as exc:
        raise ValueError("incomplete composition result") from exc
