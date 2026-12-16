"""Explicit test-only semantic review for generated native acceptance.

These are SDK signatures, not operational catalog entries. Discovery, object
compilation, export inspection and a separately authorized host remain required.
"""
import argparse
import hashlib
import json
from pathlib import Path
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe,describe_mutation
from binding_codegen.discovery_owner import generate
from capability_registry.registry import key_for

GETTER="BaseObject::GetFrozenPos() const -> Vector"
SETTER="BaseObject::SetFrozenPos(const Vector&) -> void"

def reviews():
    return [
        {"id":key_for(GETTER),"signature":GETTER,"review_id":"acceptance.frozen_position.read.v1",
         "argument_bounds":[],"result_bounds":[-1000,1000],"guard":"none"},
        {"id":key_for(SETTER),"signature":SETTER,"review_id":"acceptance.frozen_position.write.v1",
         "argument_bounds":[[-1000,1000]],"result_bounds":[-1000,1000],"guard":"value_write","readback_id":key_for(GETTER)},
    ]

def prelink(archive):
    with archive.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    rows={r["signature"]:r for r in plan(archive)[0]}
    if GETTER not in rows or SETTER not in rows:
        missing=[s for s in (GETTER,SETTER) if s not in rows]
        raise ValueError("acceptance SDK signatures absent: "+", ".join(missing))
    reader=describe(rows[GETTER]);writer=describe_mutation(rows[SETTER])
    if reader is None or writer is None:raise ValueError("acceptance SDK codecs absent")
    manifest={"schema_version":1,"archive_sha256":digest,"reviews":reviews()}
    generate([reader],manifest,digest,[writer])
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(prelink(a.archive),indent=2),encoding="utf-8")

if __name__=="__main__":main()
