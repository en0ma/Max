"""Trusted generic native tag/shader allocation with durable owner readback.

Factories are local semantic reviews, not remote method names or plugin IDs.
The owner and factory identify the persisted collection; ephemeral resource
leases can subsequently address members for direct native readers.
"""
import json
from capability_registry.dispatcher import check_value
from host.cinema4d.external_editor import Rejected,topology,validate_value,close
from host.cinema4d.external_document import load_external

MAX_MEMBERS=256

def rule_for(editor,token):
    rules=editor.resource_rules.get("attached_factories",{})
    rule=rules.get(token) if type(rules) is dict else None
    if (type(rule) is not dict or rule.get("family") not in ("tag","shader") or
        type(rule.get("type")) is not int or rule.get("owner") not in ("object","material") or
        (rule["family"]=="tag" and rule["owner"]!="object") or
        type(rule.get("owner_type")) is not int or type(rule.get("review_id")) is not str or
        not 1<=len(rule["review_id"])<=128 or type(rule.get("inputs")) is not list or len(rule["inputs"])>16 or
        any(not callable(rule.get(k)) for k in ("initialize","expected","observe")) or
        ("link" in rule and not callable(rule["link"])) or
        ("allocate" in rule and not callable(rule["allocate"]))):
        raise Rejected("unreviewed attached resource factory")
    return rule

def resolve(editor,args,doc):
    rule=rule_for(editor,args["factory"])
    material=rule["owner"]=="material"
    ident=args.get("owner_id",args.get("material_id" if material else "object_id"))
    owner=editor.locate(ident,material,doc)
    if owner.GetType()!=rule["owner_type"]:raise Rejected("attached factory receiver type")
    return owner,rule,{"material_id" if material else "object_id":ident,"factory":args["factory"]}

def copied(value):
    check_value(value,max_array=4096)
    raw=json.dumps(value,sort_keys=True,allow_nan=False)
    if len(raw.encode())>65536:raise Rejected("attached resource state budget")
    return json.loads(raw)

def members(editor,owner,rule):
    family=rule["family"]
    if family=="tag":nodes=list(owner.GetTags())
    else:
        nodes=[];node=owner.GetFirstShader()
        while node is not None:
            if len(nodes)>=MAX_MEMBERS or any(old==node for old in nodes):raise Rejected("shader sibling budget")
            nodes.append(node);node=node.GetNext()
    if len(nodes)>MAX_MEMBERS:raise Rejected("attached resource budget")
    return nodes

def read(editor,args,doc):
    owner,rule,_=resolve(editor,args,doc)
    rows=[]
    for node in members(editor,owner,rule):
        name=node.GetName();kind=node.GetType()
        if type(name) is not str or len(name)>4096 or type(kind) is not int:
            raise Rejected("attached resource metadata")
        rows.append({"name":name,"type":kind,"state":copied(rule["observe"](doc,owner,node)) if kind==rule["type"] else None})
    return {"family":rule["family"],"review_id":rule["review_id"],"members":rows}

def create(editor,args):
    editor.check()
    if editor.transaction is None:raise Rejected("attached allocation requires transaction")
    owner,rule,base=resolve(editor,args,editor.doc)
    if owner.GetCTracks():raise Rejected("animated attached owner")
    if len(args["values"])!=len(rule["inputs"]):raise Rejected("attached factory arity")
    values=[validate_value(v,s) for v,s in zip(args["values"],rule["inputs"])]
    before=read(editor,base,editor.doc)
    old_nodes=members(editor,owner,rule)
    if len(old_nodes)>=MAX_MEMBERS or any(r["name"]==args["name"] for r in before["members"]):
        raise Rejected("duplicate or full attached resource collection")
    wanted=copied(rule["expected"](values))
    # A reviewed allocator can adapt typed constructor arguments (for
    # example a size-dependent tag). The callback receives no owner or
    # document and cannot be selected by an agent-supplied SDK name.
    if "allocate" in rule:
        node=rule["allocate"](editor.c4d,values)
    else:
        factory=getattr(editor.c4d,"BaseTag" if rule["family"]=="tag" else "BaseShader",None)
        if not callable(factory):raise Rejected("native attached allocator unavailable")
        node=factory(rule["type"])
    if node is None or node.GetType()!=rule["type"] or (callable(getattr(node,"GetDocument",None)) and node.GetDocument() is not None):
        raise Rejected("attached allocation did not return detached resource")
    if any(existing==node for existing in old_nodes):
        raise Rejected("attached allocator returned an existing member")
    node.SetName(args["name"])
    rule["initialize"](node,values)
    record_key=("get_attached_resources",json.dumps(base,sort_keys=True))
    snapshot=editor.transaction
    material=rule["owner"]=="material"
    ident=int(args["owner_id"].split(":m" if material else ":")[-1])
    if record_key not in editor.before_edits and ident in snapshot[7 if material else 5]:
        original,_=load_external(editor.c4d,snapshot[1])
        saved=editor.object_order,editor.initial_topology,editor.material_order
        try:
            editor.object_order,editor.initial_topology,editor.material_order=snapshot[5:8]
            editor.before_edits[record_key]=("get_attached_resources",base,read(editor,base,original))
        finally:editor.object_order,editor.initial_topology,editor.material_order=saved
    try:
        if rule["family"]=="tag":owner.InsertTag(node)
        else:owner.InsertShader(node)
        if "link" in rule:rule["link"](owner,node)
        after_nodes=members(editor,owner,rule)
        found=[i for i,n in enumerate(after_nodes) if n==node]
        if len(found)!=1 or [n for n in after_nodes if n!=node]!=old_nodes:
            raise RuntimeError("attached resource ownership mismatch")
        # Only the requested tag membership may change the managed topology.
        objects,materials=editor.initial_topology
        expected_objects=list(objects)
        if rule["family"]=="tag":
            i=editor.object_order.index(ident)
            row=list(expected_objects[i]);row[3]=[n.GetType() for n in owner.GetTags()]
            expected_objects[i]=tuple(row)
        expected=(expected_objects,materials)
        if topology(editor.doc)!=expected:raise RuntimeError("attached resource changed unrelated topology")
        editor.initial_topology=expected
        actual=read(editor,base,editor.doc)
        pos=found[0]
        new=actual["members"][pos]
        if (new["name"]!=args["name"] or new["type"]!=rule["type"] or not close(new["state"],wanted) or
            actual["members"][:pos]+actual["members"][pos+1:]!=before["members"]):
            raise RuntimeError("attached resource state mismatch")
        editor.edited[record_key]=("get_attached_resources",base,actual)
        return {"owner_id":args["owner_id"],"factory":args["factory"],"name":args["name"],"family":rule["family"]}
    except Exception:
        editor.uncertain=True;raise
