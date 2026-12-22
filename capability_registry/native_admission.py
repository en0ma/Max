"""Compile trusted local native reviews into owner-dispatch routes.

The linked binary must match the host identity. Discovery, object compilation
and export evidence cannot authorize anything without an explicit local review.
The embedding supplies the typed native backend and independent observer; it
must resolve resource membership and contextual argument guards on the owner.
"""
import hashlib
import math
import struct
import re
from pathlib import Path
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe,describe_mutation
from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
from capability_registry.dispatcher import Handler
from capability_registry.linker import Route

SCOPE=frozenset({"isolated_scene_lab","native_discovery"})
REVIEW=re.compile(r"[A-Za-z0-9_.:-]{1,128}")
RESOURCE=re.compile(r"[a-f0-9]{32}:[1-9][0-9]{0,9}")
HASH=re.compile(r"[a-f0-9]{64}")

INT64_KINDS=("std::int64_t","omni::native_call::Int64Value")
def ordered(value,kind):
    return int(value) if kind in INT64_KINDS else value

def scalar(value,kind):
    if kind in INT64_KINDS:
        return type(value) is str and re.fullmatch(r"(?:0|-?[1-9][0-9]{0,18})",value) is not None and -(2**63)<=int(value)<2**63
    if kind=="std::int32_t":return type(value) is int and -(2**31)<=value<2**31
    if kind in ("bool","std::uint8_t"):return type(value) is bool
    return kind in ("double","float") and type(value) in (int,float) and abs(value)<=1e100 and math.isfinite(value)

def bounds(pair,kind):
    if type(pair) is not list or len(pair)!=2 or not all(scalar(v,kind) for v in pair) or ordered(pair[0],kind)>ordered(pair[1],kind):
        raise ValueError("invalid reviewed native bounds")
    return tuple(pair)

def inside(value,kind,limit):
    return scalar(value,kind) and ordered(limit[0],kind)<=ordered(value,kind)<=ordered(limit[1],kind)

def exact_float32(value):
    if type(value) not in (int,float) or not abs(value)<=3.4028234663852886e38:return False
    return struct.unpack('<f',struct.pack('<f',value))[0]==value

def argument_inside(value,kind,limit):
    if kind=="float" and not exact_float32(value):return False
    if kind in ("omni::native_call::VectorValue","omni::native_call::MatrixValue"):
        count=3 if kind.endswith("VectorValue") else 12
        return type(value) is list and len(value)==count and all(inside(v,"double",limit) for v in value)
    return inside(value,kind,limit)

def compile_admission(archive,object_evidence,link_evidence,reviews,identity,*,namespace,backend,observer):
    """Return inventory, acceptance routes and handlers; never auto-enable production.

    Backend contract: validate(receiver_type, receiver_id, signature_id, args)
    checks current document membership and method-specific contextual guards;
    read(signature_id, receiver_id, args) calls the typed native table.
    Observer is a separate trusted callable returning an independently observed
    value array, not the native call receipt. Both run only on the dispatcher owner.
    """
    sdk,host,binary=identity
    if (not HASH.fullmatch(sdk) or not HASH.fullmatch(binary) or not isinstance(host,str) or not host
        or not re.fullmatch(r"[a-f0-9]{32}",namespace) or not callable(observer)
        or not callable(getattr(backend,"validate",None)) or not callable(getattr(backend,"read",None))):
        raise ValueError("invalid native admission context")
    with Path(archive).open("rb") as source:
        if hashlib.file_digest(source,"sha256").hexdigest()!=sdk:raise ValueError("native SDK mismatch")
    if (type(reviews) is not dict or set(reviews)!={"schema_version","archive_sha256","binary_sha256","host_build","reviews"}
        or reviews["schema_version"]!=1 or reviews["archive_sha256"]!=sdk or reviews["binary_sha256"]!=binary
        or reviews["host_build"]!=host or link_evidence["report"].get("binary_sha256")!=binary):
        raise ValueError("review or linked binary identity mismatch")
    items=reviews["reviews"]
    if type(items) is not list or len(items)>4096:raise ValueError("review manifest limit")
    registry={"sdk_archive_sha256":sdk,"capabilities":[]}
    merge(registry,candidates(archive)[0]);merge_batch_evidence(registry,object_evidence);merge_link_evidence(registry,link_evidence)
    linked={r["id"] for r in link_evidence["results"] if r["status"]=="linked_export"}
    available={r["id"]:r for r in plan(archive)[0]}
    rows=[];routes=[];handlers={};seen=set()
    def handler(binding,limits,outlimit):
        ident=binding["id"];kind=binding["receiver"];argtypes=binding["arguments"];outtype=binding["result_type"];count=binding["components"]
        write=binding.get("effect")=="write"
        def validate(args):
            if set(args)!={"receiver_id","arguments"}:return False
            receiver,values=args["receiver_id"],args["arguments"]
            if (type(receiver) is not str or not RESOURCE.fullmatch(receiver) or not receiver.startswith(namespace+":")
                or type(values) is not list or len(values)!=len(argtypes)
                or not all(argument_inside(v,t,b) for v,t,b in zip(values,argtypes,limits))):return False
            return backend.validate(kind,receiver,ident,tuple(values)) is True
        def checked(values):
            if type(values) not in (tuple,list) or len(values)!=count or not all(inside(v,outtype,outlimit) for v in values):
                raise ValueError("native result codec mismatch")
            return list(values)
        def execute(args):
            function=backend.write if write else backend.read
            return {"value":checked(function(ident,args["receiver_id"],tuple(args["arguments"])))}
        def equal(a,b):
            if outtype in ("std::int32_t","std::uint8_t","std::int64_t"):return a==b
            return all(math.isclose(x,y,rel_tol=1e-12,abs_tol=1e-12) for x,y in zip(a,b))
        def verify(args,result):
            actual=checked(observer(binding["readback_id"] if write else ident,args["receiver_id"],
                                    () if write else tuple(args["arguments"])))
            value=result["value"]
            if write:
                requested=args["arguments"][0]
                wanted=checked(requested if type(requested) is list else [requested])
                if not equal(wanted,value):return False
            return equal(actual,value)
        return Handler(validate,execute,verify)
    for review in items:
        fields={"id","signature","review_id","argument_bounds","result_bounds"}
        if type(review) is not dict or set(review) not in (fields,fields|{"readback_id"}):
            raise ValueError("invalid native review")
        ident=review["id"]
        if type(ident) is not str or ident in seen or ident not in linked or ident not in available:
            raise ValueError("unlinked or duplicate native review")
        write="readback_id" in review
        if write:
            from binding_codegen.discovery_owner import policy_digest
            from capability_registry.native_mutation_review import describe_review
            from capability_registry.scene_catalog import contracts
            installed=link_evidence.get("owner_reviews",[])
            if (link_evidence.get("owner_policy_verified") is not True or
                link_evidence.get("owner_policy_sha256")!=policy_digest(sdk,installed) or
                not callable(getattr(backend,"write",None))):
                raise ValueError("compiled native mutation policy required")
            getter=review["readback_id"]
            if type(getter) is not str or getter not in linked or getter not in available:
                raise ValueError("linked native mutation readback required")
            mutation=describe_mutation(available[ident]);readback=describe(available[getter])
            policy=describe_review({**review,"guard":"value_write"},
                {ident:mutation} if mutation else {},{getter:readback} if readback else {},
                {r["id"] for r in contracts()})
            if sum(row==policy for row in installed)!=1:raise ValueError("native mutation review differs from compiled policy")
            binding={**mutation,**policy,"effect":"write"}
        else:binding=describe(available[ident])
        if (binding is None or binding["signature"]!=review["signature"] or type(review["review_id"]) is not str
            or not REVIEW.fullmatch(review["review_id"])):
            raise ValueError("unsupported or mismatched native review")
        seen.add(ident)
        limits=review["argument_bounds"]
        if type(limits) is not list or len(limits)!=len(binding["arguments"]):raise ValueError("argument bounds mismatch")
        limits=tuple(bounds(pair,"double" if t.endswith(("VectorValue","MatrixValue")) else t)
                     for pair,t in zip(limits,binding["arguments"]))
        outlimit=bounds(review["result_bounds"],binding["result_type"])
        rid="discovery.acceptance:"+ident
        effect="write" if write else "read"
        rows.append({**binding,"effect":effect,"runtime_enabled":False,"execution_strategy":"generated_cpp",
            "review_id":review["review_id"],"argument_bounds":[list(b) for b in limits],"result_bounds":list(outlimit)})
        routes.append(Route(ident,rid,"generated_cpp",effect,sdk,host,binary,"",review["review_id"],SCOPE,
                            frozenset(),acceptance_only=True))
        handlers[rid]=handler(binding,limits,outlimit)
    rows.sort(key=lambda r:r["id"]);routes.sort(key=lambda r:r.capability)
    return {"schema_version":1,"runtime_enabled":False,"capabilities":rows},routes,handlers
