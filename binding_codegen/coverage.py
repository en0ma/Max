"""SDK-wide evidence ledger, not an authorization or a percentage of UI features."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe,describe_mutation,describe_borrowed,describe_buffer,RECEIVER_KINDS
from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
from research_sdk.inventory import inventory,framework
from research_sdk.command_inventory import scan as command_inventory
from research_sdk.modeling_descriptions import scan as modeling_inventory
from research_sdk.property_inventory import scan as property_inventory

def report(archive,object_evidence=(),link_evidence=()):
    with Path(archive).open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    syntax,headers=inventory(archive)
    planned,excluded=plan(archive)
    registry={"sdk_archive_sha256":digest,"capabilities":[]}
    merge(registry,candidates(archive)[0])
    statuses=defaultdict(set)
    for evidence in object_evidence:
        merge_batch_evidence(registry,evidence)
        for r in evidence["results"]:statuses[r["id"]].add(r["status"])
    binaries=defaultdict(set)
    for evidence in link_evidence:
        merge_link_evidence(registry,evidence)
        for r in evidence["results"]:
            if r["status"]=="linked_export":binaries[r["id"]].add(evidence["report"]["binary_sha256"])
    by_location=defaultdict(list)
    by_sig={r["signature"]:r for r in planned}
    generated=[]
    for r in planned:
        s=r["source"]
        by_location[(s["header"],s["class"],s["method"],s["line"])].append(r)
        desc=describe(r) or describe_mutation(r) or describe_borrowed(r) or describe_buffer(r)
        stage=("linked_export" if binaries[r["id"]] else "object_compiled" if "object_compiled" in statuses[r["id"]]
               else "compile_attempted" if statuses[r["id"]]-{"deferred_budget"}
               else "deferred_budget" if statuses[r["id"]] else "candidate_uncompiled")
        next_gate=("extend_typed_dispatch" if desc is None else "extend_receiver_resolver"
                   if desc["receiver"] not in RECEIVER_KINDS else "semantic_review_and_native_verification")
        generated.append({"id":r["id"],"signature":r["signature"],"family":r["family"],
            "framework":framework(s["header"]),"source":s,"stage":stage,"next_gate":next_gate,
            "compile_statuses":sorted(statuses[r["id"]]),"linked_binaries":sorted(binaries[r["id"]]),
            "runtime_verified":False})
    # Keep concrete receiver names private. Rank missing adapters by linked
    # evidence first, then object compilation and finally candidate count.
    missing=defaultdict(Counter)
    for row in generated:
        if row["next_gate"]=="extend_receiver_resolver":
            missing[row["source"]["class"]][row["stage"]]+=1
    priorities=[{"receiver":name,"stages":dict(counts),"total":sum(counts.values())}
                for name,counts in sorted(missing.items(),key=lambda pair:(
                    -pair[1]["linked_export"],-pair[1]["object_compiled"],-sum(pair[1].values()),pair[0]))]
    gaps=[]
    matched=0
    for header in headers:
        for m in header["semantics"]["methods"]:
            owner=m["scope"].removeprefix("cinema::")
            exact=by_sig.get(m.get("canonical_hypothesis"))
            located=by_location[(header["header"],owner,m["name"],m["line"])]
            if exact or len(located)==1:
                matched+=1;continue
            params=m["parameter_types"]
            if m["syntax_uncertain"]:reason="syntax_or_preprocessor_resolution"
            elif not m["scope"]:reason="free_function_or_global_command"
            elif "::" in owner or framework(header["header"])!="cinema.framework":reason="framework_namespace_or_template_binding"
            elif m["return_type"] is None or any(p is None for p in params):reason="complex_type_or_declarator"
            elif any(p.endswith("*") or p.endswith("&") for p in params):reason="resource_or_reference_argument"
            elif m["return_type"].endswith("*"):reason="resource_result_ownership"
            else:reason="signature_family_or_visibility"
            gaps.append({"framework":framework(header["header"]),"header":header["header"],"line":m["line"],
                "scope":m["scope"],"name":m["name"],"reason":reason,
                "return_type":m["return_type"],"parameters":params,"signature":m.get("canonical_hypothesis"),
                "ambiguous_candidates":sorted(r["id"] for r in located)})
    command_summary,command_rows=command_inventory(archive)
    modeling_summary,modeling_rows=modeling_inventory(archive)
    property_summary,property_rows=property_inventory(archive)
    from host.cinema4d.modeling_parity import inventory as parity_inventory
    parity=parity_inventory(r["symbol"] for r in command_rows if
        r["symbol"].startswith(("MCOMMAND_","ID_MODELING_")) and
        any(loc["kind"]!="reference" for loc in r["locations"]))
    policies=parity.pop("commands")
    parity["observed_candidates"]=sum(row["observed_in_headers"] for row in policies)
    parity["unbound_candidates"]=sum(not row["bound"] for row in policies)
    summary={"property_inventory":property_summary,"modeling_parity":parity,"modeling_description_inventory":modeling_summary,"command_identifier_inventory":command_summary,"archive_sha256":digest,"evidence":"sdk_syntax_and_exact_candidate_receipts",
        "syntax_method_observations":syntax["counts"].get("semantic_method_observations",0),
        "matched_syntax_observations":matched,"unmatched_syntax_observations":len(gaps),
        "unique_generated_signatures":len(generated),"candidate_exclusions":excluded,
        "candidate_stages":dict(Counter(r["stage"] for r in generated)),
        "next_gates":dict(Counter(r["next_gate"] for r in generated)),
        "syntax_gap_reasons":dict(Counter(r["reason"] for r in gaps)),
        "runtime_verified_signatures":0,"runtime_coverage_measured":False,
        "denominator":"Unpreprocessed syntax observations may include duplicates, nonpublic declarations and inactive branches; not all Cinema 4D features."}
    summary["missing_receiver_families"]=len(priorities)
    pending=[{k:row[k] for k in ("id","signature","family","framework","stage","next_gate")}
             for row in generated if not row["runtime_verified"]]
    pending.sort(key=lambda r:(r["next_gate"],r["family"],r["signature"]))
    summary["unverified_method_count"]=len(pending)
    return summary,{"unverified_methods":pending,"receiver_priorities":priorities,"property_inventory":property_rows,"modeling_parity":policies,"candidates":generated,"unmatched_observations":gaps,"command_identifiers":command_rows,"modeling_descriptions":modeling_rows}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--objects",type=Path,action="append",default=[])
    p.add_argument("--links",type=Path,action="append",default=[])
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    read=lambda path:json.loads(path.read_text(encoding="utf-8-sig"))
    summary,details=report(a.archive,[read(f) for f in a.objects],[read(f) for f in a.links])
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"coverage-summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (a.out/"coverage.private.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))

if __name__=="__main__":main()
