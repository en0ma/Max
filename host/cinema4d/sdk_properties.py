"""Direct SDK description identities; discovery is not write authorization.

The trusted embedding chooses exact receiver types for bounded scalar/vector
reads. Writes still require a reviewed field policy, live editability and
snapshot/readback. IDs are derived from the actual complete native path, not
from a label or caller-supplied numeric ID. No SDK objects leave the owner.
"""
import hashlib
import json

PREFIX="sdkp:"
CODECS={"DTYPE_REAL":"Float","DTYPE_LONG":"Int32","DTYPE_BOOL":"Bool","DTYPE_VECTOR":"Vector"}

def property_id(receiver,path):
    return PREFIX+hashlib.sha256(json.dumps([receiver,path],separators=(",",":")).encode()).hexdigest()

def description_rows(c4d,obj):
    """Return visible exact paths; duplicate paths are never callable."""
    entries=[]
    counts={}
    for index,(bc,descid,_) in enumerate(obj.GetDescription(c4d.DESCFLAGS_DESC_NONE)):
        if index>=4096:raise ValueError("description limit")
        depth=descid.GetDepth()
        if bc is None or bc.GetBool(c4d.DESC_HIDE) or not 1<=depth<=16:continue
        path=tuple((descid[i].id,descid[i].dtype,descid[i].creator) for i in range(depth))
        counts[path]=counts.get(path,0)+1
        entries.append((bc,descid,path))
    return [(bc,descid,path,counts[path]==1) for bc,descid,path in entries]

def reviewed_names(rules,receiver,path):
    return sorted(name for name,rule in rules.items() if rule["type"]==receiver and
        len(rule["path"])==len(path) and all(
            n==actual[0] and dtype==actual[1] and (creator==-1 or creator==actual[2])
            for (n,dtype,creator),actual in zip(rule["path"],path)))

def direct_read_rule(c4d,receiver,path,read_types):
    # No dynamic reads of unknown plugin receivers, custom nested user data,
    # resource links, strings/paths, buttons, containers or arbitrary code.
    if receiver not in read_types or len(path)!=1:return None
    dtype=path[0][1]
    matches=[codec for symbol,codec in CODECS.items() if getattr(c4d,symbol,None)==dtype]
    if len(matches)!=1:return None
    return {"type":receiver,"path":path,"codec":matches[0],"read_only":True}

def compile_symbolic_rules(c4d,specs):
    """Compile a locally reviewed declarative property manifest to SDK paths.

    Missing SDK constants are reported, never guessed. The caller cannot
    supply specs through an agent capability.
    """
    rules={};unavailable=[]
    for name,receiver,field,codec,minimum,maximum,enums in specs:
        if name in rules or name in unavailable:raise ValueError("duplicate property policy")
        dtype=next((symbol for symbol,kind in CODECS.items() if kind==codec),None)
        if dtype is None or minimum>maximum:raise ValueError("invalid property policy")
        symbols=[receiver,field,dtype,*enums]
        if any(not isinstance(s,str) or not s.isidentifier() for s in symbols):
            raise ValueError("invalid symbolic property policy")
        values=[getattr(c4d,s,None) for s in symbols]
        if any(type(v) is not int for v in values):
            unavailable.append(name);continue
        kind,ident,native_dtype,*choices=values
        rule={"type":kind,"path":((ident,native_dtype,-1),),"codec":codec,"minimum":minimum,"maximum":maximum}
        if enums:rule["choices"]=dict(zip(enums,choices))
        rules[name]=rule
    return rules,unavailable
