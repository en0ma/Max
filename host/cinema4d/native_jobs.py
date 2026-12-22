"""Durable local job orchestration over the existing native MCP signatures.

Each stage starts an isolated C++ host from the last verified checkpoint.
The job is not a new SDK execution backend or an additional MCP tool.
No automatic replay after an uncertain or interrupted stage.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import secrets
from types import SimpleNamespace
from capability_registry.scene_catalog import contracts
from capability_registry.composition import composition_catalog
from capability_registry.scene_evidence import contract_digest
from host.cinema4d.native_mcp import launch,Session,publish
from host.cinema4d.native_checkpoints import load as load_checkpoint,ID,digest,LIMIT

KEY=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
MAX_JSON=2*1024*1024

def encoded(data):
    raw=json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if len(raw)>MAX_JSON:raise ValueError("native job data budget")
    return raw

def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_JSON:
        raise ValueError("invalid native job record")
    return json.loads(path.read_bytes())

def refs(value,known,depth=0):
    if depth>12:raise ValueError("native job argument depth")
    if type(value) is dict:
        if "$result" in value:
            if set(value)!={"$result","path"} or type(value["$result"]) is not str or value["$result"] not in known or (
                type(value["path"]) is not list or len(value["path"])>8 or any(type(k) is not str or not KEY.fullmatch(k) for k in value["path"])):
                raise ValueError("invalid native job result reference")
        else:
            for child in value.values():refs(child,known,depth+1)
    elif type(value) is list:
        if len(value)>4096:
            # Large mesh buffers have no nested references. The aggregate
            # serialized job budget and the method-specific codec still apply.
            if len(value)>MAX_JSON//2 or any(type(x) not in (int,float) for x in value):
                raise ValueError("native job array budget")
            return
        for child in value:refs(child,known,depth+1)

def resolve(value,results,document=None):
    if type(value) is dict:
        if value=={"$document":True} and document is not None:return document
        if "$result" in value:
            out=results[value["$result"]]
            for name in value["path"]:out=out[name]
            return out
        return {k:resolve(v,results,document) for k,v in value.items()}
    if type(value) is list:return [resolve(v,results,document) for v in value]
    return value

def validate(plan,*,external=False):
    if external:
        from capability_registry.external import rows as external_rows
        by_id={r['id']:r for r in external_rows() if not r["method"].startswith("mo_") and r['method'] not in ('save_copy','polygonize','evaluate','cache_message','cache_points','deform_cache_points')}
    else:
        rows=contracts();by_id={r['id']:r for r in rows+composition_catalog(rows)}
    if type(plan) is not list or not 1<=len(plan)<=32:raise ValueError("native job stage budget")
    known=set()
    for stage in plan:
        if type(stage) is not list or not 1<=len(stage)<=32:raise ValueError("native job call budget")
        for call in stage:
            if type(call) is not dict or set(call)!={"key","capability_id","arguments"}:
                raise ValueError("native job call fields")
            key,ident,args=call["key"],call["capability_id"],call["arguments"]
            if (type(key) is not str or not KEY.fullmatch(key) or key in known or type(ident) is not str or
                ident not in by_id or by_id[ident].get("opcode")==10 or type(args) is not dict):
                raise ValueError("invalid native job call")
            refs(args,known);known.add(key)
    encoded(plan)
    return plan

class NativeJob:
    def __init__(self,root,workspace):
        self.root=Path(root);self.workspace=Path(workspace).resolve(strict=True)
        if self.root.is_symlink() or not self.root.is_dir():raise ValueError("invalid job directory")
        self.manifest=read(self.root/"job.json")
        self.external=self.manifest.get("schema")==2
        expected={"schema","contract","plan","plan_sha256"}|({"source_sha256"} if self.external else set())
        if set(self.manifest)!=expected or self.manifest["schema"] not in (1,2) or self.manifest["contract"]!=self.contract(self.external):
            raise ValueError("native job contract mismatch")
        if self.external:
            if digest(self.root/"source.c4d",LIMIT)!=self.manifest["source_sha256"]:raise ValueError("external job source changed")
        self.plan=validate(self.manifest["plan"],external=self.external)
        if self.manifest["plan_sha256"]!=hashlib.sha256(encoded(self.plan)).hexdigest():raise ValueError("native job plan changed")

    @staticmethod
    def contract(external):
        if not external:return contract_digest()
        from host.cinema4d.external_checkpoint import contract
        return contract()

    @classmethod
    def create(cls,root,workspace,plan,*,source=None):
        plan=validate(plan,external=source is not None)
        root=Path(root);root.mkdir(mode=0o700)
        data={"schema":2 if source is not None else 1,"contract":cls.contract(source is not None),"plan":plan,"plan_sha256":hashlib.sha256(encoded(plan)).hexdigest()}
        if source is not None:
            import shutil
            source=Path(source)
            if source.suffix.lower()!=".c4d":raise ValueError("C4D source required")
            original=digest(source,LIMIT)
            with source.open("rb") as src,(root/"source.c4d").open("xb") as dst:shutil.copyfileobj(src,dst,1024*1024)
            if digest(root/"source.c4d",LIMIT)!=original or digest(source,LIMIT)!=original:raise ValueError("external source changed during staging")
            data["source_sha256"]=original
        publish(root/"job.json",encoded(data))
        return cls(root,workspace)

    def record_path(self,index):return self.root/("stage-"+str(index)+".json")
    def pending_path(self,index):return self.root/("stage-"+str(index)+".pending")

    def checkpoint_path(self,name):
        if type(name) is not str or not name.startswith("omni-") or not ID.fullmatch(name[5:]):
            raise ValueError("invalid job checkpoint location")
        path=self.workspace/name
        if path.is_symlink() or not path.is_dir():raise ValueError("invalid job checkpoint")
        return path

    def load_checkpoint(self,cp,identity):
        if self.external:
            from host.cinema4d.external_checkpoint import load
            return load(cp,identity[0],identity[2])
        return load_checkpoint(cp,identity[0],identity[2])

    def continuity(self,checkpoint,previous):
        if self.external:
            expected=previous["scene_sha256"] if previous else self.manifest["source_sha256"]
            if checkpoint["input_sha256"]!=expected or (previous and checkpoint["identity"]!=previous["identity"]):raise ValueError("external checkpoint chain mismatch")
        elif previous and (checkpoint["namespace"]!=previous["namespace"] or checkpoint["sequence"]<=previous["sequence"] or checkpoint["identity"]!=previous["identity"]):
            raise ValueError("native job identity continuity")

    def pending_record(self,index,prior):
        return encoded({"index":index,"prior":prior,"plan_sha256":self.manifest["plan_sha256"],
                        "source_sha256":self.manifest.get("source_sha256")})

    def interrupted_files(self,index,prior):
        if index>=len(self.plan):return []
        pending=self.pending_path(index)
        marker=pending.with_suffix(".pending.tmp")
        result=self.record_path(index).with_suffix(".json.tmp")
        for path in (pending,marker,result):
            if path.is_symlink() or (path.exists() and (
                    not path.is_file() or path.stat().st_nlink!=1 or path.stat().st_size>MAX_JSON)):
                raise ValueError("invalid pending stage")
        expected=self.pending_record(index,prior)
        if marker.exists():
            # Execution starts only after the marker is atomically published.
            if pending.exists() or result.exists() or not expected.startswith(marker.read_bytes()):
                raise ValueError("invalid interrupted marker")
            return [marker]
        if not pending.exists():
            if result.exists():raise ValueError("unscoped interrupted result")
            return []
        if pending.read_bytes()!=expected:raise ValueError("pending stage scope changed")
        # A temporary result is never authoritative, even if it parses.
        return [result,pending] if result.exists() else [pending]

    def uncertain(self,index,prior):
        return bool(self.interrupted_files(index,prior))

    def status(self):
        prior=None;results={};cursor=0;previous=None
        visited=set()
        if self.external and digest(self.root/"source.c4d",LIMIT)!=self.manifest["source_sha256"]:
            raise ValueError("external job source changed")
        for i,stage in enumerate(self.plan):
            path=self.record_path(i)
            if path.is_symlink():raise ValueError("invalid native job record")
            if not path.exists():
                for j in range(i+1,len(self.plan)):
                    for future in (self.record_path(j),self.pending_path(j)):
                        temporary=future.with_suffix(future.suffix+".tmp")
                        if future.exists() or future.is_symlink() or temporary.exists() or temporary.is_symlink():
                            raise ValueError("native job record gap")
                break
            data=read(path)
            if (set(data)!={"index","prior","checkpoint","checkpoint_sha256","results","identity","plan_sha256"} or
                data["index"]!=i or data["prior"]!=prior or data["plan_sha256"]!=self.manifest["plan_sha256"] or
                type(data["results"]) is not dict or set(data["results"])!={c["key"] for c in stage}):
                raise ValueError("native job record mismatch")
            if self.external:
                if type(data["checkpoint"]) is not str or data["checkpoint"] in visited:
                    raise ValueError("external checkpoint reused")
                visited.add(data["checkpoint"])
            cp=self.checkpoint_path(data["checkpoint"])
            if hashlib.sha256((cp/"checkpoint.json").read_bytes()).hexdigest()!=data["checkpoint_sha256"]:
                raise ValueError("native job checkpoint record changed")
            identity=data["identity"]
            checkpoint=self.load_checkpoint(cp,identity)
            if checkpoint["identity"]!=identity:raise ValueError("native job checkpoint identity changed")
            self.continuity(checkpoint,previous);previous=checkpoint
            prior=data["checkpoint"];results.update(data["results"]);cursor=i+1
        return {"cursor":cursor,"complete":cursor==len(self.plan),"checkpoint":prior,
                "results":results,"uncertain":self.uncertain(cursor,prior)}

    @contextmanager
    def exclusive(self):
        # An OS lock is released on process exit, unlike the durable pending
        # marker. Recovery cannot race a still-active controller.
        path=self.root/"controller.lock"
        if path.is_symlink():raise ValueError("invalid job controller lock")
        with path.open("a+b") as stream:
            if stream.tell()==0:stream.write(b"0");stream.flush()
            stream.seek(0)
            import os
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
                try:yield
                finally:stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                try:yield
                finally:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)

    def advance(self,expected_cursor,execute):
        with self.exclusive():return self._advance(expected_cursor,execute)

    def _advance(self,expected_cursor,execute):
        # Exclusive marker remains after failure or process crash. Never
        # infer that a missing result means a mutation did not execute.
        status=self.status()
        if type(expected_cursor) is not int or expected_cursor!=status["cursor"] or status["complete"] or status["uncertain"]:
            raise ValueError("native job cursor unavailable")
        index=expected_cursor;pending=self.pending_path(index)
        publish(pending,self.pending_record(index,status["checkpoint"]))
        prior=self.checkpoint_path(status["checkpoint"]) if status["checkpoint"] else None
        directory,identity,results=execute(self.plan[index],status["results"],prior)
        directory=Path(directory)
        if directory.resolve()!=self.checkpoint_path(directory.name).resolve():raise ValueError("native job output scope")
        if self.external and any(read(self.record_path(i))["checkpoint"]==directory.name for i in range(index)):
            raise ValueError("external checkpoint reused")
        checkpoint=self.load_checkpoint(directory,identity)
        if checkpoint["identity"]!=list(identity):raise ValueError("native job output identity")
        if set(results)!={c["key"] for c in self.plan[index]}:raise ValueError("native job output keys")
        old=self.load_checkpoint(prior,identity) if prior else None
        self.continuity(checkpoint,old)
        data={"index":index,"prior":status["checkpoint"],"checkpoint":directory.name,
            "checkpoint_sha256":hashlib.sha256((directory/"checkpoint.json").read_bytes()).hexdigest(),
            "results":results,"identity":list(identity),"plan_sha256":self.manifest["plan_sha256"]}
        # Revalidate the committed chain after the worker returns. A partial
        # output or a replaced parent must never advance the job cursor.
        latest=self.status()
        if not latest["uncertain"] or latest["cursor"]!=index or latest["checkpoint"]!=status["checkpoint"]:
            raise ValueError("stage changed during execution")
        publish(self.record_path(index),encoded(data))
        pending.unlink()
        return self.status()

    def recover(self,expected_cursor):
        """Explicit operator abandonment of an uncommitted isolated attempt.

        The next launch starts from the prior verified checkpoint, never
        from the possibly mutated live process. Preserve the failure record.
        """
        with self.exclusive():
            status=self.status()
            if type(expected_cursor) is not int or expected_cursor!=status["cursor"] or not status["uncertain"]:raise ValueError("no uncertain native job stage")
            prefix="abandoned-"+str(expected_cursor)+"-"+secrets.token_hex(8)
            # Move the result first. A second interruption leaves the marker
            # in place, so another advance still requires explicit recovery.
            for path in self.interrupted_files(expected_cursor,status["checkpoint"]):
                suffix=".json" if path.suffix==".pending" else "".join(path.suffixes)
                path.rename(self.root/(prefix+suffix))

class LocalTools:
    def __init__(self):self.functions={}
    def tool(self):
        def bind(fn):
            self.functions[fn.__name__]=fn;return fn
        return bind

def execute_stage(args,stage,prior_results,prior,*,job=None):
    from host.cinema4d.scene_mcp import register
    from host.cinema4d.native_mcp import enabled_opcodes
    local=SimpleNamespace(**vars(args));external=job is not None and job.external
    local.resume=None if external else prior
    local.input=(prior/"external-result.c4d" if prior else job.root/"source.c4d") if external else None
    with launch(local) as (worker,manifest,identity):
        if external and prior:
            previous=job.load_checkpoint(prior,identity)
            if previous["identity"]!=list(identity):raise ValueError("external resume host build changed")
        tools=LocalTools();session=Session(worker,manifest,identity);discovery=None
        if external:
            from host.cinema4d.external_session import ExternalSession
            discovery=ExternalSession(worker);session.discovery=discovery
        register(tools,session,manifest,start_sequence=worker.sequence,
                 namespace=worker.namespace,enabled_opcodes=[] if external else enabled_opcodes(manifest),discovery=discovery)
        results=dict(prior_results);stage_results={}
        invoke=tools.functions["invoke_capability"]
        for call in stage:
            result=invoke(call["capability_id"],resolve(call["arguments"],results,worker.namespace+":document" if external else None))
            if result.isError or result.structuredContent["capability_id"]!=call["capability_id"]:raise RuntimeError("native job invocation failed")
            value=result.structuredContent["result"]
            results[call["key"]]=value;stage_results[call["key"]]=value
        if external:
            save_id=next(r["id"] for r in discovery.rows.values() if r["method"]=="save_copy")
            result=invoke(save_id,{"receiver_id":worker.namespace+":document","arguments":[]})
        else:
            save_id=next(r["id"] for r in contracts() if r["opcode"]==10)
            result=invoke(save_id,{})
        if result.isError or worker.scene is None:raise RuntimeError("native job checkpoint not published")
        return worker.directory,identity,stage_results

def main():
    parser=argparse.ArgumentParser(description="Local durable native job controller")
    parser.add_argument("action",choices=("create","status","advance","recover"))
    parser.add_argument("--job",type=Path,required=True)
    parser.add_argument("--workspace",type=Path,required=True)
    parser.add_argument("--plan",type=Path)
    parser.add_argument("--input",type=Path,help="Create an external-document job from a trusted source copy")
    parser.add_argument("--cursor",type=int)
    for name in ("commandline","module","catalog","archive"):parser.add_argument("--"+name,type=Path)
    parser.add_argument("--confirm-authorized-host",action="store_true")
    args=parser.parse_args()
    job=NativeJob.create(args.job,args.workspace,read(args.plan),source=args.input) if args.action=="create" else NativeJob(args.job,args.workspace)
    if args.action=="advance":
        if not args.confirm_authorized_host or any(getattr(args,k) is None for k in ("commandline","module","catalog","archive")):
            parser.error("advance requires the authorized native build and host")
        job.advance(args.cursor,lambda stage,results,prior:execute_stage(args,stage,results,prior,job=job))
    elif args.action=="recover":job.recover(args.cursor)
    print(json.dumps(job.status(),indent=2))
if __name__=="__main__":main()
