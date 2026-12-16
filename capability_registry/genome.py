"""Join semantic contracts to canonical SDK signatures without authorizing research.

The reviewed scene codec remains the invocation boundary. Evidence from the
research registry is descriptive; neither discovery nor link evidence promotes
a route. The isolated native build/acceptance gates remain independent.
"""
from capability_registry.registry import key_for, signature

def generated_routes(rows):
    """Validate the sole canonical identity for every generated route."""
    from binding_codegen.typed import scene_bindings, scene_scalar_bindings, scene_numeric_bindings, scene_resource_bindings, scene_setters
    reads={**dict(scene_bindings()),**dict(scene_scalar_bindings()),**dict(scene_numeric_bindings()),**dict(scene_resource_bindings())}
    setters=dict(scene_setters())
    result={}
    for row in rows:
        if row.get("execution_strategy")!="generated_cpp":
            continue
        op=row["opcode"]
        if row["effect"]=="read" and op in reads:
            c=reads[op]
            sig=signature(c[0],c[1],c[2],c[4])
            if row.get("native_readback_signature")!=sig or row.get("related_signature_id")!=key_for(sig):
                raise ValueError("generated read signature mismatch")
        elif row["effect"]=="write" and op in setters:
            from capability_registry.scene_catalog import setter_signature
            sig=setter_signature(setters[op])
            if row.get("native_setter_signature")!=sig or row.get("native_setter_signature_id")!=key_for(sig):
                raise ValueError("generated setter signature mismatch")
        else:
            raise ValueError("invalid generated route")
        if row["id"]!=key_for(sig) or row["id"] in result or row.get("runtime_enabled") is not False:
            raise ValueError("generated capability identity mismatch")
        result[row["id"]]=row
    expected={r["id"] for r in rows if r["opcode"] in reads or r["opcode"] in setters}
    if set(result)!=expected or len({r["id"] for r in rows})!=len(rows):
        raise ValueError("missing or duplicate generated capability")
    return result

def build_genome(research,rows,syntax_records=(),compiler_observations=None):
    """Join exact signature identities, retaining unreviewed research as data."""
    nodes={}
    for item in research.get("capabilities",[]):
        sig=item["signature"]
        ident=item["id"]
        if not isinstance(sig,str) or ident!=key_for(sig) or ident in nodes:
            raise ValueError("invalid research signature identity")
        nodes[ident]={"id":ident,"signature":sig,"research_observation":item,
                      "semantic_relationships":[],"runtime_enabled":False}
        if "binding_schema" in item:nodes[ident]["binding_schema"]=item["binding_schema"]
    generated=generated_routes(rows)
    from capability_registry.contextual import rows as contextual_rows
    contextual=contextual_rows()
    for row in contextual:
        ident,sig=row["id"],row["signature"]
        node=nodes.setdefault(ident,{"id":ident,"signature":sig,"research_observation":None,"semantic_relationships":[],"runtime_enabled":False})
        node["contextual_acceptance_contract"]=row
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
        route=generated.get(node["id"])
        node["acceptance_capability"]=route["id"] if route else None
    from capability_registry.composition import composition_catalog
    from capability_registry.scene_catalog import PARAMETERS, RESOURCE_FACTORIES
    compositions=composition_catalog(rows)
    parameter_nodes=[{"id":key_for("scene.parameter:"+name),"name":name,**p,"runtime_enabled":False}
                     for name,p in sorted(PARAMETERS.items())]
    parameter_ids={p["name"]:p["id"] for p in parameter_nodes}
    edges=[]
    for node in nodes.values():
        for relation in node["semantic_relationships"]:
            edges.append({"from":relation["capability_id"],"to":node["id"],"kind":relation["role"]})
    for row in rows:
        for name in row.get("parameter_names",[]):
            edges.append({"from":row["id"],"to":parameter_ids[name],"kind":"reviewed_parameter"})
    for row in compositions:
        for dependency in row["dependency_ids"]:
            edges.append({"from":row["id"],"to":dependency,"kind":"composition_dependency"})
    from capability_registry.sdk_graph import build_sdk_graph
    sdk_graph=build_sdk_graph(syntax_records)
    from capability_registry.compiler_graph import compiler_graph
    resolved=compiler_graph(compiler_observations,nodes)
    # A lexical match is an observation edge, never equivalent to compiler
    # evidence or a new invocation route.
    for declaration in sdk_graph["declarations"]:
        hypothesis=declaration.get("canonical_hypothesis")
        if hypothesis is not None and key_for(hypothesis) in nodes:
            edges.append({"from":declaration["id"],"to":key_for(hypothesis),"kind":"lexical_signature_match"})
    # Retain reviewed operational resource policies with the capability rows;
    # research evidence never establishes ownership, permissions or readiness.
    from capability_registry.unified import catalog
    return {"operational_inventory":catalog(rows),"schema_version":2,"sdk_archive_sha256":research.get("sdk_archive_sha256"),
            "input_sha256":research.get("input_sha256",{}),"runtime_enabled":False,
            "signature_nodes":[nodes[k] for k in sorted(nodes)],"parameter_nodes":parameter_nodes,
            "relationships":sorted(edges,key=lambda r:(r["from"],r["to"],r["kind"])),
            "semantic_contracts":rows,"compositions":compositions,"sdk_semantics":sdk_graph,"compiler_semantics":resolved,
            "ownership_contracts":[{"capability_id":r["id"],**RESOURCE_FACTORIES[r["opcode"]],
                                     "evidence_required":["native_compile","reviewed_transfer","licensed_runtime"],"runtime_enabled":False}
                                    for r in rows if r["opcode"] in RESOURCE_FACTORIES]}
