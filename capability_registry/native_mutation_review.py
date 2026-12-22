"""Semantic review compiler for bounded nonstructural native setters.

A Set* spelling is not proof of semantics. Only an explicit trusted review
may pair an exact linked setter with its independently observed getter.
"""
from binding_codegen.discovery_dispatch import describe_mutation

FIELDS={"id","signature","review_id","argument_bounds","result_bounds","guard","readback_id"}
VALUE_TYPES={"std::int32_t":("std::int32_t",1),"double":("double",1),
             "omni::native_call::VectorValue":("double",3),"omni::native_call::MatrixValue":("double",12)}

def describe_review(item,writable,readable,existing=()):
    from capability_registry.native_admission import bounds,REVIEW
    if type(item) is not dict or set(item)!=FIELDS or item["guard"]!="value_write":
        raise ValueError("invalid native mutation review")
    ident=item["id"];readback=item["readback_id"]
    if type(ident) is not str or type(readback) is not str or ident in existing:
        raise ValueError("invalid native mutation identity")
    write=writable.get(ident);read=readable.get(readback)
    if (write is None or read is None or write["signature"]!=item["signature"] or
        write["receiver"]!="BaseObject" or read["receiver"]!="BaseObject" or read["arguments"]!=[] or
        len(write["arguments"])!=1 or write["arguments"][0] not in VALUE_TYPES or
        type(item["review_id"]) is not str or not REVIEW.fullmatch(item["review_id"])):
        raise ValueError("unsupported native mutation pairing")
    kind,count=VALUE_TYPES[write["arguments"][0]]
    if (read["result_type"],read["components"])!=(kind,count):
        raise ValueError("native mutation getter codec mismatch")
    limits=item["argument_bounds"]
    if type(limits) is not list or len(limits)!=1:raise ValueError("mutation argument bounds")
    lo,hi=bounds(limits[0],kind);outlo,outhi=bounds(item["result_bounds"],kind)
    if not outlo<=lo<=hi<=outhi:raise ValueError("mutation bounds outside readback")
    return {**item,"argument_bounds":[[lo,hi]],"result_bounds":[outlo,outhi],
            "receiver":"BaseObject","components":count,"result_type":kind}
