"""Reviewed direct Python SDK signature family, independent of host imports.

These are semantic reader contracts, not a claim that a similarly named
discovered C++ declaration has the same ABI or ownership behavior.
Adding a row uses the generic interpreter, not a new operation endpoint.
"""
from capability_registry.registry import key_for
import re
import math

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
    ("point","GetAllPoints",(),"vector_array",None),
    ("polygon","GetPolygonCount",(),"count",None),
    ("polygon","GetPolygon",("integer",),"polygon","polygon_index"),
    ("polygon","GetAllPolygons",(),"polygon_array",None),
    ("spline","IsClosed",(),"boolean",None),
    ("track","GetTrackCategory",(),"integer",None),
    ("curve","GetKeyCount",(),"count",None),
    ("key","GetValue",(),"float",None),
    ("key","GetTime",(),"time_seconds",None),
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
        if (receiver not in ("node","object","point","polygon","spline","material","tag","shader","track","curve","key") or
            type(method) is not str or not re.fullmatch(r"(Get|Is|Has)[A-Za-z0-9_]{1,100}",method) or
            type(args) is not list or args not in ([],["integer"]) or
            result not in ("text","integer","count","boolean","float","vector","matrix","object_ref","material_ref","vector_array","polygon_array","time_seconds") or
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
             "ownership":"borrowed_scoped_result" if result in ("object_ref","material_ref") else "copied_value"}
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
    ("material","SetName",("text",),"get_name","name",None,None),
    ("polygon","SetAllPoints",("vector_array",),"get_mesh","points",(-1e9,1e9),None),
    ("point","SetPoint",("integer","vector"),"get_point","value",(-1e9,1e9),"point_index"),
    ("polygon","SetPolygon",("integer","polygon"),"get_polygon","indices",None,"polygon_index"),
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


def local_writer_contracts(policy,readers):
    """Data-only reviewed setters with independent, exact reader signatures.

    Local extensions are deliberately nonstructural: no allocation, resource
    transfer, pointer arguments or graph edits. The embedding reviews effects
    and non-overlap with existing journaled fields before installing a row.
    """
    if type(policy) not in (list,tuple) or len(policy)>1024:raise ValueError("invalid native writer policy")
    available={r["id"]:r for r in readers if "local_review_id" in r}
    existing={method for _,method,_,_,_,_,_ in WRITER_SPECS}
    rows=[]
    used_readers=set()
    for item in policy:
        if type(item) is not dict or set(item)!={"receiver","method","reader_id","bounds","review_id"}:
            raise ValueError("invalid native writer policy entry")
        receiver,method,reader_id,bounds,review=(item[k] for k in ("receiver","method","reader_id","bounds","review_id"))
        read=available.get(reader_id) if type(reader_id) is str else None
        if (read is None or receiver!=read["receiver"] or receiver not in ("object","point","polygon","spline","material") or
            type(method) is not str or not re.fullmatch(r"Set[A-Za-z0-9_]{1,100}",method) or method in existing or
            type(review) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",review) or reader_id in used_readers):
            raise ValueError("unsupported native writer policy")
        kind=read["result"]
        if kind not in ("integer","float","vector","matrix","boolean","text"):
            raise ValueError("unsupported native writer value codec")
        if kind in ("integer","float","vector","matrix"):
            if (type(bounds) is not list or len(bounds)!=2 or any(type(v) not in (int,float) or
                not math.isfinite(v) or abs(v)>1e9 for v in bounds) or bounds[0]>bounds[1] or
                (kind=="integer" and any(type(v) is not int for v in bounds))):
                raise ValueError("invalid native writer bounds")
        elif bounds is not None:raise ValueError("unexpected native writer bounds")
        args=[*read["arguments"],kind]
        signature=receiver+"."+method+"("+",".join(args)+")->void"
        rows.append({"id":key_for("sdk.python.writer.v1:"+signature),"signature":signature,
            "receiver":receiver,"method":method,"arguments":args,"effect":"write","result":"verified_readback",
            "readback":"_native_reader_value","reader_id":reader_id,"field":"value","bounds":bounds,
            "guard":read["guard"],"runtime_enabled":False,"local_review_id":review,
            "review_scope":"isolated_external_document","ownership":"existing_scoped_receiver",
            "requires":["active_transaction","typed_arguments","nonstructural_review","independent_readback","save_reopen"]})
        existing.add(method);used_readers.add(reader_id)
    return rows

def native_contracts(reader_policy=(),writer_policy=(),call_policy=()):
    """Each reviewed signature is itself an operational Genome identity.

    Inputs are generated from the signature's argument codecs. There is no
    nested method selector and no broad permission covering every setter.
    Python and C++ signature identities remain distinct until an explicit
    equivalence review proves their semantics and units coincide.
    """
    import copy
    from capability_registry.external_catalog import IDENT,NAME,VECTOR,INDEX
    codecs={"integer":{"type":"integer","minimum":-2147483648,"maximum":2147483647},
            "vector":VECTOR,"matrix":{"type":"array","minItems":12,"maxItems":12,"items":{"type":"number","minimum":-1e9,"maximum":1e9}},
            "vector_array":{"type":"array","minItems":1,"maxItems":4096,"items":VECTOR},"polygon":{"type":"array","minItems":3,"maxItems":4,"items":INDEX},"text":NAME,"boolean":{"type":"boolean"},"float":{"type":"number","minimum":-1e9,"maximum":1e9}}
    rows=[]
    readers=reader_contracts(reader_policy)
    for row in readers+writer_contracts()+local_writer_contracts(writer_policy,readers):
        fields={"receiver_id":copy.deepcopy(IDENT)}
        for i,kind in enumerate(row["arguments"]):
            field=copy.deepcopy(codecs[kind])
            if row["effect"]=="write" and kind in ("vector","matrix"):
                field["items"]["minimum"],field["items"]["maximum"]=row["bounds"]
            if row["effect"]=="write" and kind=="vector_array":
                field["items"]["items"]["minimum"],field["items"]["items"]["maximum"]=row["bounds"]
            if kind=="integer" and i==0 and row["guard"] in ("point_index","polygon_index"):
                field.update(minimum=0,maximum=999999)
            elif row["effect"]=="write" and kind in ("integer","float") and i==len(row["arguments"])-1:
                field.update(minimum=row["bounds"][0],maximum=row["bounds"][1])
            fields["a"+str(i)]=field
        rows.append({**row,"name":"sdk."+row["receiver"]+"."+row["method"],
            "description":"Native Cinema 4D Python SDK "+row["signature"],
            "kind":"native_signature","execution_strategy":"sdk_python",
            "input_schema":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False},
            "output_schema":{"type":"object"}})
    from capability_registry.native_call_contracts import compile_calls
    extra=compile_calls(call_policy)
    if len({r["id"] for r in rows+extra})!=len(rows+extra):raise ValueError("duplicate native call identity")
    return rows+extra
