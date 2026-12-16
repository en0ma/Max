"""Generic direct-call extension of the SDK signature interpreter.

Local reviews supply semantic guard, independent observation and expected
state, not the operation itself. The reviewed native method/constructor is
resolved and called here. Nested results never leave the owner thread.
"""
import copy
import importlib
import json
from contextlib import nullcontext
from capability_registry.dispatcher import check_value
from capability_registry.native_call_contracts import codec,reference
from host.cinema4d.external_editor import Rejected,validate_value,topology,vec,close
from host.cinema4d.external_document import inventory,load_external,matrix

def review(editor,row):
    reviews=editor.resource_rules.get("native_call_reviews",{})
    rule=reviews.get(row["review_id"]) if type(reviews) is dict else None
    if type(rule) is not dict or not callable(rule.get("guard")):
        raise Rejected("native signature semantic review unavailable")
    if (reference(row["result"],"resource") or reference(row["result"],"resource_array") or reference(row["result"],"owned")) and not callable(rule.get("result_guard")):
        raise Rejected("native result lifetime review unavailable")
    if row["effect"]=="write":
        if not callable(rule.get("expected")) and not callable(rule.get("predict")):raise Rejected("native mutation expectation unavailable")
        journal(editor,row["journal"])
        if reference(row["result"],"owned") and not callable(rule.get("adopt")):
            raise Rejected("native ownership transfer review unavailable")
        if row["result"] in ("owned:object","owned:material") and not callable(rule.get("topology")):
            raise Rejected("durable allocation requires exact topology prediction")
        if "reorder" in rule and (rule["reorder"] is not True or not callable(rule.get("topology"))):
            raise Rejected("native reorder requires exact topology prediction")
        for key in ("transaction","topology"):
            if key in rule and not callable(rule[key]):raise Rejected("invalid native mutation policy")
    return rule

def journal(editor,token):
    rules=editor.resource_rules.get("native_call_journals",{})
    rule=rules.get(token) if type(rules) is dict else None
    if type(rule) is not dict or not callable(rule.get("observe")):
        raise Rejected("native durable observer unavailable")
    return rule

def copied(value):
    check_value(value,max_array=4096,max_depth=8)
    raw=json.dumps(value,sort_keys=True,allow_nan=False)
    if len(raw.encode())>262144:raise Rejected("native observation budget")
    return json.loads(raw)

def resolve_symbol(editor,path):
    bits=path.split(".")
    value=editor.c4d if bits[0]=="c4d" else importlib.import_module("maxon")
    for bit in bits[1:]:
        value=getattr(value,bit,None)
        if value is None:raise Rejected("reviewed SDK symbol unavailable")
    return value

def matches(editor,obj,family,expected):
    if family==expected:return True
    if family=="object" and expected in ("point","polygon","spline"):
        cls=getattr(editor.c4d,{"point":"PointObject","polygon":"PolygonObject","spline":"SplineObject"}[expected],None)
        return isinstance(cls,type) and isinstance(obj,cls)
    return False

def function(editor,row,obj):
    if row["call_kind"]=="instance":target=obj
    else:target=resolve_symbol(editor,row["declaring_type"])
    fn=target if row["call_kind"]=="constructor" else getattr(target,row["method"],None)
    if not callable(fn):raise Rejected("reviewed native callable unavailable")
    return fn

def available(editor,ident,row):
    try:
        obj,family=editor.resource_leases.resolve(ident)
        if not matches(editor,obj,family,row["receiver"]):return False
        review(editor,row);function(editor,row,obj)
        return True
    except (Rejected,ImportError):return False

def decode(editor,kind,value,depth):
    value=validate_value(value,codec(kind))
    if reference(kind,"resource"):
        native,family=editor.resource_leases.resolve(value,depth+1)
        if not matches(editor,native,family,kind.split(":")[1]):raise Rejected("native resource argument family")
        return native
    if kind=="vector":return editor.c4d.Vector(*value)
    if kind=="matrix":return editor.c4d.Matrix(*[editor.c4d.Vector(*value[i:i+3]) for i in range(0,12,3)])
    if kind=="vector_array":return [editor.c4d.Vector(*v) for v in value]
    if kind=="time_seconds":return editor.c4d.BaseTime(value)
    if kind in ("asset_id","node_path"):
        return resolve_symbol(editor,"maxon.Id" if kind=="asset_id" else "maxon.NodePath")(value)
    if kind=="port_direction":
        return getattr(resolve_symbol(editor,"maxon.PORT_DIR"),value)
    if kind=="wire_mask":return resolve_symbol(editor,"maxon.Wires").All()
    return value

def encode(kind,value):
    if kind=="void":
        if value is not None:raise RuntimeError("native void result mismatch")
        return None
    if kind=="vector":value=vec(value)
    elif kind=="matrix":value=list(matrix(value))
    elif kind=="vector_array":
        if type(value) not in (tuple,list) or len(value)>4096:raise RuntimeError("native array budget")
        value=[vec(v) for v in value]
    elif kind=="integer_array":
        if type(value) not in (tuple,list) or len(value)>4096:raise RuntimeError("native array budget")
        value=list(value)
    elif kind=="time_seconds":value=value.Get()
    elif kind in ("node_path","asset_id"):value=str(value)
    try:return validate_value(value,codec(kind))
    except Rejected as exc:raise RuntimeError("native copied result mismatch") from exc

def prepare(editor,ident,row,args,depth=0):
    if depth>8:raise Rejected("native resource dependency depth")
    if type(args) is not list or len(args)!=len(row["arguments"]):raise Rejected("native call arity")
    obj,family=editor.resource_leases.resolve(ident,depth)
    if not matches(editor,obj,family,row["receiver"]):raise Rejected("native receiver family")
    rule=review(editor,row)
    native=[decode(editor,k,v,depth) for k,v in zip(row["arguments"],args)]
    if rule["guard"](editor.doc,obj,native) is not True:raise Rejected("native context guard")
    return obj,native,rule,function(editor,row,obj)

def raw_read(editor,ident,row,args,depth=0):
    if row.get("native_call_family") is not True or row["effect"]!="read":raise Rejected("native lease getter not reviewed")
    obj,native,rule,fn=prepare(editor,ident,row,args,depth)
    value=fn(*native)
    if reference(row["result"],"resource_array"):
        if type(value) not in (tuple,list) or len(value)>128:
            raise Rejected("native borrowed array budget")
        if any(v is None or rule["result_guard"](editor.doc,obj,v) is not True for v in value):
            raise Rejected("native borrowed array outside owner")
        if any(v==w for i,v in enumerate(value) for w in value[:i]):raise Rejected("ambiguous native borrowed array")
        return value
    if reference(row["result"],"resource") and value is not None and rule["result_guard"](editor.doc,obj,value) is not True:
        raise Rejected("native borrowed result outside owner")
    return value

def read(editor,ident,row,args):
    value=raw_read(editor,ident,row,args)
    kind=row["result"]
    if reference(kind,"resource_array"):
        return {"value":[editor.resource_leases.borrow(ident,row,args,node,index=i) for i,node in enumerate(value)]}
    if reference(kind,"resource"):
        return {"value":"" if value is None else editor.resource_leases.borrow(ident,row,args,value)}
    return {"value":encode(kind,value)}

def root(editor,base,doc):
    if "object_id" in base:return editor.locate(base["object_id"],doc=doc)
    if "material_id" in base:return editor.locate(base["material_id"],True,doc)
    if base.get("document_id")==editor.namespace+":d":return doc
    raise Rejected("invalid native journal anchor")

def observe(editor,base,doc):
    return {"state":copied(journal(editor,base["journal"])["observe"](doc,root(editor,base,doc)))}

def anchor(editor,ident,token):
    ident=editor.resource_leases.root_id(ident)
    key="document_id" if ident==editor.namespace+":d" else "material_id" if ident.startswith(editor.namespace+":m") else "object_id"
    return {key:ident,"journal":token}

def capture(editor,base,key):
    if key in editor.before_edits:return
    _,path,_,_,_,order,old_topology,materials=editor.transaction
    if ("object_id" in base and int(base["object_id"].split(":")[-1]) not in order or
        "material_id" in base and int(base["material_id"].split(":m")[-1]) not in materials):return
    original,_=load_external(editor.c4d,path)
    saved=editor.object_order,editor.initial_topology,editor.material_order
    try:
        editor.object_order,editor.initial_topology,editor.material_order=order,old_topology,materials
        editor.before_edits[key]=("_native_call_state",base,observe(editor,base,original))
    finally:editor.object_order,editor.initial_topology,editor.material_order=saved

def reconcile_membership(old,order,current,added,new_id,allow_reorder):
    """Resolve actual SDK identity, not name, ordinal or agent claims.

    For a reviewed durable factory exactly one new node is permitted.
    For a structural reorder all prior members must still be present.
    """
    if len(old)!=len(order) or len(current)!=len(old)+(1 if added is not None else 0):
        raise RuntimeError("native structural membership count")
    if not allow_reorder and added is None:
        if current!=old:raise RuntimeError("native structural identities changed")
        return list(order)
    result=[]
    for native in current:
        matches=[i for i,previous in zip(order,old) if native==previous]
        if added is not None and native==added:
            if matches:raise RuntimeError("native factory returned existing resource")
            matches=[new_id]
        if len(matches)!=1 or matches[0] in result:
            raise RuntimeError("native structural membership identity")
        result.append(matches[0])
    if set(result)!=set(order)|({new_id} if added is not None else set()):
        raise RuntimeError("native structural membership lost")
    return result

def write(editor,ident,row,args):
    # Resolve nested receiver and all resource arguments before invalidating
    # leases; native wrappers stay local to this one invocation only.
    try:
        if editor.transaction is None:raise Rejected("native write requires transaction")
        obj,native,rule,fn=prepare(editor,ident,row,args)
        base=anchor(editor,ident,row["journal"])
        old=observe(editor,base,editor.doc)
        wanted={"state":copied(rule["predict"](copy.deepcopy(old["state"]),copy.deepcopy(args),obj,native)
            if "predict" in rule else rule["expected"](copy.deepcopy(old["state"]),copy.deepcopy(args)))}
        key=("_native_call_state",json.dumps(base,sort_keys=True))
        capture(editor,base,key)
        objects=[node for node,_ in inventory(editor.doc)[0]]
        materials=list(editor.doc.GetMaterials())
        before=editor.initial_topology
        expected=rule["topology"](editor,root(editor,base,editor.doc),args,before) if "topology" in rule else before
        context=rule["transaction"](editor.doc,obj) if "transaction" in rule else nullcontext()
    finally:
        editor.resource_leases.invalidate()
    try:
        with context as tx:
            value=fn(*native)
            kind=row["result"]
            if reference(kind,"owned"):
                if value is None or (callable(getattr(value,"GetDocument",None)) and value.GetDocument() is not None):
                    raise RuntimeError("native factory did not return detached resource")
                if rule["result_guard"](editor.doc,obj,value) is not True:raise RuntimeError("native factory result type")
                rule["adopt"](editor.doc,obj,value)
                result=None
            elif reference(kind,"resource"):
                if value is None or rule["result_guard"](editor.doc,obj,value) is not True:raise RuntimeError("native write result membership")
                result=None
            else:result=encode(kind,value)
            if "result_check" in rule and rule["result_check"](value) is not True:
                raise RuntimeError("native mutation result rejected")
            if "transaction" in rule:
                # Native graph transaction must not commit a failed
                # independent postcondition. The committed state is checked
                # once more below, independently of the call result.
                if topology(editor.doc)!=expected or expected!=before or not close(observe(editor,base,editor.doc),wanted):
                    raise RuntimeError("native transaction precommit readback mismatch")
                tx.Commit()
        actual_objects=[node for node,_ in inventory(editor.doc)[0]]
        actual_materials=list(editor.doc.GetMaterials())
        if topology(editor.doc)!=expected:
            raise RuntimeError("native mutation changed unreviewed topology")
        added_object=value if row["result"]=="owned:object" else None
        added_material=value if row["result"]=="owned:material" else None
        reorder=rule.get("reorder") is True
        object_order=reconcile_membership(objects,editor.object_order,actual_objects,added_object,
            editor.next_object_id,reorder)
        material_order=reconcile_membership(materials,editor.material_order,actual_materials,added_material,
            editor.next_material_id,reorder)
        editor.object_order=object_order;editor.material_order=material_order
        if added_object is not None:
            result=editor.oid(editor.next_object_id);editor.next_object_id+=1
        if added_material is not None:
            result=editor.oid(editor.next_material_id,True);editor.next_material_id+=1
        editor.initial_topology=expected
        actual=observe(editor,base,editor.doc)
        if not close(actual,wanted):raise RuntimeError("native mutation independent readback mismatch")
        editor.edited[key]=("_native_call_state",base,actual)
        return {"value":result,"state":actual["state"],"reacquire_resources":True}
    except Exception:
        editor.uncertain=True
        raise
