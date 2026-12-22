"""Installed generated SDK bindings in the native-only managed worker.

The local operator supplies exact object/link evidence and an explicit review
manifest. No Python SDK, feature catalog or caller-selected native pointer.
The C++ owner resolves receivers and verifies writes with the reviewed getter;
the worker journals those writes before responding and checks save/reopen.
"""
import hashlib
import json
from pathlib import Path
import re
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe,describe_mutation,describe_borrowed,describe_buffer
from binding_codegen.discovery_owner import generate as generate_owner,policy_digest
from capability_registry.binding_discovery import candidates,merge,merge_batch_evidence,merge_link_evidence
from capability_registry.native_admission import argument_inside,inside
from capability_registry.scene_catalog import SCENE_LIMIT
from host.cinema4d.native_wire import encode_request,Int64Argument,ResourceArgument,RealBufferArgument,IndexBufferArgument

def read_evidence(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=32*1024*1024:
        raise ValueError("invalid local discovery evidence file")
    return json.loads(path.read_bytes())

class NativeDiscoverySession:
    def __init__(self,worker,archive,objects,links,manifest):
        sdk,host,binary=worker.identity
        self.worker=worker;self.namespace=worker.namespace;self.scene=self
        self.discovery_writes_uncheckpointed=False
        self.external=bool(getattr(worker,"external",False))
        with Path(archive).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=sdk:raise ValueError("discovery archive mismatch")
        if (type(manifest) is not dict or set(manifest)!={"schema_version","archive_sha256","host_build","binary_sha256","reviews"} or
            manifest["schema_version"]!=1 or (manifest["archive_sha256"],manifest["host_build"],manifest["binary_sha256"])!=(sdk,host,binary) or
            links["report"].get("binary_sha256")!=binary or links.get("owner_policy_verified") is not True):
            raise ValueError("native discovery evidence identity")
        registry={"sdk_archive_sha256":sdk,"capabilities":[]}
        merge(registry,candidates(archive)[0])
        merge_batch_evidence(registry,objects);merge_link_evidence(registry,links)
        linked={r["id"] for r in links["results"] if r["status"]=="linked_export"}
        rows=[r for r in plan(archive)[0] if r["id"] in linked]
        reads=[v for r in rows if (v:=describe(r) or describe_borrowed(r) or describe_buffer(r)) is not None]
        writes=[v for r in rows if (v:=describe_mutation(r)) is not None]
        installed=links.get("owner_reviews",[])
        if type(installed) is not list or not installed:raise ValueError("no compiled discovery reviews")
        pre=[{k:v for k,v in r.items() if k not in ("receiver","components","result_type")} for r in installed]
        _,compiled=generate_owner(reads,{"schema_version":1,"archive_sha256":sdk,"reviews":pre},sdk,writes)
        marker=policy_digest(sdk,compiled)
        if (compiled!=installed or marker!=links.get("owner_policy_sha256") or
            marker!=worker.discovery_marker):
            raise ValueError("native compiled discovery policy mismatch")
        by_id={r["id"]:r for r in compiled}
        readable={r["id"]:r for r in reads};writable={r["id"]:r for r in writes}
        self.rows={}
        selected=manifest["reviews"]
        if type(selected) is not list or not 1<=len(selected)<=1024:raise ValueError("native discovery review selection")
        for review in selected:
            if type(review) is not dict or review.get("id") not in by_id:raise ValueError("unknown discovery review")
            ident=review["id"];policy=by_id[ident]
            expected={k:v for k,v in policy.items() if k not in ("guard","receiver","components","result_type")}
            if review!=expected or ident in self.rows:raise ValueError("host review differs from compiled policy")
            write=policy["guard"]=="value_write"
            if write and self.external:raise ValueError("external generated mutations require native persistence policy")
            binding=(writable if write else readable)[ident]
            self.rows[ident]={**binding,**policy,"runtime_enabled":False,"execution_strategy":"generated_cpp",
                "effect":"write" if write else "read","checkpoint_observed":write,
                "document_scope":"external" if self.external else "managed"}
    @property
    def seq(self):return self.worker.sequence
    def reserve(self,count):
        if type(count) is not int or not 1<=count<=8 or self.seq+count>=SCENE_LIMIT or self.worker.failed:
            raise ValueError("native discovery sequence budget")
    def receiver(self,row,value):
        if type(value) is not str:raise ValueError("invalid native receiver")
        if getattr(self,"external",False):
            match=re.fullmatch(self.namespace+r":e([1-9][0-9]{0,3})",value)
            if not match:raise ValueError("foreign external receiver")
            return int(match.group(1))
        match=re.fullmatch(self.namespace+r":(m?)([1-9][0-9]{0,3})",value)
        if not match or not 1<=int(match.group(2))<=SCENE_LIMIT:
            raise ValueError("foreign managed receiver")
        if match.group(1) and row["receiver"] not in ("BaseMaterial","BaseList2D"):
            raise ValueError("material receiver type mismatch")
        return int(match.group(2))
    def prepare(self,ident,args):
        row=self.rows.get(ident)
        if row is None or type(args) is not dict or set(args)!={"receiver_id","arguments"}:
            raise ValueError("unknown native discovery call")
        receiver=args["receiver_id"];values=args["arguments"]
        receiver_id=self.receiver(row,receiver)
        if (type(values) is not list or
            len(values)!=len(row["arguments"]) or
            not all(argument_inside(v,k,b) for v,k,b in zip(values,row["arguments"],row["argument_bounds"]))):
            raise ValueError("invalid native discovery receiver or argument")
        # Validate exact wire budget before invoking any member of a batch.
        encode_request(self.seq+1,ident,receiver_id,self.convert(row,values))
        return ident,args
    @staticmethod
    def convert(row,values):
        return [Int64Argument(int(v)) if k=="omni::native_call::Int64Value" else float(v) if k in ("double","float") else [float(x) for x in v] if k.endswith(("VectorValue","MatrixValue")) else v
                for k,v in zip(row["arguments"],values)]
    def invoke(self,ident,args):
        self.reserve(1);ident,args=self.prepare(ident,args)
        row=self.rows[ident];values=self.convert(row,args["arguments"])
        status,result=self.worker.exchange_contextual(ident,self.receiver(row,args["receiver_id"]),values)
        if status!="verified":return {"status":status}
        if row["result_type"] in ("real_buffer","index_buffer"):
            real=row["result_type"]=="real_buffer"
            kind=RealBufferArgument if real else IndexBufferArgument
            expected=args["arguments"][1]*row["components"]
            if type(result) is not list or len(result)!=1 or type(result[0]) is not kind or len(result[0].values)!=expected or not all(
                inside(v,"double" if real else "std::int32_t",row["result_bounds"]) for v in result[0].values):
                self.worker.failed=True
                raise RuntimeError("native counted buffer receipt mismatch")
            return {"status":"verified","result":{"value":list(result[0].values)}}
        if row["result_type"]=="managed_resource":
            if type(result) is not list or len(result)!=1 or type(result[0]) is not ResourceArgument or not 0<=result[0].id<=(min(row["result_bounds"][1],9999) if self.external else min(self.seq-1,SCENE_LIMIT)):
                self.worker.failed=True
                raise RuntimeError("native borrowed result outside managed identities")
            ident=result[0].id
            prefix=":e" if self.external else ":m" if row.get("target")=="BaseMaterial" else ":"
            return {"status":"verified","result":{"value":[self.namespace+prefix+str(ident) if ident else None]}}
        if row["result_type"]=="std::int64_t" and type(result) is list:
            result=[str(v.value) if type(v) is Int64Argument else None for v in result]
        if (type(result) is not list or len(result)!=row["components"] or
            not all(inside(v,row["result_type"],row["result_bounds"]) for v in result)):
            self.worker.failed=True
            raise RuntimeError("native discovery receipt codec mismatch")
        return {"status":"verified","result":{"value":result}}
