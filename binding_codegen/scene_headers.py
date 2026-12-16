"""Deterministic build-stage generation of reviewed Genome native headers."""
import argparse
import hashlib
import json
from pathlib import Path
from binding_codegen.typed import scene_header, scalar_parameter_header, transaction_policy_header

def signature_routes_header():
    from capability_registry.scene_catalog import contracts,vector_codec
    from capability_registry.genome import generated_routes
    rows=sorted(generated_routes(contracts()).values(),key=lambda row:row["opcode"])
    lines=["#pragma once","// Generated from canonical managed SDK identities; do not edit.",
           '#include "omni_signature_wire.h"',"namespace omni::signature_wire {",
           "inline constexpr Route managed_routes[] = {"]
    lines.extend(f'    {{"{row["id"][3:]}", {row["opcode"]}}},' for row in rows)
    lines.extend(["};","inline constexpr ReadPolicy direct_reads[] = {"])
    for row in rows:
        if row["effect"]!="read":continue
        receiver="object";mask=0;count=0;lo=hi=bias=0;factor=1
        if "native_resource_read" in row:
            result="borrowed"
        elif "native_scalar_read" in row:
            meta=row["native_scalar_read"]
            receiver={"PointObject":"point","PolygonObject":"polygon","BaseDocument":"document"}[meta["receiver"]]
            mask=sum(1<<k for k in (meta["kinds"] or []))
            result="integer";count=1;lo=meta["minimum"];hi=meta["maximum"]
        elif "native_numeric_read" in row:
            meta=row["native_numeric_read"]
            receiver=meta["receiver"]
            if receiver=="container":receiver="container_int" if meta["parameter_type"]=="Int32" else "container_float"
            result="numeric";count=meta["count"];lo=meta["minimum"];hi=meta["maximum"]
        else:
            _,codec=vector_codec(row)
            result="vector";count=3;bias=codec["bias"];factor=codec["factor"]
            lo=codec["minimum"]+bias;hi=codec["maximum"]+bias
        lines.append(f'    {{"{row["id"][3:]}","{row["native_readback_signature"]}", ReceiverKind::{receiver}, ResultKind::{result}, {mask}, {count}, {lo}, {hi}, {bias}, {factor}}},')
    lines.extend(["};","inline constexpr WritePolicy direct_writes[] = {"])
    for row in rows:
        if row["effect"]!="write":continue
        _,codec=vector_codec(row)
        bias=codec["bias"];lo=codec["minimum"]+bias;hi=codec["maximum"]+bias
        lines.append(f'    {{"{row["id"][3:]}","{row["native_setter_signature"]}","{row["native_readback_signature"]}", {lo}, {hi}, {bias}, {codec["factor"]}}},')
    return "\n".join(lines+["};","}",""])

def sources():
    from capability_registry.modeling_commands import generated_header as modeling_header
    return {
        "omni_generated_modeling.h":modeling_header(),
        "omni_generated_scene_bindings.h":scene_header(),
        "omni_generated_scalar_parameters.h":scalar_parameter_header(),
        "omni_generated_transaction_policy.h":transaction_policy_header(),
        "omni_generated_signature_routes.h":signature_routes_header(),
    }

def generate_headers(destination,*,check=False):
    root=Path(destination)
    if not root.is_dir(): raise ValueError("module source directory absent")
    generated=sources()
    if check:
        drift=[name for name,source in generated.items()
               if not (root/name).is_file() or (root/name).read_text(encoding="utf-8")!=source]
        if drift: raise ValueError("generated header drift: "+", ".join(drift))
    else:
        for name,source in generated.items():
            (root/name).write_text(source,encoding="utf-8",newline="\n")
    return {name:hashlib.sha256(source.encode("utf-8")).hexdigest() for name,source in sorted(generated.items())}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--destination",required=True,type=Path)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    print(json.dumps({"generated_headers":generate_headers(a.destination,check=a.check)},sort_keys=True))
if __name__=="__main__": main()
