"""Explicit production approval gate, separate from research and acceptance.

A trusted local operator supplies a signed approval payload, installed route
specifications and independent licensed runtime observations. This module
does not issue approvals, trust caller-selected keys, or activate a license.
HMAC authenticates local review provenance, not the truth of a host result.
"""
from dataclasses import dataclass
import hashlib
import hmac
import json
import time
from capability_registry.linker import Linker,Route,Context,HASH
from capability_registry.dispatcher import Dispatcher,Handler

def encoded(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def digest(data): return hashlib.sha256(encoded(data)).hexdigest()
@dataclass(frozen=True)
class InstalledRoute:
    capability:str
    route_id:str
    strategy:str
    effect:str
    contract_sha256:str
    required_context:frozenset
    required_permissions:frozenset
    handler:Handler

def approved_routes(installed,approval,evidence,identity,key,*,now=None):
    if type(key) is not bytes or len(key)<32: raise ValueError("trusted approval key required")
    now=int(time.time()) if now is None else now
    if type(approval) is not dict or set(approval)!={"payload","signature"}: raise ValueError("invalid approval envelope")
    payload=approval["payload"]
    expected=hmac.new(key,encoded(payload),hashlib.sha256).hexdigest()
    if type(approval["signature"]) is not str or not hmac.compare_digest(expected,approval["signature"]):
        raise ValueError("approval signature mismatch")
    if (type(payload) is not dict or set(payload)!={"schema","identity","issued","expires","evidence_sha256","routes"} or
        payload["schema"]!=1 or payload["identity"]!=list(identity) or
        type(payload["issued"]) is not int or type(payload["expires"]) is not int or
        not payload["issued"]<=now<payload["expires"] or payload["expires"]-payload["issued"]>86400*30 or
        payload["evidence_sha256"]!=digest(evidence)):
        raise ValueError("approval scope, expiry or evidence mismatch")
    if (type(evidence) is not dict or set(evidence)!={"kind","fixture","licensed","identity","routes"} or
        evidence["kind"]!="licensed_route_execution" or evidence["fixture"] is not False or
        evidence["licensed"] is not True or evidence["identity"]!=list(identity)):
        raise ValueError("licensed runtime evidence required")
    def index(rows):
        out={}
        for r in rows:
            if not isinstance(r,dict) or type(r.get("route_id")) is not str or r["route_id"] in out:
                raise ValueError("duplicate route evidence")
            out[r["route_id"]]=r
        return out
    observations=index(evidence["routes"])
    approvals=index(payload["routes"])
    specs={r.route_id:r for r in installed}
    if len(specs)!=len(installed): raise ValueError("duplicate installed route")
    routes=[]; handlers={}
    for rid,a in approvals.items():
        spec=specs.get(rid); observed=observations.get(rid)
        if spec is None or observed is None or not isinstance(spec.handler,Handler):
            raise ValueError("uninstalled or unverified route")
        required={"route_id":rid,"capability":spec.capability,"strategy":spec.strategy,
                  "effect":spec.effect,"contract_sha256":spec.contract_sha256,
                  "required_context":sorted(spec.required_context),"required_permissions":sorted(spec.required_permissions)}
        if not HASH.fullmatch(spec.contract_sha256) or any(a.get(k)!=v or observed.get(k)!=v for k,v in required.items()):
            raise ValueError("reviewed route identity mismatch")
        if (set(a)!=set(required)|{"review_id","verification_id","equivalence_review"} or
            set(observed)!=set(required)|{"verification_id","success","independent_readback"} or
            not all(isinstance(a[k],str) and a[k] for k in ("review_id","verification_id")) or
            a["verification_id"]!=observed["verification_id"] or
            type(observed["success"]) is not int or observed["success"]<1 or
            observed["independent_readback"] is not True or
            (spec.strategy!="generated_cpp" and not a["equivalence_review"])):
            raise ValueError("incomplete independent route review")
        routes.append(Route(spec.capability,rid,spec.strategy,spec.effect,*identity,
            a["verification_id"],a["review_id"],spec.required_context,spec.required_permissions,
            runtime_verified=True,enabled=True,equivalence_review=a["equivalence_review"]))
        handlers[rid]=spec.handler
    if not routes: raise ValueError("empty production approval")
    return routes,handlers

class ProductionRuntime:
    """Trusted owner-thread embedding. Session permissions are supplied locally."""
    def __init__(self,inventory,installed,approval,evidence,identity,key):
        routes,handlers=approved_routes(installed,approval,evidence,identity,key)
        self.expires=approval["payload"]["expires"]
        self.identity=identity
        self.dispatcher=Dispatcher(Linker(inventory,routes),handlers)
    def open_session(self,session_id,context_provider):
        def context():
            ctx=context_provider()
            if (time.time()>=self.expires or not isinstance(ctx,Context) or
                (ctx.sdk_hash,ctx.host_build,ctx.binary_hash)!=self.identity or
                "isolated_scene_lab" in ctx.available_context):
                raise RuntimeError("production authorization expired or invalid context")
            return ctx
        self.dispatcher.open_session(session_id,context)
