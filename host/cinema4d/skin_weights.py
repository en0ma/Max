"""Bounded CAWeightTag data codec.

Preserves native joint references and bind matrices. Weight-map conformance
is not evidence of Skin deformation, IK or arbitrary rig correctness.
"""
import json
import math
from host.cinema4d.external_document import inventory,matrix
from host.cinema4d.external_editor import Rejected,close,topology

MAX_JOINTS=32
MAX_POINTS=4096

def tag_class(c4d):
    character=getattr(getattr(c4d,"modules",None),"character",None)
    if character is None:
        from c4d.modules import character
    return character.CAWeightTag

def weight_tag(editor,obj):
    c4d=editor.c4d
    tags=[tag for tag in obj.GetTags() if tag.GetType()==getattr(c4d,"Tweights",None)]
    if len(tags)!=1 or not isinstance(tags[0],tag_class(c4d)):
        raise Rejected("one reviewed weight tag required")
    return tags[0]

def point_count(editor,obj):
    if not isinstance(obj,editor.c4d.PolygonObject):raise Rejected("polygon mesh required")
    count=obj.GetPointCount()
    if type(count) is not int or not 1<=count<=MAX_POINTS:raise Rejected("skin point budget")
    return count

def checked_map(values,count):
    if (type(values) is not list or len(values)!=count or any(type(v) not in (int,float) or
        not math.isfinite(v) or not 0<=v<=1 for v in values)):
        raise Rejected("invalid skin weight map")
    return values

def validate_maps(joints,weights,count):
    if type(weights) is not list or len(weights)!=len(joints) or not 1<=len(joints)<=MAX_JOINTS:
        raise Rejected("skin joint/map count")
    for row in weights:checked_map(row,count)
    if any(not math.isclose(math.fsum(row[i] for row in weights),1.,rel_tol=0,abs_tol=1e-6) for i in range(count)):
        raise Rejected("skin weights must sum to one per point")

def matrix_values(value):
    row=list(matrix(value))
    if len(row)!=12 or any(not math.isfinite(v) for v in row):raise RuntimeError("invalid bind matrix")
    return row

def read(editor,args,doc):
    obj=editor.locate(args["object_id"],doc=doc)
    count=point_count(editor,obj);tag=weight_tag(editor,obj)
    joints=tag.GetJointCount()
    if type(joints) is not int or not 1<=joints<=MAX_JOINTS:raise Rejected("skin joint budget")
    rows,_,_=inventory(doc);ids=[];weights=[];rest=[]
    for i in range(joints):
        joint=tag.GetJoint(i,doc)
        matches=[ident for ident,(native,_) in zip(editor.object_order,rows) if native==joint] if joint is not None else []
        if len(matches)!=1 or joint.GetType()!=editor.c4d.Ojoint:raise Rejected("unresolved joint link")
        ident=editor.oid(matches[0])
        if ident in ids:raise Rejected("duplicate joint link")
        ids.append(ident)
        weights.append(checked_map(tag.GetWeightMap(i,count),count))
        state=tag.GetJointRestState(i)
        rest.append([matrix_values(state[k]) for k in ("m_bMg","m_bMi","m_oMg","m_oMi")])
    return {"joint_ids":ids,"weights":weights,"bind_geometry":matrix_values(tag.GetGeomMg()),"joint_rest":rest}

def create(editor,args):
    c4d=editor.c4d;obj=editor.locate(args["object_id"]);count=point_count(editor,obj)
    allowed={getattr(c4d,k,None) for k in ("Tphong","Tuvw","Ttexture")}
    if obj.GetCTracks() or obj.GetDown() is not None or any(tag.GetType() not in allowed for tag in obj.GetTags()):
        raise Rejected("static mesh without existing rig required")
    ids=args["joint_ids"]
    if len(set(ids))!=len(ids):raise Rejected("duplicate joints")
    joints=[editor.locate(ident) for ident in ids]
    if any(j.GetType()!=c4d.Ojoint or j.GetCTracks() for j in joints):
        raise Rejected("static same-document joints required")
    validate_maps(ids,args["weights"],count)
    tag=tag_class(c4d)()
    if tag is None or tag.GetType()!=c4d.Tweights:raise Rejected("weight tag allocation failed")
    base={"object_id":args["object_id"]}
    try:
        obj.InsertTag(tag)
        for i,joint in enumerate(joints):
            if tag.AddJoint(joint)!=i:raise RuntimeError("weight joint insertion mismatch")
        tag.SetGeomMg(obj.GetMg())
        tag.CalculateBoneStates(c4d.NOTOK)
        for i,row in enumerate(args["weights"]):
            if not tag.SetWeightMap(i,row):raise RuntimeError("weight map write failed")
        tag.WeightDirty()
        tag.Message(c4d.MSG_UPDATE);obj.Message(c4d.MSG_UPDATE)
        editor.initial_topology=topology(editor.doc)
        actual=read(editor,base,editor.doc)
        if actual["joint_ids"]!=ids or not close(actual["weights"],args["weights"]) or not close(actual["bind_geometry"],matrix_values(obj.GetMg())):
            raise RuntimeError("weight creation readback mismatch")
        editor.edited[("get_skin_weights",json.dumps(base,sort_keys=True))]=("get_skin_weights",base,actual)
        return actual
    except Exception:
        editor.uncertain=True;raise

def prepare_replace(editor,args):
    obj=editor.locate(args["object_id"]);count=point_count(editor,obj)
    if obj.GetCTracks():raise Rejected("animated mesh weight edit not reviewed")
    tag=weight_tag(editor,obj)
    base={"object_id":args["object_id"]}
    before=read(editor,base,editor.doc)
    if args["joint_ids"]!=before["joint_ids"]:raise Rejected("weight joint order mismatch")
    validate_maps(args["joint_ids"],args["weights"],count)
    desired={**before,"weights":args["weights"]}
    def mutate():
        for i,row in enumerate(args["weights"]):
            if not tag.SetWeightMap(i,row):raise RuntimeError("weight map write failed")
        tag.WeightDirty()
        tag.Message(editor.c4d.MSG_UPDATE);obj.Message(editor.c4d.MSG_UPDATE)
    return "get_skin_weights",base,before,desired,mutate

def guard_delete(editor,removed):
    c4d=editor.c4d
    if type(getattr(c4d,"Tweights",None)) is not int:return
    rows,_,_=inventory(editor.doc)
    targets=[obj for ident,(obj,_) in zip(editor.object_order,rows) if editor.oid(ident) in removed]
    for ident,(obj,_) in zip(editor.object_order,rows):
        if editor.oid(ident) in removed:continue
        for tag in obj.GetTags():
            if tag.GetType()!=c4d.Tweights:continue
            count=tag.GetJointCount()
            if type(count) is not int or not 0<=count<=4096:raise Rejected("weight dependency budget")
            for i in range(count):
                joint=tag.GetJoint(i,editor.doc)
                if joint is None or any(joint==target for target in targets):
                    raise Rejected("joint referenced by surviving weight tag")
