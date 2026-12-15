"""Reviewed direct Python SDK signature family, independent of host imports.

These are semantic reader contracts, not a claim that a similarly named
discovered C++ declaration has the same ABI or ownership behavior.
Adding a row uses the generic interpreter, not a new operation endpoint.
"""
from capability_registry.registry import key_for
import re

SPECS=(
    ("node","GetName",(),"text",None),
    ("node","GetType",(),"integer",None),
    ("object","GetRelPos",(),"vector",None),
    ("object","GetRelRot",(),"vector",None),
    ("object","GetRelScale",(),"vector",None),
    ("object","GetMg",(),"matrix",None),
    ("object","GetUp",(),"object_ref",None),
    ("object","GetDown",(),"object_ref",None),
    ("object","GetNext",(),"object_ref",None),
    ("point","GetPointCount",(),"count",None),
    ("point","GetPoint",("integer",),"vector","point_index"),
    ("polygon","GetPolygonCount",(),"count",None),
    ("spline","IsClosed",(),"boolean",None),
)

def reader_contracts(policy=()):
    """Compile local semantic reviews, not agent-provided method names.

    A local review ID records a decision, not licensed runtime evidence.
    """
    if type(policy) not in (list,tuple) or len(policy)>1024:
        raise ValueError("invalid native reader policy")
    specs=[(*spec,None) for spec in SPECS]
    existing={(r,m) for r,m,_,_,_ in SPECS}
    for item in policy:
        if type(item) is not dict or set(item)!={"receiver","method","arguments","result","guard","review_id"}:
            raise ValueError("invalid native reader policy entry")
        receiver,method,args,result,guard,review=(item[k] for k in ("receiver","method","arguments","result","guard","review_id"))
        if (receiver not in ("node","object","point","polygon","spline") or
            type(method) is not str or not re.fullmatch(r"(Get|Is|Has)[A-Za-z0-9_]{1,100}",method) or
            type(args) is not list or args not in ([],["integer"]) or
            result not in ("text","integer","count","boolean","vector","matrix","object_ref") or
            type(review) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",review) or
            (receiver,method) in existing):
            raise ValueError("unsupported native reader policy")
        if (args==[] and guard is not None) or (args==["integer"] and
            not ((guard=="point_index" and receiver in ("point","polygon","spline")) or
                 (guard=="polygon_index" and receiver=="polygon"))):
            raise ValueError("unsupported native reader guard")
        existing.add((receiver,method))
        specs.append((receiver,method,args,result,guard,review))
    rows=[]
    for receiver,method,args,result,guard,review in specs:
        signature=receiver+"."+method+"("+",".join(args)+")->"+result
        row={"id":key_for("sdk.python.reader.v1:"+signature),
             "signature":signature,"receiver":receiver,"method":method,
             "arguments":list(args),"result":result,"guard":guard,
             "effect":"read","runtime_enabled":False,
             "review_scope":"isolated_external_document",
             "ownership":"borrowed_scoped_result" if result=="object_ref" else "copied_value"}
        if review is not None:row["local_review_id"]=review
        rows.append(row)
    if len({r["id"] for r in rows})!=len(rows):raise ValueError("duplicate SDK reader contract")
    return rows


# Each writer is paired with an independent canonical reader and a field
# in its result. Bounds and ownership are reviewed semantics, not inferred
# from a Set* prefix. Reuse the existing journal keys across invocation modes.
WRITER_SPECS=(
    ("object","SetRelPos",("vector",),"get_transform","position",(-1e9,1e9),None),
    ("object","SetRelRot",("vector",),"get_transform","rotation",(-1e9,1e9),None),
    ("object","SetRelScale",("vector",),"get_transform","scale",(1e-6,1e6),None),
    ("object","SetName",("text",),"get_name","name",None,None),
    ("point","SetPoint",("integer","vector"),"get_point","value",(-1e9,1e9),"point_index"),
)

def writer_contracts():
    rows=[]
    for receiver,method,args,readback,field,bounds,guard in WRITER_SPECS:
        signature=receiver+"."+method+"("+",".join(args)+")->void"
        rows.append({"id":key_for("sdk.python.writer.v1:"+signature),
            "signature":signature,"receiver":receiver,"method":method,"arguments":list(args),
            "effect":"write","result":"verified_readback","readback":readback,"field":field,
            "bounds":list(bounds) if bounds else None,"guard":guard,"runtime_enabled":False,
            "review_scope":"isolated_external_document","ownership":"existing_scoped_receiver",
            "requires":["active_transaction","typed_arguments","independent_readback","save_reopen"]})
    if len({r["id"] for r in rows})!=len(rows):raise ValueError("duplicate SDK writer contract")
    return rows


def native_contracts(reader_policy=()):
    """Each reviewed signature is itself an operational Genome identity.

    Inputs are generated from the signature's argument codecs. There is no
    nested method selector and no broad permission covering every setter.
    Python and C++ signature identities remain distinct until an explicit
    equivalence review proves their semantics and units coincide.
    """
    import copy
    from capability_registry.external_catalog import IDENT,NAME,VECTOR
    codecs={"integer":{"type":"integer","minimum":-2147483648,"maximum":2147483647},
            "vector":VECTOR,"text":NAME}
    rows=[]
    for row in reader_contracts(reader_policy)+writer_contracts():
        fields={"receiver_id":copy.deepcopy(IDENT)}
        for i,kind in enumerate(row["arguments"]):
            field=copy.deepcopy(codecs[kind])
            if row["effect"]=="write" and kind=="vector":
                field["items"]["minimum"],field["items"]["maximum"]=row["bounds"]
            if kind=="integer" and row["guard"] in ("point_index","polygon_index"):
                field.update(minimum=0,maximum=999999)
            fields["a"+str(i)]=field
        rows.append({**row,"name":"sdk."+row["receiver"]+"."+row["method"],
            "description":"Native Cinema 4D Python SDK "+row["signature"],
            "kind":"native_signature","execution_strategy":"sdk_python",
            "input_schema":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False},
            "output_schema":{"type":"object"}})
    return rows
