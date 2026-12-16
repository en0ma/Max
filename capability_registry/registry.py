"""Build a non-executable capability registry from one lab run.

Source files must come from the same trusted run directory. Hashes identify
inputs, not attestations. Never infer runtime readiness from compilation.
Missing evidence is retained as unknown rather than silently promoted.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

SHA = re.compile(r"^[a-fA-F0-9]{64}$")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
SOURCES = (
    "typed-report/typed-details.private.json",
    "typed-report/expected-exports.private.json",
    "typed-link-report.json",
    "automatic-report/automatic-candidates.private.json",
    "parameter-report/parameter-schemas.private.json",
    "sdk-archive-report.json",
)
LEVEL = {"discovered":0, "object_compiled":1, "linked_export":2}
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def ident(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        raise ValueError("invalid native identifier")
    return value
def signature(cls,method,ret,args):
    # Const borrowed pointer/reference results retain their exact type identity.
    # Runtime requires an explicit ownership or immediate-copy codec.
    if isinstance(ret,str) and re.fullmatch(r"const [A-Za-z_][A-Za-z0-9_]*[&*]",ret):
        result=ret
    else:
        result=ident(ret)
    return f"{ident(cls)}::{ident(method)}({','.join(args)}) const -> {result}"
def key_for(sig):
    return "ob:"+digest(sig.encode())[:32]
def read_source(root,name,hashes):
    path=root/name
    if not path.is_file():
        return None
    raw=path.read_bytes()
    hashes[name]=digest(raw)
    return json.loads(raw.decode("utf-8-sig"))
def merge_route(entries,sig,source,level,symbol=None,reason=None):
    k=key_for(sig)
    row=entries.setdefault(k,{"id":k,"signature":sig,"routes":[],"runtime_enabled":False,
        "requirements":["semantic_review","host_runtime_verification","owner_thread","valid_context"]})
    # A second observation is retained, not counted as a second capability.
    route={"source":source,"evidence":level,"invocation_enabled":False}
    if symbol is not None: route["symbol"]=ident(symbol)
    if reason is not None: route["outcome"]=reason
    if route not in row["routes"]: row["routes"].append(route)

def build(root,contracts):
    root=Path(root)
    hashes={}
    data={name:read_source(root,name,hashes) for name in SOURCES}
    details,expected,link,auto,params,archive=(data[n] for n in SOURCES)
    sdk_hash=archive.get("archive_sha256") if isinstance(archive,dict) else None
    if sdk_hash is not None and not SHA.fullmatch(sdk_hash):
        raise ValueError("invalid SDK archive fingerprint")
    by_symbol={"omni_"+c[0]+"_"+c[1]:c for c in contracts}
    if len(by_symbol)!=len(contracts): raise ValueError("ambiguous reviewed symbol")
    entries={}
    warnings=[]
    accepted=set()
    if details is not None:
        if not isinstance(details,list): raise ValueError("invalid typed details")
        for item in details:
            sym=ident(item["symbol"])
            if sym not in by_symbol: raise ValueError("unknown reviewed symbol")
            if item["status"]=="compiled": accepted.add(sym)
    # The aggregate linker report alone is insufficient to identify exports.
    # Promote only if the reviewed successful set exactly matches the expected
    # set and the report explicitly confirms ALL expected PE exports.
    link_ok=False
    if isinstance(link,dict) and isinstance(expected,list) and accepted:
        expected_set={ident(x) for x in expected}
        link_ok=(len(expected_set)==len(expected) and expected_set==accepted and
                 link.get("evidence")=="real_sdk_plugin_link_and_export_check" and
                 link.get("link_verified") is True and
                 type(link.get("expected_exports")) is int and
                 type(link.get("verified_exports")) is int and
                 link["expected_exports"]==link["verified_exports"]==len(expected_set) and
                 isinstance(link.get("sha256"),str) and SHA.fullmatch(link["sha256"]) is not None)
    if link is not None and not link_ok: warnings.append("link_evidence_incomplete_or_inconsistent")
    for item in details or []:
        sym=item["symbol"]
        cls,m,ret,wire,args=by_symbol[sym]
        level=("linked_export" if link_ok else "object_compiled") if item["status"]=="compiled" else "discovered"
        merge_route(entries,signature(cls,m,ret,args),"reviewed_native",level,sym,item["status"])
    if auto is not None:
        if not isinstance(auto,dict): raise ValueError("invalid auto discovery evidence")
        for row in auto["discovered"]:
            sig=signature(row["class"],row["method"],row["return"],())
            merge_route(entries,sig,"automatic_zero_argument","discovered")
        for row in auto["trials"]:
            sig=signature(row["class"],row["method"],row["return"],())
            merge_route(entries,sig,"automatic_zero_argument",
                "object_compiled" if row["status"]=="compiled" else "discovered",
                "ob_auto_"+row["class"]+"_"+row["method"],row["status"])
    if params is not None:
        from parameter_synthesis.synthesize import schema
        for trial in params:
            row=trial["source"]
            desc=schema(row)
            observed=trial["schema"]
            if observed["id"]!=desc["id"] or observed["native_signature"]!=desc["native_signature"]:
                raise ValueError("parameter schema identity mismatch")
            sig=desc["native_signature"]
            merge_route(entries,sig,"automatic_mutation_candidate" if desc["effect"]=="write" else "automatic_parameterized",
                "object_compiled" if observed["evidence"]=="compiled_object_only" else "discovered",
                desc["id"],observed["evidence"])
    for source in SOURCES:
        if source not in hashes: warnings.append("missing:"+source)
    for row in entries.values():
        row["best_evidence"]=max((r["evidence"] for r in row["routes"]),key=LEVEL.get)
        row["routes"].sort(key=lambda r:(r["source"],r["evidence"],r.get("symbol","")))
    rows=sorted(entries.values(),key=lambda r:r["id"])
    counts=Counter(row["best_evidence"] for row in rows)
    registry={"schema_version":1,"sdk_archive_sha256":sdk_hash,"input_sha256":hashes,
              "provenance":"same_run_directory_assumed_not_attested",
              "runtime_enabled":False,"warnings":warnings,"capabilities":rows}
    summary={"schema_version":1,"unique_signature_candidates":len(rows),
             "best_evidence_counts":dict(counts),"routes":sum(len(r["routes"]) for r in rows),
             "runtime_verified":0,"runtime_enabled":0,"sdk_archive_sha256":sdk_hash,
             "sources_present":len(hashes),"sources_expected":len(SOURCES),
             "link_evidence_complete":link_ok,"warnings":warnings}
    return registry,summary
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--run-dir",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--syntax-index",type=Path,help="Private syntax index from the same SDK run")
    p.add_argument("--archive",type=Path,help="Exact SDK archive for full supported-signature schema synthesis")
    p.add_argument("--batch-evidence",type=Path,help="Compile-only batch evidence from the same SDK build")
    p.add_argument("--discovery-link-evidence",type=Path,help="Independent export evidence from a disposable discovery build")
    a=p.parse_args()
    from binding_codegen.typed import CONTRACTS
    registry,summary=build(a.run_dir,CONTRACTS)
    if a.archive is not None:
        from capability_registry.binding_discovery import candidates,merge
        with a.archive.open("rb") as source:
            archive_hash=hashlib.file_digest(source,"sha256").hexdigest()
        if registry["sdk_archive_sha256"] not in (None,archive_hash):
            raise ValueError("SDK archive fingerprint mismatch")
        proposals,excluded=candidates(a.archive)
        merge(registry,proposals)
        registry["sdk_archive_sha256"]=archive_hash
        registry["input_sha256"]["binding-discovery.sdk_archive"]=archive_hash
        if a.batch_evidence is not None:
            from capability_registry.binding_discovery import merge_batch_evidence
            raw=a.batch_evidence.read_bytes()
            evidence=json.loads(raw.decode("utf-8-sig"))
            merge_batch_evidence(registry,evidence)
            registry["input_sha256"]["native-batch-evidence.private.json"]=digest(raw)
            summary["native_batch_compilation"]=evidence["report"]
        if a.discovery_link_evidence is not None:
            if a.batch_evidence is None:raise ValueError("link evidence requires batch evidence")
            from capability_registry.binding_discovery import merge_link_evidence
            raw=a.discovery_link_evidence.read_bytes()
            evidence=json.loads(raw.decode("utf-8-sig"))
            merge_link_evidence(registry,evidence)
            registry["input_sha256"]["native-link-evidence.private.json"]=digest(raw)
            summary["native_discovery_link"]=evidence["report"]
        rows=registry["capabilities"]
        summary.update(unique_signature_candidates=len(rows),best_evidence_counts=dict(Counter(r["best_evidence"] for r in rows)),
            routes=sum(len(r["routes"]) for r in rows),sdk_archive_sha256=archive_hash,
            generated_binding_schemas=len(proposals),binding_discovery_exclusions=excluded)
    elif a.batch_evidence is not None or a.discovery_link_evidence is not None:
        raise ValueError("batch evidence requires exact SDK archive")
    a.out.mkdir(parents=True,exist_ok=True)
    from capability_registry.genome import build_genome
    from capability_registry.scene_catalog import contracts as scene_contracts
    index=a.syntax_index or a.run_dir/"syntax-report/syntax-index.private.json"
    syntax=[]
    if index.is_file():
        raw=index.read_bytes()
        syntax=json.loads(raw.decode("utf-8-sig"))
        if not isinstance(syntax,list): raise ValueError("invalid syntax index")
        registry["input_sha256"]["syntax-index.private.json"]=digest(raw)
    compiler=None
    compiler_report=a.run_dir/"sdk-report/sdk-compiler-report.json"
    compiler_index=a.run_dir/"sdk-report/compiler-semantics.private.json"
    if compiler_report.is_file() and compiler_index.is_file():
        report_raw=compiler_report.read_bytes()
        report=json.loads(report_raw.decode("utf-8-sig"))
        raw=compiler_index.read_bytes()
        if report.get("semantic_status")=="parsed_selected_classes" and report.get("semantic_sha256")==digest(raw):
            compiler=json.loads(raw.decode("utf-8"))
            registry["input_sha256"]["sdk-report/sdk-compiler-report.json"]=digest(report_raw)
            registry["input_sha256"]["sdk-report/compiler-semantics.private.json"]=digest(raw)
        else:
            registry["warnings"].append("compiler_semantics_missing_or_invalid")
    genome=build_genome(registry,scene_contracts(),syntax,compiler)
    sdk_graph=genome["sdk_semantics"]
    resolved=genome["compiler_semantics"]
    summary["compiler_semantics"]={"status":resolved["status"],"types":len(resolved["types"]),
        "methods":len(resolved["methods"]),"signature_matches":sum(e["kind"]=="compiler_signature_match" for e in resolved["relationships"])}
    summary["semantic_counts"]={"types":len(sdk_graph["types"]),"declarations":len(sdk_graph["declarations"]),
                                "type_relationships":len(sdk_graph["relationships"]),
                                "lexical_signature_matches":sum(e["kind"]=="lexical_signature_match" for e in genome["relationships"])}
    (a.out/"capability-registry.private.json").write_text(json.dumps(registry,indent=2),encoding="utf-8")
    (a.out/"capability-summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (a.out/"application-genome.private.json").write_text(json.dumps(genome,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":
    main()
