"""Hash-bound authored external copies, not solver checkpoints or live leases."""
import hashlib
import json
from pathlib import Path
from capability_registry.external import rows
from host.cinema4d.native_checkpoints import digest,HASH,ID,LIMIT

def contract():
    return hashlib.sha256(json.dumps(rows(),sort_keys=True,separators=(",",":")).encode()).hexdigest()

def publish(directory,identity,namespace,sequence):
    from host.cinema4d.native_mcp import publish as atomic
    directory=Path(directory)
    data={"schema":1,"mode":"external_authored_copy","contract":contract(),"identity":list(identity),
          "namespace":namespace,"sequence":sequence,"input_sha256":digest(directory/"external-input.c4d",LIMIT),
          "scene_sha256":digest(directory/"external-result.c4d",LIMIT)}
    validate(data,identity[0],identity[2])
    atomic(directory/"checkpoint.json",json.dumps(data,sort_keys=True,separators=(",",":")).encode())
    return data

def validate(data,sdk,binary):
    from host.cinema4d.rpc_lab import SCENE_MAX
    if (type(data) is not dict or set(data)!={"schema","mode","contract","identity","namespace","sequence","input_sha256","scene_sha256"}
        or data["schema"]!=1 or data["mode"]!="external_authored_copy" or data["contract"]!=contract()
        or type(data["identity"]) is not list or len(data["identity"])!=3
        or data["identity"][0]!=sdk or data["identity"][2]!=binary
        or any(type(v) is not str for v in data["identity"]) or not HASH.fullmatch(sdk) or not HASH.fullmatch(binary)
        or not ID.fullmatch(data["namespace"]) or type(data["sequence"]) is not int or not 1<=data["sequence"]<SCENE_MAX
        or not HASH.fullmatch(data["input_sha256"]) or not HASH.fullmatch(data["scene_sha256"])):
        raise ValueError("external checkpoint identity")

def load(directory,sdk,binary):
    directory=Path(directory)
    if directory.is_symlink() or not directory.is_dir():raise ValueError("external checkpoint directory")
    path=directory/"checkpoint.json"
    digest(path,8192)
    data=json.loads(path.read_bytes());validate(data,sdk,binary)
    if data["namespace"]!=directory.name[5:] or directory.name!="omni-"+data["namespace"]:
        raise ValueError("external checkpoint scope")
    if digest(directory/"external-input.c4d",LIMIT)!=data["input_sha256"] or digest(directory/"external-result.c4d",LIMIT)!=data["scene_sha256"]:
        raise ValueError("external checkpoint artifact changed")
    return data
