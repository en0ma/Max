"""Reviewed, bounded host-side capability compositions.

A recipe compiles to existing native capability identities, not arbitrary
commands or a new native opcode. All argument mappings and output types are
checked before it can be published. Production authorization is not inherited.
"""
from capability_registry.registry import key_for
from capability_registry.scene_catalog import TRANSACTION_WRITES, TRANSACTION_READS

RECIPES=(
    ("inspect_transform","read","Read local position, rotation and scale together.",
     ("get_position","get_rotation","get_scale")),
    ("set_transform","write","Set and verify position, rotation and scale inside an active edit transaction.",
     ("set_position","set_rotation","set_scale")),
)

def compile_recipe(native_rows,recipe):
    name,effect,description,steps=recipe
    if effect not in ("read","write") or not 2<=len(steps)<=8 or len(set(steps))!=len(steps):
        raise ValueError("invalid composition recipe")
    rows={r["name"]:r for r in native_rows}
    if len(rows)!=len(native_rows) or name in rows:
        raise ValueError("duplicate capability name")
    inputs,outputs={},{}
    members=[]
    for step in steps:
        row=rows.get(step)
        if row is None or row.get("runtime_enabled") is not False or row.get("review_scope")!="isolated_scene_lab":
            raise ValueError("unreviewed composition dependency")
        op=row.get("opcode")
        allowed=TRANSACTION_READS if effect=="read" else TRANSACTION_WRITES
        if row["effect"]!=effect or op not in allowed:
            raise ValueError("unsupported composition dependency")
        for field,kind in row["input_types"].items():
            if field in inputs and inputs[field]!=kind: raise ValueError("incompatible composition input")
            inputs[field]=kind
        for field,kind in row["output_types"].items():
            if field in outputs: raise ValueError("ambiguous composition output")
            outputs[field]=kind
        members.append({"capability_id":row["id"],"input_fields":list(row["input_types"]),
                        "output_fields":list(row["output_types"])})
    return {"id":key_for("scene.composition.v1:"+name),"name":name,"effect":effect,
            "description":description,"native_symbols":[],"review_scope":"isolated_scene_lab",
            "runtime_enabled":False,"execution_strategy":"composition",
            "input_types":inputs,"output_types":outputs,"steps":members,
            "native_request_count":len(members),"requires_transaction":effect=="write"}

def composition_catalog(native_rows):
    rows=[compile_recipe(native_rows,recipe) for recipe in RECIPES]
    ids=[r["id"] for r in native_rows+rows]
    if len(set(ids))!=len(ids): raise ValueError("duplicate composition identity")
    return rows

def expand(row,arguments):
    """Arguments have already passed the complete composition schema."""
    if row.get("execution_strategy")!="composition":
        raise ValueError("not a composition")
    if set(arguments)!=set(row["input_types"]): raise ValueError("invalid composition arguments")
    return [(step["capability_id"],{field:arguments[field] for field in step["input_fields"]})
            for step in row["steps"]]

def collect(row,results):
    if len(results)!=len(row["steps"]): raise ValueError("incomplete composition")
    out={}
    for step,result in zip(row["steps"],results):
        if set(result)!=set(step["output_fields"]) or set(out)&set(result):
            raise ValueError("invalid composition result")
        out.update(result)
    if set(out)!=set(row["output_types"]): raise ValueError("composition result mismatch")
    return out
