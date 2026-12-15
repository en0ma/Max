"""Deterministic build-stage generation of reviewed Genome native headers."""
import argparse
import hashlib
import json
from pathlib import Path
from binding_codegen.typed import scene_header, scalar_parameter_header, transaction_policy_header

def sources():
    return {
        "omni_generated_scene_bindings.h":scene_header(),
        "omni_generated_scalar_parameters.h":scalar_parameter_header(),
        "omni_generated_transaction_policy.h":transaction_policy_header(),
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
