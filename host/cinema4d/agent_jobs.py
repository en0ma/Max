"""Trusted owner-thread durable jobs for the document-preserving editor.

A stage is a bounded transaction followed by a verified immutable checkpoint.
The journal is written before any SDK execution. Interrupted stages are never
automatically replayed. Recovery restores the last committed checkpoint, not
the partially mutated document. This is a local embedding API, not a remote
permission or file provisioning interface.
"""
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from threading import get_ident
from capability_registry.unified import catalog,select
from host.cinema4d.sessions import digest,canonical
from host.cinema4d.external_document import load_external
from host.cinema4d.external_editor import ExternalEditor,observed_state,topology,close
from host.cinema4d.external_owner import ExternalOwner

TOKEN=re.compile(r"^[a-f0-9]{32}$")
MAX_JOURNAL=16*1024*1024
FORBIDDEN={"begin_edit_transaction","commit_edit_transaction","rollback_edit_transaction",
           "save_scene","package_scene","render_frames","render_multipass"}

def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def fingerprint(value):return hashlib.sha256(encoded(value)).hexdigest()

def atomic_json(path,value):
    data=encoded(value)
    if len(data)>MAX_JOURNAL: raise ValueError("journal size")
    tmp=path.with_name(path.name+"."+secrets.token_hex(8)+".tmp")
    try:
        with tmp.open("xb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
        # Directory sync on platforms supporting it. Windows replace remains
        # atomic but power-loss durability is not guaranteed by this helper.
        if os.name!="nt":
            fd=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
    finally:
        if tmp.exists():tmp.unlink()

def read_json(path):
    if path.is_symlink():raise ValueError("symlink journal")
    with path.open("rb") as f:data=f.read(MAX_JOURNAL+1)
    if len(data)>MAX_JOURNAL:raise ValueError("journal size")
    return json.loads(data)

def local_id(value):
    if type(value) is not str or not TOKEN.fullmatch(value):raise ValueError("invalid local job ID")
    return value

class ExternalCheckpoints:
    """Checkpoint state is local trusted workspace data, not caller input."""
    def __init__(self,c4d,workspace,identity,*,policy_revision,editor_options=None):
        if not isinstance(policy_revision,str) or not policy_revision:raise ValueError("explicit local policy revision required")
        self.c4d=c4d;self.root=Path(workspace).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.identity=list(identity);self.policy=policy_revision;self.options=dict(editor_options or {})
        self.contract=fingerprint(catalog())
    def save(self,editor):
        editor.check()
        if editor.transaction is not None or editor.uncertain:raise ValueError("uncommitted or uncertain checkpoint")
        key=secrets.token_hex(16);path=self.root/(key+".c4d")
        editor._save_verified(path)
        data={"schema":1,"identity":self.identity,"policy":self.policy,"contract":self.contract,
              "sha256":digest(path),"namespace":editor.namespace,"order":editor.object_order,
              "next_id":editor.next_object_id,"state_sha256":fingerprint(observed_state(editor.doc,self.c4d)),
              "edits":list(editor.edited.values()),"source_sha256":editor.source_hash}
        atomic_json(self.root/(key+".json"),data)
        return key
    def restore(self,key,*,source_path=None):
        key=local_id(key); data=read_json(self.root/(key+".json"));path=self.root/(key+".c4d")
        if (data.get("schema")!=1 or data.get("identity")!=self.identity or data.get("policy")!=self.policy or
            data.get("contract")!=self.contract or path.is_symlink() or digest(path)!=data.get("sha256")):
            raise ValueError("checkpoint identity or integrity mismatch")
        if source_path is not None and digest(Path(source_path))!=data["source_sha256"]:
            raise ValueError("original source changed")
        doc,_=load_external(self.c4d,path)
        editor=ExternalEditor(self.c4d,doc,self.root,data["source_sha256"],source_path=source_path,**self.options)
        order=data["order"];next_id=data["next_id"]
        if (type(order) is not list or len(order)!=len(editor.object_order) or
            any(type(i) is not int or i<1 for i in order) or len(set(order))!=len(order) or
            type(next_id) is not int or next_id<=max(order,default=0)):
            raise ValueError("checkpoint resource identity mismatch")
        editor.namespace=local_id(data["namespace"]);editor.object_order=order;editor.next_object_id=next_id
        if fingerprint(observed_state(doc,self.c4d))!=data["state_sha256"]:raise ValueError("checkpoint scene mismatch")
        for reader,args,expected in data["edits"]:
            actual=editor._read(reader,args)
            if actual.keys()!=expected.keys() or any(not close(actual[k],v) for k,v in expected.items()):
                raise ValueError("checkpoint edit mismatch")
            editor.edited[(reader,json.dumps(args,sort_keys=True))]=(reader,args,expected)
        return editor

def resolve(value,results):
    if type(value) is dict:
        if set(value)=={"$result"}:
            path=value["$result"]
            if type(path) is not list or not 2<=len(path)<=12 or path[0] not in results:raise ValueError("invalid result reference")
            result=results[path[0]]
            for key in path[1:]:
                if type(result) is list and type(key) is int and 0<=key<len(result):result=result[key]
                elif type(result) is dict and type(key) is str and key in result:result=result[key]
                else:raise ValueError("invalid result path")
            return result
        return {k:resolve(v,results) for k,v in value.items()}
    if type(value) is list:return [resolve(v,results) for v in value]
    return value

class AgentJobs:
    """Single owner process per trusted workspace. Never share writers."""
    def __init__(self,checkpoints,*,permissions=None):
        self.owner=get_ident();self.checkpoints=checkpoints
        self.permissions=permissions
        self.rows={r["id"]:r for r in select(catalog(),"external")}
        self.root=checkpoints.root/"jobs";self.root.mkdir(exist_ok=True)
        self.active=set()
    def check(self):
        if get_ident()!=self.owner:raise RuntimeError("job owner thread required")
    def path(self,key):return self.root/(local_id(key)+".json")
    def load(self,key):
        self.check();data=read_json(self.path(key))
        if (data["id"]!=key or data["identity"]!=self.checkpoints.identity or
            data["contract"]!=self.checkpoints.contract or data["policy"]!=self.checkpoints.policy):
            raise ValueError("job identity mismatch")
        if data["plan_sha256"]!=fingerprint(data["stages"]):raise ValueError("job plan changed")
        return data
    def create(self,editor,stages):
        self.check()
        if type(stages) is not list or not 1<=len(stages)<=4096:raise ValueError("stage limit")
        ids=set()
        for stage in stages:
            if type(stage) is not list or not 1<=len(stage)<=64:raise ValueError("stage call limit")
            for call in stage:
                if type(call) is not dict or set(call)!={"id","capability_id","arguments"}:raise ValueError("call shape")
                ident=call["id"]; row=self.rows.get(call["capability_id"])
                if (type(ident) is not str or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",ident) or ident in ids or
                    row is None or row["name"] in FORBIDDEN or type(call["arguments"]) is not dict):raise ValueError("invalid stage call")
                ids.add(ident)
        key=secrets.token_hex(16)
        data={"id":key,"identity":self.checkpoints.identity,"contract":self.checkpoints.contract,
              "policy":self.checkpoints.policy,"stages":canonical(stages),"plan_sha256":fingerprint(stages),
              "cursor":0,"status":"ready","checkpoint":self.checkpoints.save(editor),"results":{}}
        atomic_json(self.path(key),data)
        return key
    def advance(self,key,*,source_path=None):
        self.check()
        data=self.load(key)
        if data["status"]!="ready" or key in self.active:raise ValueError("job not ready")
        self.active.add(key)
        owner=None
        try:
            editor=self.checkpoints.restore(data["checkpoint"],source_path=source_path)
            owner=ExternalOwner(editor,tuple(self.checkpoints.identity),permissions=self.permissions)
            stage=data["stages"][data["cursor"]]
            # The previous checkpoint remains authoritative until publication.
            data["status"]="running";atomic_json(self.path(key),data)
            results=dict(data["results"])
            owner.invoke(editor.by_name["begin_edit_transaction"],{})
            for call in stage:
                args=resolve(call["arguments"],results)
                results[call["id"]]=owner.invoke(call["capability_id"],args)
            owner.invoke(editor.by_name["commit_edit_transaction"],{})
            checkpoint=self.checkpoints.save(editor)
            data["checkpoint"]=checkpoint;data["results"]=results;data["cursor"]+=1
            data["status"]="completed" if data["cursor"]==len(data["stages"]) else "ready"
            atomic_json(self.path(key),data)
            return {"status":data["status"],"cursor":data["cursor"],"checkpoint":checkpoint}
        except Exception:
            # Don't publish partial results or retry a possibly executed call.
            # A crash leaves the durable running marker with the same meaning.
            persisted=self.load(key)
            if persisted["status"]=="running":
                persisted["status"]="interrupted";atomic_json(self.path(key),persisted)
            raise
        finally:
            if owner is not None:owner.close()
            self.active.discard(key)
    def recover(self,key,*,source_path=None):
        self.check();data=self.load(key)
        if key in self.active or data["status"] not in ("running","interrupted"):raise ValueError("job not interrupted")
        self.checkpoints.restore(data["checkpoint"],source_path=source_path)
        data["status"]="ready";atomic_json(self.path(key),data)
    def cancel(self,key):
        self.check();data=self.load(key)
        if key in self.active or data["status"]!="ready":raise ValueError("cancel only at committed boundary")
        data["status"]="canceled";atomic_json(self.path(key),data)
