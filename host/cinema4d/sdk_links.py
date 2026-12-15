"""Reviewed native InExcludeData reference codec.

The policy names the receiver, SDK property and permitted target families.
The runtime resolves links to scoped document objects rather than accepting
native IDs or pointers. Append preserves existing entry order and flags.
"""
from host.cinema4d.sdk_properties import property_id

SPECS={"mograph.effectors":("Omgcloner","ID_MG_MOTIONGENERATOR_EFFECTORLIST",("Omgplain","Omgrandom"))}

def rule(c4d,obj,name_or_id,path=None):
    matches=[]
    for name,(receiver,field,targets) in SPECS.items():
        values=[getattr(c4d,k,None) for k in (receiver,field,"CUSTOMDATATYPE_INEXCLUDE_LIST")]
        if any(type(v) is not int for v in values) or obj.GetType()!=values[0]:continue
        kind,ident,dtype=values
        if path is not None:
            if len(path)!=1 or path[0][:2]!=(ident,dtype):continue
            if name_or_id not in (name,property_id(kind,path)):continue
        elif name_or_id!=name:continue
        target_types={getattr(c4d,t,None) for t in targets}
        matches.append((name,ident,dtype,{t for t in target_types if type(t) is int}))
    return matches[0] if len(matches)==1 else None

def resolve(editor,obj,parameter,write):
    from host.cinema4d.external_editor import Rejected
    c4d=editor.c4d;matches=[]
    for bc,descid,path,unique in editor._property_entries(obj):
        spec=rule(c4d,obj,parameter,path)
        if unique and spec is not None:matches.append((bc,descid,spec))
    if len(matches)!=1:raise Rejected("unreviewed or ambiguous resource link property")
    bc,descid,spec=matches[0]
    if write and (bc.GetBool(c4d.DESC_READONLY) or not obj.GetEnabling(descid) or obj.GetCTracks()):
        raise Rejected("resource link property not editable")
    return descid,spec

def read(editor,args,doc):
    from host.cinema4d.external_editor import Rejected
    from host.cinema4d.external_document import inventory
    obj=editor.locate(args["object_id"],doc=doc)
    descid,_=resolve(editor,obj,args["parameter"],False)
    data=obj.GetParameter(descid,editor.c4d.DESCFLAGS_GET_NONE)
    if not isinstance(data,editor.c4d.InExcludeData):raise Rejected("native link list required")
    count=data.GetObjectCount()
    if type(count) is not int or not 0<=count<=128:raise Rejected("resource link list budget")
    rows,_,_=inventory(doc);entries=[]
    for i in range(count):
        target=data.ObjectFromIndex(doc,i);flags=data.GetFlags(i)
        matches=[ident for ident,(native,_) in zip(editor.object_order,rows) if native==target] if target is not None else []
        if len(matches)!=1:raise Rejected("unresolved native resource link")
        if type(flags) is not int or not 0<=flags<=2147483647:raise Rejected("invalid resource link flags")
        entries.append({"object_id":editor.oid(matches[0]),"flags":flags})
    return {"entries":entries}

def prepare_append(editor,args):
    from host.cinema4d.external_editor import Rejected
    c4d=editor.c4d;obj=editor.locate(args["object_id"]);target=editor.locate(args["target_id"])
    descid,spec=resolve(editor,obj,args["parameter"],True)
    name,_,_,target_types=spec
    if target.GetType() not in target_types or target==obj or target.GetUp() is not None:
        raise Rejected("reviewed top-level resource target required")
    base={"object_id":args["object_id"],"parameter":name}
    before=read(editor,base,editor.doc)
    if len(before["entries"])>=128 or any(e["object_id"]==args["target_id"] for e in before["entries"]):
        raise Rejected("duplicate or full resource link list")
    source=obj.GetParameter(descid,c4d.DESCFLAGS_GET_NONE)
    data=c4d.InExcludeData(source)
    if not data.InsertObject(target,1):raise Rejected("native link append failed")
    desired={"entries":[*before["entries"],{"object_id":args["target_id"],"flags":1}]}
    def mutate():
        if not obj.SetParameter(descid,data,c4d.DESCFLAGS_SET_NONE):raise RuntimeError("SDK link write failed")
        obj.Message(c4d.MSG_UPDATE)
    return "get_resource_links",base,before,desired,mutate

def guard_delete(editor,removed):
    """Do not remove an effector referenced by a surviving reviewed cloner."""
    from host.cinema4d.external_editor import Rejected
    from host.cinema4d.external_document import inventory
    from host.cinema4d.skin_weights import guard_delete as guard_weights
    guard_weights(editor,removed)
    c4d=editor.c4d
    if any(type(getattr(c4d,k,None)) is not int for k in ("Omgcloner","ID_MG_MOTIONGENERATOR_EFFECTORLIST","CUSTOMDATATYPE_INEXCLUDE_LIST")):
        return
    rows,_,_=inventory(editor.doc)
    for ident,(obj,_) in zip(editor.object_order,rows):
        source=editor.oid(ident)
        if source in removed or obj.GetType()!=c4d.Omgcloner:continue
        result=read(editor,{"object_id":source,"parameter":"mograph.effectors"},editor.doc)
        if any(e["object_id"] in removed for e in result["entries"]):
            raise Rejected("resource referenced by surviving cloner")
