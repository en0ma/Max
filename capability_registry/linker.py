"""Deterministic capability resolution, not execution.

Research inventory is untrusted for authorization. Only an independently
reviewed, locally supplied route catalog can authorize a runtime route.
No dynamic import, arbitrary code execution, or automatic fallback on failure.
"""
from dataclasses import dataclass
from collections import Counter
import re

ID = re.compile(r"^ob:[0-9a-f]{32}$")
HASH = re.compile(r"^[0-9a-fA-F]{64}$")
STRATEGIES = ("generated_cpp","dynamic_parameter","reflection","registered_command","composition","sdk_python")
EFFECTS = ("read","write","interactive")
PRIORITY = {s:i for i,s in enumerate(STRATEGIES)}

@dataclass(frozen=True)
class Route:
    capability: str
    route_id: str
    strategy: str
    effect: str
    sdk_hash: str
    host_build: str
    binary_hash: str
    verification_id: str
    review_id: str
    required_context: frozenset
    required_permissions: frozenset
    runtime_verified: bool=False
    enabled: bool=False
    # Explicitly reviewed equivalent implementation, not inferred from names.
    equivalence_review: str=""
    acceptance_only: bool=False

@dataclass(frozen=True)
class Context:
    sdk_hash: str
    host_build: str
    binary_hash: str
    session_id: str
    available_context: frozenset
    permissions: frozenset
    owner_thread: bool=False

@dataclass(frozen=True)
class Decision:
    status: str
    capability: str
    route_id: str|None=None
    strategy: str|None=None
    rejected: tuple=()

def valid_route(r):
    return (isinstance(r,Route) and ID.fullmatch(r.capability) and
        isinstance(r.route_id,str) and bool(r.route_id) and
        r.strategy in STRATEGIES and r.effect in EFFECTS and
        HASH.fullmatch(r.sdk_hash) and HASH.fullmatch(r.binary_hash) and
        bool(r.host_build) and isinstance(r.required_context,frozenset) and
        isinstance(r.required_permissions,frozenset) and
        all(isinstance(x,str) and x for x in r.required_context|r.required_permissions))

class Linker:
    def __init__(self,inventory,reviewed_routes=(),*,acceptance_mode=False):
        self.acceptance_mode=acceptance_mode is True
        self.capabilities={}
        for item in inventory.get("capabilities",[]):
            key=item["id"]
            if not ID.fullmatch(key) or key in self.capabilities:
                raise ValueError("invalid or duplicate capability identity")
            self.capabilities[key]=item
        self.routes={}
        seen=set()
        for r in reviewed_routes:
            if not valid_route(r) or r.capability not in self.capabilities or r.route_id in seen:
                raise ValueError("invalid, unknown or duplicate reviewed route")
            seen.add(r.route_id)
            self.routes.setdefault(r.capability,[]).append(r)
    def resolve(self,capability,context,requested_effect="read",allowed_strategies=STRATEGIES):
        if capability not in self.capabilities:
            return Decision("unknown_capability",capability)
        if requested_effect not in EFFECTS:
            return Decision("invalid_effect",capability)
        if not isinstance(context,Context) or not context.session_id or not context.owner_thread:
            return Decision("invalid_host_context",capability)
        if not set(allowed_strategies)<=set(STRATEGIES):
            return Decision("invalid_strategy",capability)
        candidates=[]
        rejected=[]
        for r in self.routes.get(capability,()):
            reason=None
            # Acceptance contracts are isolated from production routes. They
            # may be exercised to obtain evidence, never marked verified in advance.
            if r.acceptance_only:
                if not self.acceptance_mode or r.enabled or r.runtime_verified or r.verification_id or not r.review_id or "isolated_scene_lab" not in context.available_context:
                    reason="acceptance_scope_required"
            elif self.acceptance_mode or not r.enabled or not r.runtime_verified or not r.verification_id or not r.review_id:
                reason="missing_runtime_review"
            if reason is not None:
                pass
            elif r.sdk_hash.lower()!=context.sdk_hash.lower() or r.host_build!=context.host_build or r.binary_hash.lower()!=context.binary_hash.lower():
                reason="host_identity_mismatch"
            elif r.effect!=requested_effect:
                reason="effect_mismatch"
            elif r.strategy not in allowed_strategies:
                reason="strategy_excluded"
            elif r.strategy!="generated_cpp" and not r.equivalence_review and not r.acceptance_only:
                reason="missing_equivalence_review"
            elif not r.required_context<=context.available_context:
                reason="missing_context"
            elif not (r.required_permissions|frozenset({"capability:"+capability,"effect:"+requested_effect}))<=context.permissions:
                reason="permission_denied"
            if reason:
                rejected.append((r.route_id,reason))
            else:
                candidates.append(r)
        if not candidates:
            return Decision("no_verified_route",capability,rejected=tuple(sorted(rejected)))
        # Preference is deterministic, not proof of speed or quality.
        chosen=min(candidates,key=lambda r:(PRIORITY[r.strategy],r.route_id))
        return Decision("resolved",capability,chosen.route_id,chosen.strategy,tuple(sorted(rejected)))

def summarize(inventory):
    # Never reconstruct authorization from compile/link-only research evidence.
    linker=Linker(inventory)
    return {"known_capabilities":len(linker.capabilities),"authorized_routes":0,
            "inventory_evidence":dict(Counter(x.get("best_evidence","unknown") for x in linker.capabilities.values())),
            "runtime_enabled":False}
