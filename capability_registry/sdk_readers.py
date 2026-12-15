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


def native_contracts():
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
    for row in reader_contracts()+writer_contracts():
        fields={"receiver_id":copy.deepcopy(IDENT)}
        for i,kind in enumerate(row["arguments"]):
            field=copy.deepcopy(codecs[kind])
            if row["effect"]=="write" and kind=="vector":
                field["items"]["minimum"],field["items"]["maximum"]=row["bounds"]
            if kind=="integer" and row["guard"]=="point_index":
                field.update(minimum=0,maximum=999999)
            fields["a"+str(i)]=field
        rows.append({**row,"name":"sdk."+row["receiver"]+"."+row["method"],
            "description":"Native Cinema 4D Python SDK "+row["signature"],
            "kind":"native_signature","execution_strategy":"sdk_python",
            "input_schema":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False},
            "output_schema":{"type":"object"}})
    return rows
