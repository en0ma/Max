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
