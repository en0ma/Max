"""Stage object-verified discovery wrappers in a disposable plugin build.

Link/export evidence is not a live route, and no generated export is added
to the command carrier, permission registry or cached baseline plugin.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from binding_codegen.native_batch import plan,render_batch
from capability_registry.registry import key_for

def stage(archive,evidence,source,owner_manifest=None):
    with archive.open("rb") as f:archive_hash=hashlib.file_digest(f,"sha256").hexdigest()
    report=evidence["report"]
    if (report.get("archive_sha256")!=archive_hash or report.get("evidence")!="real_sdk_batch_object_compilation"
        or report.get("linked") is not False or report.get("runtime_enabled") is not False):
        raise ValueError("invalid compile evidence")
    rows={row["id"]:row for row in plan(archive)[0]}
    selected=[];seen=set()
    for receipt in evidence["results"]:
        ident=receipt["id"]
        if ident in seen or ident not in rows or receipt["signature"]!=rows[ident]["signature"]:
            raise ValueError("invalid candidate receipt")
        seen.add(ident)
        if receipt["status"]=="object_compiled":selected.append(rows[ident])
    if (len(seen)!=report["selected"] or len(selected)!=report["counts"].get("object_compiled",0)
        or not selected or len(selected)>4096):
        raise ValueError("invalid staged candidate count")
    if source.name!="main.cpp" or not source.is_file():raise ValueError("disposable plugin source required")
    header=source.with_name("omni_discovery_link_probe.h")
    include='#include "omni_discovery_link_probe.h"'
    original=source.read_text(encoding="utf-8-sig")
    if header.exists() or include in original:raise ValueError("link probe already staged")
    code=render_batch(selected).replace('extern "C" int ob_batch_', 'extern "C" __declspec(dllexport) int ob_batch_')
    from binding_codegen.discovery_dispatch import generate,generate_mutations,generate_borrowed,generate_buffers
    dispatch,compatible=generate(selected)
    mutations,write_candidates=generate_mutations(selected)
    borrowed,borrow_candidates=generate_borrowed(selected)
    buffers,buffer_candidates=generate_buffers(selected)
    owner_header=source.with_name("omni_discovery_owner.h")
    owner_code=None;reviews=[];owner_digest=None
    if owner_header.exists():raise ValueError("owner policy already staged")
    if owner_manifest is not None:
        from binding_codegen.discovery_owner import generate as generate_owner,policy_digest
        owner_code,reviews=generate_owner(compatible+borrow_candidates+buffer_candidates,owner_manifest,archive_hash,write_candidates)
        owner_digest=policy_digest(archive_hash,reviews)
    header.write_text("#pragma once\n"+code+"\n"+dispatch+"\n"+mutations+"\n"+borrowed+"\n"+buffers,encoding="utf-8")
    if owner_code is not None:owner_header.write_text(owner_code,encoding="utf-8")
    source.write_text(original+"\n"+include+"\n",encoding="utf-8")
    return {"archive_sha256":archive_hash,"runtime_enabled":False,"owner_reviews":reviews,"owner_policy_sha256":owner_digest,
            "dispatch_candidates":compatible,"mutation_candidates":write_candidates,"borrowed_candidates":borrow_candidates,"buffer_candidates":buffer_candidates,
            "exports":[{"id":row["id"],"signature":row["signature"],"symbol":"ob_batch_"+row["id"][3:]} for row in selected]}

def inspect_exports(staged,export_text,binary_sha256):
    if staged.get("runtime_enabled") is not False or not re.fullmatch(r"[a-f0-9]{64}",binary_sha256):
        raise ValueError("invalid link observation")
    expected=staged["exports"];seen=set()
    actual=set(re.findall(r"(?m)^\s*\d+\s+[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(ob_batch_[a-f0-9]{32})(?:\s|$)",export_text))
    results=[]
    for row in expected:
        if row["id"]!=key_for(row["signature"]) or row["symbol"]!="ob_batch_"+row["id"][3:] or row["id"] in seen:
            raise ValueError("invalid staged export identity")
        seen.add(row["id"])
        results.append({**row,"status":"linked_export" if row["symbol"] in actual else "missing_export"})
    if actual-{r["symbol"] for r in expected}:raise ValueError("unexpected batch exports")
    from binding_codegen.discovery_owner import policy_digest
    reviews=staged.get("owner_reviews",[])
    digest=staged.get("owner_policy_sha256")
    markers=set(re.findall(r"(?m)^\s*\d+\s+[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+(ob_owner_[a-f0-9]{64})(?:\s|$)",export_text))
    if digest is not None:
        if digest!=policy_digest(staged["archive_sha256"],reviews) or markers!={"ob_owner_"+digest}:
            raise ValueError("compiled owner policy marker mismatch")
    elif markers or reviews:raise ValueError("unexpected compiled owner policy")
    return {"report":{"evidence":"real_sdk_discovery_link_exports","archive_sha256":staged["archive_sha256"],
        "binary_sha256":binary_sha256,"expected":len(expected),"verified":sum(r["status"]=="linked_export" for r in results),
        "runtime_enabled":False,"typed_dispatch_candidates":len(staged.get("dispatch_candidates",[]))},"results":results,
        "owner_reviews":reviews,"owner_policy_sha256":digest,"owner_policy_verified":digest is not None}

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("stage")
    for name in ("archive","evidence","source","out"):a.add_argument("--"+name,type=Path,required=True)
    a.add_argument("--owner-manifest",type=Path,help="Trusted local pre-link owner review manifest")
    b=sub.add_parser("verify")
    for name in ("staged","binary","out"):b.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    if a.command=="stage":
        manifest=json.loads(a.owner_manifest.read_text(encoding="utf-8-sig")) if a.owner_manifest else None
        result=stage(a.archive,json.loads(a.evidence.read_text(encoding="utf-8-sig")),a.source,manifest)
    else:
        with a.binary.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        proc=subprocess.run(["dumpbin.exe","/nologo","/exports",str(a.binary)],capture_output=True,text=True,errors="replace",timeout=60)
        if proc.returncode:raise RuntimeError("export inspection failed")
        result=inspect_exports(json.loads(a.staged.read_text(encoding="utf-8-sig")),proc.stdout,digest)
    a.out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    if a.command=="verify":
        print(json.dumps(result["report"],indent=2))
        if result["report"]["verified"]!=result["report"]["expected"]:raise SystemExit(1)
if __name__=="__main__":main()
