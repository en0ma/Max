"""Immutable native-managed checkpoints. No SDK imports or pointer state."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
from capability_registry.scene_evidence import contract_digest

HASH=re.compile(r"[0-9a-f]{64}")
ID=re.compile(r"[0-9a-f]{32}")
LIMIT=512*1024*1024
STATE_LIMIT=4+8*262144

def digest(path,limit):
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=limit:
        raise ValueError("invalid checkpoint artifact")
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def state_digest(path):
    value=digest(path,STATE_LIMIT)
    with path.open("rb") as stream:magic=stream.read(4)
    if magic!=b"OBS1" or path.stat().st_size<12 or (path.stat().st_size-4)%8:
        raise ValueError("invalid native observation snapshot")
    return value

def publish(directory,identity,namespace,sequence):
    from host.cinema4d.rpc_lab import SCENE_MAX
    directory=Path(directory)
    if not ID.fullmatch(namespace) or type(sequence) is not int or not 1<=sequence<=SCENE_MAX:
        raise ValueError("checkpoint scope")
    if len(identity)!=3 or not HASH.fullmatch(identity[0]) or not HASH.fullmatch(identity[2]):
        raise ValueError("checkpoint build identity")
    data={"schema":1,"identity":list(identity),"contract":contract_digest(),"namespace":namespace,
          "sequence":sequence,"scene_sha256":digest(directory/"scene.c4d",LIMIT),
          "state_sha256":state_digest(directory/"scene.state")}
    from host.cinema4d.native_mcp import publish as atomic
    atomic(directory/"checkpoint.json",json.dumps(data,sort_keys=True,separators=(",",":")).encode())
    return data

def load(directory,sdk,binary):
    from host.cinema4d.rpc_lab import SCENE_MAX
    directory=Path(directory)
    if directory.is_symlink() or not directory.is_dir():raise ValueError("invalid checkpoint directory")
    path=directory/"checkpoint.json"
    digest(path,8192)
    data=json.loads(path.read_bytes())
    if (type(data) is not dict or set(data)!={"schema","identity","contract","namespace","sequence","scene_sha256","state_sha256"}
        or data["schema"]!=1 or data["contract"]!=contract_digest() or type(data["identity"]) is not list
        or len(data["identity"])!=3 or data["identity"][0]!=sdk or data["identity"][2]!=binary
        or type(data["identity"][1]) is not str or not ID.fullmatch(data["namespace"])
        or type(data["sequence"]) is not int or not 1<=data["sequence"]<SCENE_MAX):
        raise ValueError("checkpoint identity or budget mismatch")
    if digest(directory/"scene.c4d",LIMIT)!=data["scene_sha256"] or state_digest(directory/"scene.state")!=data["state_sha256"]:
        raise ValueError("checkpoint artifact mismatch")
    return data

def stage(source,target,data):
    source,target=Path(source),Path(target)
    if any(target.iterdir()):raise ValueError("resume destination not empty")
    for old,new,key,limit in (("scene.c4d","resume.c4d","scene_sha256",LIMIT),("scene.state","resume.state","state_sha256",STATE_LIMIT)):
        with (source/old).open("rb") as src,(target/new).open("xb") as dst:shutil.copyfileobj(src,dst,1024*1024)
        if digest(target/new,limit)!=data[key]:raise ValueError("staged checkpoint changed")
    with (target/"resume.sequence").open("xb") as stream:stream.write(struct.pack("<I",data["sequence"]))
