"""Identity-bound execution observations; never an authorization or attestation."""
import hashlib
import json
from capability_registry.scene_catalog import contracts

def contract_digest():
    return hashlib.sha256(json.dumps(contracts(),sort_keys=True,separators=(",",":")).encode()).hexdigest()

def report(identity,counts,*,fixture):
    rows=contracts()
    return {"evidence":"scene_owner_execution_observations","fixture":fixture,"runtime_enabled":False,
            "sdk_sha256":identity[0],"host_build":identity[1],"binary_sha256":identity[2],
            "contract_sha256":contract_digest(),
            "capabilities":[{"id":r["id"],"name":r["name"],"success":counts.get(r["opcode"],(0,0))[0],
                             "rejected":counts.get(r["opcode"],(0,0))[1]} for r in rows]}

def validate(observed,identity,expected_calls,*,fixture=False):
    """Validate against trusted caller-supplied identity and exact reviewed contract."""
    if type(observed) is not dict or type(expected_calls) is not int or expected_calls<1: return False
    rows=contracts()
    values=observed.get("capabilities")
    if type(values) is not list or len(values)!=len(rows): return False
    counts={}
    for r,v in zip(rows,values):
        if type(v) is not dict or set(v)!={"id","name","success","rejected"}: return False
        if v["id"]!=r["id"] or v["name"]!=r["name"]: return False
        if type(v["success"]) is not int or type(v["rejected"]) is not int or v["success"]<1 or v["rejected"]<0: return False
        counts[r["opcode"]]=(v["success"],v["rejected"])
    return sum(a+b for a,b in counts.values())==expected_calls and observed==report(identity,counts,fixture=fixture) and observed["fixture"] is fixture and observed["runtime_enabled"] is False
