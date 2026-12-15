"""Reviewed direct Python SDK signature family, independent of host imports.

These are semantic reader contracts, not a claim that a similarly named
discovered C++ declaration has the same ABI or ownership behavior.
Adding a row uses the generic interpreter, not a new operation endpoint.
"""
from capability_registry.registry import key_for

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

def reader_contracts():
    rows=[]
    for receiver,method,args,result,guard in SPECS:
        signature=receiver+"."+method+"("+",".join(args)+")->"+result
        rows.append({"id":key_for("sdk.python.reader.v1:"+signature),
                     "signature":signature,"receiver":receiver,"method":method,
                     "arguments":list(args),"result":result,"guard":guard,
                     "effect":"read","runtime_enabled":False,
                     "review_scope":"isolated_external_document",
                     "ownership":"borrowed_scoped_result" if result=="object_ref" else "copied_value"})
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
