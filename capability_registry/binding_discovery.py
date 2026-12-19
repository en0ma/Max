"""Synthesize native binding proposals from the exact SDK archive.

The canonical C++ signature is the identity. Compilation and semantic
admission are independent gates; these proposals are never runtime routes.
"""
from capability_registry.registry import key_for,signature

def candidates(archive):
    from auto_discovery.synthesize import discover as zero_discover,TYPES
    from parameter_synthesis.synthesize import discover as parameter_discover,schema
    from binding_codegen.factory_candidates import discover as factory_discover,schema as factory_schema
    from binding_codegen.borrowed_candidates import discover as borrowed_discover,schema as borrowed_schema
    zero,zero_ambiguous=zero_discover(archive)
    parameterized,parameter_ambiguous=parameter_discover(archive)
    rows={}
    def add(sig,desc,source):
        ident=key_for(sig)
        if ident in rows:raise ValueError("duplicate synthesized signature")
        rows[ident]={"id":ident,"signature":sig,"binding_schema":desc,
            "source":{"header":source["header"],"line":source["line"]},"runtime_enabled":False}
    for row in zero:
        sig=signature(row["class"],row["method"],row["return"],())
        wire,fields=TYPES[row["return"]]
        add(sig,{"receiver_type":row["class"],"effect":"read","parameters":[],
             "result":{"native_type":row["return"],"wire_element":wire,"components":len(fields)},
             "requirements":["valid_host_object","owner_thread","semantic_review","runtime_verification"],
             "generator":"automatic_zero_argument"},row)
    for row in parameterized:
        desc=schema(row)
        add(desc["native_signature"],{"receiver_type":row["class"],"effect":desc["effect"],"parameters":desc["parameters"],
             "result":desc["result"],"requirements":desc["requirements"],
             "generator":"automatic_mutation_candidate" if desc["effect"]=="write" else "automatic_parameterized"},row)
    factories,factory_ambiguous=factory_discover(archive)
    for row in factories:
        desc=factory_schema(row)
        add(desc["native_signature"],{k:v for k,v in desc.items() if k!="native_signature"},row)
    borrowed,borrowed_ambiguous=borrowed_discover(archive)
    for row in borrowed:
        desc=borrowed_schema(row)
        add(desc["native_signature"],{k:v for k,v in desc.items() if k!="native_signature"},row)
    return [rows[key] for key in sorted(rows)],{"zero_argument_ambiguous":zero_ambiguous,
        "parameterized_ambiguous":parameter_ambiguous,"factory_ambiguous":factory_ambiguous,"borrowed_ambiguous":borrowed_ambiguous}

def merge(registry,proposals):
    """Attach generated schemas to existing canonical signature records."""
    from capability_registry.registry import merge_route,LEVEL
    entries={row["id"]:row for row in registry["capabilities"]}
    for proposal in proposals:
        sig=proposal["signature"];ident=proposal["id"]
        if ident!=key_for(sig) or proposal["runtime_enabled"] is not False:
            raise ValueError("invalid binding proposal")
        merge_route(entries,sig,proposal["binding_schema"]["generator"],"discovered")
        row=entries[ident]
        row["binding_schema"]=proposal["binding_schema"]
        row["binding_source"]=proposal["source"]
        row["best_evidence"]=max((r["evidence"] for r in row["routes"]),key=LEVEL.get)
        row["routes"].sort(key=lambda r:(r["source"],r["evidence"],r.get("symbol","")))
    registry["capabilities"]=[entries[key] for key in sorted(entries)]
    return registry


def merge_batch_evidence(registry,evidence):
    """Exact, archive-matched object receipts add evidence, never routes."""
    from capability_registry.registry import merge_route,LEVEL
    from collections import Counter
    report=evidence["report"]
    if (report.get("evidence")!="real_sdk_batch_object_compilation" or
        not registry.get("sdk_archive_sha256") or report.get("archive_sha256")!=registry["sdk_archive_sha256"] or
        report.get("linked") is not False or report.get("runtime_enabled") is not False):
        raise ValueError("invalid native batch evidence")
    entries={r["id"]:r for r in registry["capabilities"]}
    results=evidence["results"];seen=set()
    if report.get("selected")!=len(results) or dict(Counter(r["status"] for r in results))!=report.get("counts"):
        raise ValueError("native batch count mismatch")
    for receipt in results:
        ident=receipt["id"];sig=receipt["signature"]
        if (ident in seen or ident!=key_for(sig) or ident not in entries or
            entries[ident]["signature"]!=sig or "binding_schema" not in entries[ident]):
            raise ValueError("unknown or duplicate native batch signature")
        seen.add(ident)
    for receipt in results:
        if receipt["status"]=="object_compiled":
            merge_route(entries,receipt["signature"],"automatic_batch_compiler","object_compiled",reason="compiled_object_only")
            row=entries[receipt["id"]]
            row["best_evidence"]=max((r["evidence"] for r in row["routes"]),key=LEVEL.get)
            row["routes"].sort(key=lambda r:(r["source"],r["evidence"],r.get("symbol","")))
    return registry


def merge_link_evidence(registry,evidence):
    """A link receipt cannot promote an uncompiled or mismatched signature."""
    import re
    from capability_registry.registry import merge_route,LEVEL
    report=evidence["report"]
    if (report.get("evidence")!="real_sdk_discovery_link_exports" or
        not registry.get("sdk_archive_sha256") or report.get("archive_sha256")!=registry["sdk_archive_sha256"] or
        report.get("runtime_enabled") is not False or not re.fullmatch(r"[a-f0-9]{64}",report.get("binary_sha256",""))):
        raise ValueError("invalid discovery link evidence")
    entries={row["id"]:row for row in registry["capabilities"]}
    results=evidence["results"];seen=set()
    if report.get("expected")!=len(results) or report.get("verified")!=sum(r["status"]=="linked_export" for r in results):
        raise ValueError("invalid link counts")
    for receipt in results:
        ident=receipt["id"];sig=receipt["signature"];row=entries.get(ident)
        if (ident in seen or ident!=key_for(sig) or row is None or row["signature"]!=sig or
            receipt["symbol"]!="ob_batch_"+ident[3:] or receipt["status"] not in ("linked_export","missing_export") or
            not any(route["source"]=="automatic_batch_compiler" and route["evidence"]=="object_compiled" for route in row["routes"])):
            raise ValueError("link result without exact object evidence")
        seen.add(ident)
    for receipt in results:
        if receipt["status"]=="linked_export":
            merge_route(entries,receipt["signature"],"automatic_discovery_link","linked_export",symbol=receipt["symbol"])
            row=entries[receipt["id"]]
            row["best_evidence"]=max((r["evidence"] for r in row["routes"]),key=LEVEL.get)
            row["routes"].sort(key=lambda r:(r["source"],r["evidence"],r.get("symbol","")))
    return registry
