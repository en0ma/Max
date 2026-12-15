"""Join semantic contracts to canonical SDK signatures without authorizing research.

The reviewed scene codec remains the invocation boundary. Evidence from the
research registry is descriptive; neither discovery nor link evidence promotes
a route. The isolated native build/acceptance gates remain independent.
"""
from capability_registry.registry import key_for, signature

def generated_read_routes(rows):
    """Return canonical read aliases for exact generated, reviewed bindings."""
    from binding_codegen.typed import scene_bindings
    compiled=dict(scene_bindings())
    aliases={}
    for row in rows:
        ident=row.get("invocable_signature_id")
        if ident is None:
            continue
        contract=compiled.get(row["opcode"])
        if contract is None or row["effect"]!="read" or row.get("runtime_enabled") is not False:
            raise ValueError("invalid generated read route")
        sig=signature(contract[0],contract[1],contract[2],contract[4])
        if (ident!=key_for(sig) or row.get("related_signature_id")!=ident or
            row.get("native_readback_signature")!=sig or ident in aliases):
            raise ValueError("generated signature identity mismatch")
        aliases[ident]={**row,"id":ident,"semantic_capability_id":row["id"],
                        "signature":sig,"execution_strategy":"generated_cpp"}
    if set(aliases)&{row["id"] for row in rows}:
        raise ValueError("canonical and semantic identity collision")
    return aliases

def build_genome(research,rows):
    """Join exact signature identities, retaining unreviewed research as data."""
    nodes={}
    for item in research.get("capabilities",[]):
        sig=item["signature"]
        ident=item["id"]
        if not isinstance(sig,str) or ident!=key_for(sig) or ident in nodes:
            raise ValueError("invalid research signature identity")
        nodes[ident]={"id":ident,"signature":sig,"research_observation":item,
                      "semantic_relationships":[],"runtime_enabled":False}
    aliases=generated_read_routes(rows)
    for row in rows:
        for role,id_key,sig_key in (
            ("readback","related_signature_id","native_readback_signature"),
            ("setter","native_setter_signature_id","native_setter_signature")):
            if id_key not in row and sig_key not in row:
                continue
            ident,sig=row[id_key],row[sig_key]
            if ident!=key_for(sig):
                raise ValueError("invalid semantic signature relationship")
            node=nodes.setdefault(ident,{"id":ident,"signature":sig,
                "research_observation":None,"semantic_relationships":[],"runtime_enabled":False})
            if node["signature"]!=sig:
                raise ValueError("signature collision")
            node["semantic_relationships"].append({"capability_id":row["id"],"role":role})
    for node in nodes.values():
        alias=aliases.get(node["id"])
        node["acceptance_read_capability"]=alias["semantic_capability_id"] if alias else None
    return {"schema_version":1,"sdk_archive_sha256":research.get("sdk_archive_sha256"),
            "runtime_enabled":False,"signature_nodes":[nodes[k] for k in sorted(nodes)],
            "semantic_contracts":rows}
