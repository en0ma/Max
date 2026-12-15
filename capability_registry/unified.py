"""Canonical operational inventory. Distinct semantics retain distinct IDs.

A catalog is descriptive, never authorization. No name-based equivalence:
native fixed-point and external floating-point operations may share names
but differ in units, preconditions, effects and output contracts.
"""
import copy
import hashlib
import json
from capability_registry.linker import ID
from capability_registry.scene_catalog import contracts as managed_contracts
from capability_registry.external_catalog import contracts as external_contracts
from capability_registry.composition import composition_catalog
from capability_registry.sdk_readers import reader_contracts,writer_contracts

def catalog(native=None):
    native=managed_contracts() if native is None else native
    out=[]
    seen=set()
    for scope,rows in (("managed",native+composition_catalog(native)),("external",external_contracts())):
        for row in rows:
            if not ID.fullmatch(row["id"]) or row["id"] in seen or row.get("runtime_enabled") is not False:
                raise ValueError("duplicate or enabled operational capability")
            seen.add(row["id"])
            contract=copy.deepcopy(row)
            # Syntax observation is evidence, not part of the contract.
            contract.pop("syntax_symbols_observed",None)
            digest=hashlib.sha256(json.dumps(contract,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
            out.append({**copy.deepcopy(row),"document_mode":scope,"contract_sha256":digest,
                        "execution_strategy":row.get("execution_strategy","sdk_python" if scope=="external" else "registered_command"),
                        "runtime_enabled":False})
    return {"schema_version":1,"runtime_enabled":False,"capabilities":sorted(out,key=lambda r:r["id"]),
            "sdk_reader_contracts":reader_contracts(),"sdk_writer_contracts":writer_contracts()}

def select(inventory,mode):
    if mode not in ("managed","external"): raise ValueError("unknown document mode")
    return [r for r in inventory["capabilities"] if r["document_mode"]==mode]
