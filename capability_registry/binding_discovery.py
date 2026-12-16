"""Synthesize native binding proposals from the exact SDK archive.

The canonical C++ signature is the identity. Compilation and semantic
admission are independent gates; these proposals are never runtime routes.
"""
from capability_registry.registry import key_for,signature

def candidates(archive):
    from auto_discovery.synthesize import discover as zero_discover,TYPES
    from parameter_synthesis.synthesize import discover as parameter_discover,schema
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
    return [rows[key] for key in sorted(rows)],{"zero_argument_ambiguous":zero_ambiguous,
        "parameterized_ambiguous":parameter_ambiguous}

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
