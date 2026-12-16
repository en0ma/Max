"""Compile trusted local native reviews into owner-dispatch routes.

The linked binary must match the host identity. Discovery, object compilation
and export evidence cannot authorize anything without an explicit local review.
The embedding supplies the typed native backend and independent observer; it
must resolve resource membership and contextual argument guards on the owner.
"""
import hashlib
import math
import re
from pathlib import Path
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe
from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
from capability_registry.dispatcher import Handler
from capability_registry.linker import Route

SCOPE=frozenset({"isolated_scene_lab","native_discovery"})
REVIEW=re.compile(r"[A-Za-z0-9_.:-]{1,128}")
RESOURCE=re.compile(r"[a-f0-9]{32}:[1-9][0-9]{0,9}")
HASH=re.compile(r"[a-f0-9]{64}")

def scalar(value,kind):
    if kind=="std::int32_t":return type(value) is int and -(2**31)<=value<2**31
    return kind=="double" and type(value) in (int,float) and abs(value)<=1e100 and math.isfinite(value)

def bounds(pair,kind):
    if type(pair) is not list or len(pair)!=2 or not all(scalar(v,kind) for v in pair) or pair[0]>pair[1]:
        raise ValueError("invalid reviewed native bounds")
    return tuple(pair)

def inside(value,kind,limit):
    return scalar(value,kind) and limit[0]<=value<=limit[1]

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
        def validate(args):
            if set(args)!={"receiver_id","arguments"}:return False
            receiver,values=args["receiver_id"],args["arguments"]
            if (type(receiver) is not str or not RESOURCE.fullmatch(receiver) or not receiver.startswith(namespace+":")
                or type(values) is not list or len(values)!=len(argtypes)
                or not all(inside(v,t,b) for v,t,b in zip(values,argtypes,limits))):return False
            return backend.validate(kind,receiver,ident,tuple(values)) is True
        def checked(values):
            if type(values) not in (tuple,list) or len(values)!=count or not all(inside(v,outtype,outlimit) for v in values):
                raise ValueError("native result codec mismatch")
            return list(values)
        def execute(args):
            return {"value":checked(backend.read(ident,args["receiver_id"],tuple(args["arguments"])))}
        def verify(args,result):
            actual=checked(observer(ident,args["receiver_id"],tuple(args["arguments"])))
            value=result["value"]
            if outtype=="std::int32_t":return actual==value
            return all(math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) for a,b in zip(actual,value))
        return Handler(validate,execute,verify)
    for review in items:
        if type(review) is not dict or set(review)!={"id","signature","review_id","argument_bounds","result_bounds"}:
            raise ValueError("invalid native review")
        ident=review["id"]
        if type(ident) is not str or ident in seen or ident not in linked or ident not in available:
            raise ValueError("unlinked or duplicate native review")
        binding=describe(available[ident])
        if (binding is None or binding["signature"]!=review["signature"] or type(review["review_id"]) is not str
            or not REVIEW.fullmatch(review["review_id"])):
            raise ValueError("unsupported or mismatched native review")
        seen.add(ident)
        limits=review["argument_bounds"]
        if type(limits) is not list or len(limits)!=len(binding["arguments"]):raise ValueError("argument bounds mismatch")
        limits=tuple(bounds(pair,t) for pair,t in zip(limits,binding["arguments"]))
        outlimit=bounds(review["result_bounds"],binding["result_type"])
        rid="discovery.acceptance:"+ident
        rows.append({**binding,"effect":"read","runtime_enabled":False,"execution_strategy":"generated_cpp",
            "review_id":review["review_id"],"argument_bounds":[list(b) for b in limits],"result_bounds":list(outlimit)})
        routes.append(Route(ident,rid,"generated_cpp","read",sdk,host,binary,"",review["review_id"],SCOPE,
                            frozenset(),acceptance_only=True))
        handlers[rid]=handler(binding,limits,outlimit)
    rows.sort(key=lambda r:r["id"]);routes.sort(key=lambda r:r.capability)
    return {"schema_version":1,"runtime_enabled":False,"capabilities":rows},routes,handlers
