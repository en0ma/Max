"""Hash-bound authored external copies, not solver checkpoints or live leases."""
import hashlib
import json
from pathlib import Path
from capability_registry.external import rows
from host.cinema4d.native_checkpoints import digest,HASH,ID,LIMIT

def contract():
    return hashlib.sha256(json.dumps(rows(),sort_keys=True,separators=(",",":")).encode()).hexdigest()

OUTPUTS={"authored":"external-result.c4d","cached":"external-cached.c4d","evaluated":"external-evaluated.c4d"}

def checked_directory(directory,namespace):
    directory=Path(directory)
    if (type(namespace) is not str or not ID.fullmatch(namespace) or directory.name!="omni-"+namespace
            or directory.is_symlink() or not directory.is_dir()):
        raise ValueError("external artifact scope")
    return directory

def manifest(directory,namespace,kind):
    directory=checked_directory(directory,namespace)
    if kind not in OUTPUTS:raise ValueError("external artifact kind")
    path=directory/OUTPUTS[kind]
    source=directory/"external-input.c4d"
    if path.is_symlink() or source.is_symlink() or not path.is_file() or not source.is_file():
        raise ValueError("external artifact location")
    if path.samefile(source) or path.stat().st_nlink!=1:raise ValueError("aliased output")
    return {"schema":1,"namespace":namespace,"kind":kind,"file":path.name,"bytes":path.stat().st_size,
            "sha256":digest(path,LIMIT),"input_sha256":digest(source,LIMIT),"contract":contract()}

def publish_manifest(directory,namespace,kind):
    from host.cinema4d.native_mcp import publish as atomic
    data=manifest(directory,namespace,kind)
    atomic(Path(directory)/"artifact.json",json.dumps(data,sort_keys=True,separators=(",",":")).encode())
    return data

def load_manifest(directory,namespace,kind):
    directory=checked_directory(directory,namespace)
    path=directory/"artifact.json"
    digest(path,8192)
    expected=manifest(directory,namespace,kind)
    if path.read_bytes()!=json.dumps(expected,sort_keys=True,separators=(",",":")).encode():
        raise ValueError("external artifact manifest mismatch")
    return expected

def publish(directory,identity,namespace,sequence):
    from host.cinema4d.native_mcp import publish as atomic
    directory=checked_directory(directory,namespace)
    artifact=publish_manifest(directory,namespace,"authored")
    data={"schema":1,"mode":"external_authored_copy","contract":contract(),"identity":list(identity),
          "namespace":namespace,"sequence":sequence,"input_sha256":artifact["input_sha256"],
          "scene_sha256":artifact["sha256"]}
    validate(data,identity[0],identity[2])
    atomic(directory/"checkpoint.json",json.dumps(data,sort_keys=True,separators=(",",":")).encode())
    return data

def validate(data,sdk,binary):
    from host.cinema4d.rpc_lab import SCENE_MAX
    if (type(data) is not dict or set(data)!={"schema","mode","contract","identity","namespace","sequence","input_sha256","scene_sha256"}
        or type(data["schema"]) is not int or data["schema"]!=1 or data["mode"]!="external_authored_copy" or data["contract"]!=contract()
        or type(data["identity"]) is not list or len(data["identity"])!=3
        or data["identity"][0]!=sdk or data["identity"][2]!=binary
        or any(type(v) is not str for v in data["identity"]) or not HASH.fullmatch(sdk) or not HASH.fullmatch(binary)
        or any(type(data[k]) is not str for k in ("namespace","input_sha256","scene_sha256"))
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
    artifact=load_manifest(directory,data["namespace"],"authored")
    if artifact["input_sha256"]!=data["input_sha256"] or artifact["sha256"]!=data["scene_sha256"]:
        raise ValueError("external checkpoint artifact changed")
    return data
