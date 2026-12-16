"""Local, acceptance-only session for installed reviewed discovery bindings.

The embedding supplies the exact plugin file and host identity, its licensed
Cinema 4D LiveScene, and an independent observer. The plugin is never loaded
or replaced by this adapter. A trusted embedding can bind the four generic MCP tools.
"""
import hashlib
import json
from pathlib import Path
from threading import get_ident
from binding_codegen.discovery_owner import policy_digest
from binding_codegen.native_batch import plan
from binding_codegen.discovery_dispatch import describe,describe_mutation
from capability_registry.native_admission import compile_admission,SCOPE
from capability_registry.linker import Context,Linker
from capability_registry.dispatcher import Dispatcher
from host.cinema4d.native_wire import WireReadBackend

FIELDS=("id","signature","review_id","argument_bounds","result_bounds")

class DiscoverySession:
    def __init__(self,scene,archive,object_evidence,link_evidence,manifest,identity,*,plugin_file,observer,permissions,discovery_persistence=None):
        sdk,host,binary=identity
        with Path(plugin_file).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=binary:raise ValueError("native plugin file identity mismatch")
        installed=link_evidence.get("owner_reviews",[])
        if (link_evidence.get("owner_policy_verified") is not True or
            link_evidence.get("owner_policy_sha256")!=policy_digest(sdk,installed) or
            not installed or scene.closed or scene.transaction is not None):
            raise ValueError("verified compiled discovery owner required")
        by_id={r["id"]:r for r in installed}
        if len(by_id)!=len(installed):raise ValueError("duplicate compiled owner policy")
        selected=manifest["reviews"]
        for review in selected:
            row=by_id.get(review["id"])
            fields=(*FIELDS,"readback_id") if row is not None and row.get("guard")=="value_write" else FIELDS
            if row is None or review!={key:row[key] for key in fields}:
                raise ValueError("host review differs from compiled owner policy")
        available={r["id"]:r for r in plan(archive)[0]}
        bindings=[(describe_mutation if "readback_id" in r else describe)(available[r["id"]]) for r in selected]
        if discovery_persistence is not None:
            if discovery_persistence.identity!=tuple(identity) or discovery_persistence.marker!=link_evidence["owner_policy_sha256"]:
                raise ValueError("discovery persistence identity mismatch")
            prior=getattr(scene,"discovery_journal",None)
            if prior is not None and prior.policy.digest!=discovery_persistence.digest:
                raise ValueError("discovery persistence policy changed")
            if prior is None:scene.discovery_journal=discovery_persistence.journal()
        self.scene=scene;self.owner=get_ident();self.closed=False
        self.namespace=scene.nonce
        def guard(kind,resource,signature,args):
            if (self.closed or scene.closed or scene.transaction is not None or
                scene.seq!=self.backend.sequence):return False
            ident=int(resource.split(":")[1])
            row=scene.expected.get(ident)
            if row is None:return False
            obj=scene.find_object(ident)
            if obj is None:return False
            if kind=="PointObject" and row["kind"] not in (7,8):return False
            if kind=="PolygonObject" and row["kind"]!=7:return False
            if kind not in ("BaseObject","PointObject","PolygonObject"):return False
            rule=by_id[signature]["guard"]
            if rule=="value_write":
                return len(args)==1 and obj.GetDown() is None and not obj.GetTags() and not obj.GetCTracks()
            if rule=="none":return not args
            if rule=="bounded_values":return True # admission and native owner enforce exact typed bounds
            if len(args)!=1 or type(args[0]) is not int or args[0]<0:return False
            if rule=="point_index":return args[0]<obj.GetPointCount()
            if rule=="polygon_index":return args[0]<obj.GetPolygonCount()
            return False
        self.backend=WireReadBackend(self.namespace,bindings,guard,scene._exchange_discovery,start_sequence=scene.seq)
        self.inventory,routes,handlers=compile_admission(archive,object_evidence,link_evidence,manifest,identity,
            namespace=self.namespace,backend=self.backend,observer=observer)
        permitted=frozenset(permissions)
        allowed={"effect:"+r["effect"] for r in self.inventory["capabilities"]}|{"capability:"+r["id"] for r in self.inventory["capabilities"]}|{"effect:read"}
        if not permitted<=allowed:raise ValueError("unknown discovery permission")
        self.dispatcher=Dispatcher(Linker(self.inventory,routes,acceptance_mode=True),handlers)
        self.context=Context(sdk,host,binary,self.namespace,SCOPE,permitted,True)
        self.dispatcher.open_session(self.namespace,lambda:self.context)
        self.counter=0
        self.rows={r["id"]:r for r in self.inventory["capabilities"] if
            self.dispatcher.linker.resolve(r["id"],self.context,r["effect"]).status=="resolved"}
    def prepare(self,signature,arguments):
        """Owner-thread, side-effect-free validation for MCP batch preflight."""
        if get_ident()!=self.owner or self.closed or self.scene.closed:raise RuntimeError("discovery session unavailable")
        if type(signature) is not str or signature not in self.rows or type(arguments) is not dict:
            raise ValueError("unknown or unauthorized discovery signature")
        decision=self.dispatcher.linker.resolve(signature,self.context,self.rows[signature]["effect"])
        if decision.status!="resolved" or not self.dispatcher.handlers[decision.route_id].validate(arguments):
            raise ValueError("discovery arguments rejected")
        return signature,arguments
    def reserve(self,count):
        from host.cinema4d.rpc_lab import SCENE_MAX
        if type(count) is not int or not 1<=count<=8 or self.scene.seq+count+1>SCENE_MAX:
            raise ValueError("discovery scene request budget")
        if self.counter+count>self.dispatcher.session_budget:
            raise ValueError("discovery dispatcher request budget")
    def invoke(self,signature,receiver_id,arguments):
        if get_ident()!=self.owner or self.closed or self.scene.closed:raise RuntimeError("discovery session unavailable")
        self.reserve(1)
        self.counter+=1
        row=next((r for r in self.inventory["capabilities"] if r["id"]==signature),None)
        request={"id":"native-"+str(self.counter),"capability":signature,"effect":row["effect"] if row else "read",
                 "arguments":{"receiver_id":receiver_id,"arguments":arguments}}
        future=self.dispatcher.submit(self.namespace,json.dumps(request,allow_nan=False).encode("utf-8"))
        self.dispatcher.pump(1)
        result=future.result()
        if result["status"]=="state_uncertain":self.scene.closed=True
        if row is not None and row["effect"]=="write" and result["status"]=="verified":
            journal=getattr(self.scene,"discovery_journal",None)
            if journal is None:self.scene.discovery_writes_uncheckpointed=True
            else:
                try:journal.record(self.scene.doc,signature,int(receiver_id.split(":")[1]),result["result"]["value"])
                except Exception:
                    self.scene.closed=True
                    return {"id":request["id"],"status":"state_uncertain"}
        elif result["status"]=="verified":
            journal=getattr(self.scene,"discovery_journal",None)
            if journal is not None:
                try:journal.verify(self.scene.doc)
                except Exception:
                    self.scene.closed=True
                    return {"id":request["id"],"status":"state_uncertain"}
        return result
    def close(self):
        if get_ident()!=self.owner:raise RuntimeError("wrong discovery owner")
        if self.closed:return
        self.dispatcher.close_session(self.namespace)
        self.closed=True
