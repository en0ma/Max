"""Binary-bound, document-relative persistence checks for discovered setters.

Only trusted local configuration supplies a document observer. It must read
the given document, not an active document, receipt, or cached native pointer.
The observer revision is an explicit local semantic-review identity.
"""
import hashlib
import json
import math
from threading import get_ident
from binding_codegen.discovery_owner import policy_digest
from capability_registry.native_admission import REVIEW,HASH,inside

def canonical(value):
    return json.loads(json.dumps(value,sort_keys=True,allow_nan=False))

class PersistencePolicy:
    def __init__(self,identity,link_evidence,observer,revision):
        sdk,host,binary=identity
        rows=link_evidence.get("owner_reviews",[])
        marker=link_evidence.get("owner_policy_sha256")
        report=link_evidence.get("report",{})
        if (not HASH.fullmatch(sdk) or not HASH.fullmatch(binary) or
            report.get("archive_sha256")!=sdk or report.get("binary_sha256")!=binary or
            link_evidence.get("owner_policy_verified") is not True or marker!=policy_digest(sdk,rows) or
            not callable(observer) or type(revision) is not str or not REVIEW.fullmatch(revision)):
            raise ValueError("invalid discovery persistence policy")
        linked={r["id"] for r in link_evidence["results"] if r["status"]=="linked_export"}
        self.rows={r["id"]:canonical(r) for r in rows if r["guard"]=="value_write"}
        if not self.rows or any(r["id"] not in linked or r["readback_id"] not in linked for r in self.rows.values()):
            raise ValueError("unlinked persistence review")
        self.identity=tuple(identity);self.marker=marker;self.observer=observer;self.owner=get_ident()
        self.digest=hashlib.sha256(json.dumps([identity,marker,revision],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    def check(self):
        if get_ident()!=self.owner:raise RuntimeError("wrong persistence owner")
    def journal(self,snapshot=None):
        return DiscoveryJournal(self,snapshot)

class DiscoveryJournal:
    def __init__(self,policy,snapshot=None):
        policy.check();self.policy=policy;self.entries={}
        if snapshot is not None:
            if (type(snapshot) is not dict or set(snapshot)!={"policy","entries"} or snapshot["policy"]!=policy.digest or
                type(snapshot["entries"]) is not list or not 1<=len(snapshot["entries"])<=4096):
                raise ValueError("discovery checkpoint policy mismatch")
            for entry in snapshot["entries"]:
                if type(entry) is not dict or set(entry)!={"setter","receiver","value"}:raise ValueError("invalid discovery entry")
                key=self._key(entry["setter"],entry["receiver"])
                if key in self.entries:raise ValueError("duplicate discovery entry")
                self.entries[key]=self._value(key[0],entry["value"])
    def _key(self,setter,receiver):
        if setter not in self.policy.rows or type(receiver) is not int or not 1<=receiver<=0xffffffff:
            raise ValueError("invalid discovery resource")
        return setter,receiver
    def _value(self,setter,values):
        row=self.policy.rows[setter]
        if type(values) not in (list,tuple) or len(values)!=row["components"] or not all(
            inside(v,row["result_type"],row["result_bounds"]) for v in values):
            raise ValueError("invalid discovery persisted value")
        return list(values)
    def record(self,doc,setter,receiver,values):
        self.policy.check();key=self._key(setter,receiver)
        if key not in self.entries and len(self.entries)>=4096:raise ValueError("discovery persistence budget")
        value=self._value(setter,values)
        previous=self.entries.get(key)
        self.entries[key]=value
        try:self.verify(doc)
        except Exception:
            if previous is None:del self.entries[key]
            else:self.entries[key]=previous
            raise
    def verify(self,doc):
        self.policy.check()
        for (setter,receiver),expected in self.entries.items():
            row=self.policy.rows[setter]
            actual=self._value(setter,self.policy.observer(doc,row["readback_id"],receiver))
            if row["result_type"]=="std::int32_t":
                equal=actual==expected
            else:equal=all(math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) for a,b in zip(actual,expected))
            if not equal:raise RuntimeError("discovery property persistence mismatch")
    def snapshot(self):
        self.policy.check()
        return {"policy":self.policy.digest,"entries":[{"setter":s,"receiver":r,"value":list(v)}
            for (s,r),v in sorted(self.entries.items())]}
