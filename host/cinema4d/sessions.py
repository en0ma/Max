"""Trusted owner-thread session lifecycle for managed Cinema 4D checkpoints.

The socket acceptance harness is unchanged. An embedding must authenticate
callers and bind them to returned session IDs; these IDs are not bearer tokens.
No client-supplied paths, native pointers, or permission flags are accepted.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
from threading import get_ident
from capability_registry.scene_evidence import contract_digest
from host.cinema4d import rpc_lab as rpc

ID=re.compile(r"[0-9a-f]{32}")
def canonical(value):
    return json.loads(json.dumps(value,sort_keys=True,allow_nan=False))
def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def restore_expected(checkpoint):
    expected={int(k):dict(v) for k,v in checkpoint["expected"].items()}
    for row in expected.values():
        for key in ("position","dimensions","rotation_mrad","scale_permille"):
            if row.get(key) is not None: row[key]=tuple(row[key])
        for key in ("points","faces"):
            if key in row: row[key]=[tuple(x) for x in row[key]]
        if "keys" in row: row["keys"]={int(k):v for k,v in row["keys"].items()}
    return expected,{int(k):tuple(v) for k,v in checkpoint["materials"].items()}

class Checkpoints:
    """Immutable files in a trusted local workspace, not a remote file API."""
    def __init__(self,root,identity):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.identity=list(identity)
    def paths(self,key):
        if not isinstance(key,str) or not ID.fullmatch(key): raise ValueError("invalid checkpoint ID")
        return tuple(self.root/(key+suffix) for suffix in (".c4d",".json",".png",".checkpoint.json"))
    def publish(self,key,scene):
        path,_,_,manifest=self.paths(key)
        if not scene.closed or scene.transaction is not None or not path.is_file() or manifest.exists():
            raise ValueError("checkpoint requires successful closed scene")
        data={"schema":1,"identity":self.identity,"contract":contract_digest(),"sequence":scene.seq,
              "sha256":digest(path),"expected":canonical(scene.expected),"materials":canonical(scene.materials),
              "state":canonical(scene.edit_state())}
        if getattr(scene,"discovery_writes_uncheckpointed",False):raise ValueError("unverified discovery writes")
        journal=getattr(scene,"discovery_journal",None)
        if journal is not None and journal.entries:
            if not getattr(scene,"discovery_save_verified",False):raise ValueError("discovery save not verified")
            journal.verify(scene.doc)
            data["discovery"]=journal.snapshot()
        provenance=getattr(scene,"import_provenance",None)
        if provenance is not None: data["import_provenance"]=canonical(provenance)
        # Atomic publication only after verified scene save/reopen.
        tmp=manifest.with_suffix(".tmp")
        try:
            with tmp.open("x",encoding="utf-8") as f:
                json.dump(data,f,sort_keys=True,allow_nan=False); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,manifest)
        finally:
            if tmp.exists(): tmp.unlink()
        return key
    def load(self,key):
        path,_,_,manifest=self.paths(key)
        if path.is_symlink() or manifest.is_symlink(): raise ValueError("checkpoint symlink")
        with manifest.open("rb") as f: raw=f.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError("checkpoint too large")
        data=json.loads(raw)
        if (data.get("schema")!=1 or data.get("identity")!=self.identity or
            data.get("contract")!=contract_digest() or data.get("sha256")!=digest(path) or
            type(data.get("sequence")) is not int or not 1<=data["sequence"]<rpc.SCENE_MAX-1):
            raise ValueError("checkpoint identity or integrity mismatch")
        objects,materials=restore_expected(data)
        ids=set(objects)|set(materials)
        if set(objects)&set(materials) or any(not 1<=i<data["sequence"] for i in ids):
            raise ValueError("invalid checkpoint resource identities")
        data["path"]=path
        return data

class SceneSessions:
    def __init__(self,workspace,manifest,identity,plugin_id,*,capacity=8,scene_type=None):
        if type(capacity) is not int or not 1<=capacity<=8: raise ValueError("session capacity")
        if scene_type is None:
            from host.cinema4d.persistent_scene import LiveScene
            scene_type=LiveScene
        self.owner=get_ident(); self.store=Checkpoints(workspace,identity)
        self.manifest=manifest; self.identity=identity; self.plugin_id=plugin_id
        self.capacity=capacity; self.scene_type=scene_type; self.sessions={}
        self.bound=set()
        self.external_editors={}
        self.external_owners={}
        self.discovery_sessions={}
    def _check(self):
        if get_ident()!=self.owner: raise RuntimeError("wrong owner thread")
    def open(self,checkpoint=None,*,discovery_persistence=None):
        self._check()
        if len(self.sessions)+len(self.external_editors)>=self.capacity: raise ValueError("session capacity exhausted")
        from host.cinema4d.scene_owner import SceneOwner
        key=secrets.token_hex(16)
        scene_path,receipt_path,preview_path,_=self.store.paths(key)
        kwargs=dict(scene_path=scene_path,receipt_path=receipt_path,preview_path=preview_path)
        if discovery_persistence is not None:
            if discovery_persistence.identity!=tuple(self.identity):raise ValueError("discovery persistence identity mismatch")
            if checkpoint is None:raise ValueError("install discovery persistence when binding a new scene")
            kwargs["discovery_persistence"]=discovery_persistence
        data=self.store.load(checkpoint) if checkpoint is not None else None
        if data is not None and "discovery" in data and discovery_persistence is None:
            raise ValueError("discovery checkpoint requires local persistence policy")
        scene=(self.scene_type(key,self.plugin_id,**kwargs) if data is None else
               self.scene_type.resume(key,self.plugin_id,data,**kwargs))
        owner=SceneOwner(scene.execute,self.manifest,self.identity,start_sequence=scene.seq)
        self.sessions[key]=(scene,owner)
        return key
    def open_external_editor(self,path,*,rules=None,node_rules=None,assets=None,resource_rules=None,description_read_types=(),native_reader_policy=(),native_writer_policy=(),native_call_policy=()):
        self._check()
        if len(self.sessions)+len(self.external_editors)>=self.capacity: raise ValueError("session capacity exhausted")
        import c4d
        from host.cinema4d.external_editor import ExternalEditor
        editor=ExternalEditor.open(c4d,path,self.store.root,rules=rules,node_rules=node_rules,assets=assets,resource_rules=resource_rules,description_read_types=description_read_types,native_reader_policy=native_reader_policy,native_writer_policy=native_writer_policy,native_call_policy=native_call_policy)
        from host.cinema4d.external_owner import ExternalOwner
        self.external_owners[editor.namespace]=ExternalOwner(editor,self.identity)
        self.external_editors[editor.namespace]=editor
        return editor.namespace
    def new_external_editor(self,*,fps=24,rules=None,node_rules=None,assets=None,resource_rules=None,description_read_types=(),native_reader_policy=(),native_writer_policy=(),native_call_policy=()):
        self._check()
        if len(self.sessions)+len(self.external_editors)>=self.capacity: raise ValueError("session capacity exhausted")
        import c4d
        from host.cinema4d.external_editor import ExternalEditor
        from host.cinema4d.external_owner import ExternalOwner
        from host.cinema4d.agent_jobs import primitive_factories
        local_rules=primitive_factories(c4d) if resource_rules is None else resource_rules
        editor=ExternalEditor.new(c4d,self.store.root,fps=fps,rules=rules,node_rules=node_rules,assets=assets,resource_rules=local_rules,description_read_types=description_read_types,native_reader_policy=native_reader_policy,native_writer_policy=native_writer_policy,native_call_policy=native_call_policy)
        self.external_owners[editor.namespace]=ExternalOwner(editor,self.identity)
        self.external_editors[editor.namespace]=editor
        return editor.namespace
    def external_editor(self,key):
        self._check()
        return self.external_editors[key]
    def close_external_editor(self,key):
        self._check()
        self.external_editors[key].close()
        self.external_owners.pop(key).close()
        del self.external_editors[key]
        self.bound.discard(key)
    def agent_jobs(self,*,policy_revision,editor_options=None,permissions=None,principal="local"):
        """Trusted job service using immutable external document checkpoints."""
        self._check()
        import c4d
        from host.cinema4d.agent_jobs import ExternalCheckpoints,AgentJobs
        checkpoints=ExternalCheckpoints(c4d,self.store.root/"agent-checkpoints",self.identity,
            policy_revision=policy_revision,editor_options=editor_options)
        return AgentJobs(checkpoints,permissions=permissions,principal=principal)
    def bind_job_mcp(self,key,server,*,policy_revision,principal,permissions):
        """Trusted embedding must authenticate and bind principal before use."""
        self._check()
        if key not in self.external_editors:raise ValueError("external document required")
        editor=self.external_editors[key]
        options={"rules":editor.rules,"node_rules":editor.node_rules,
                 "resource_rules":editor.resource_rules,"description_read_types":editor.description_read_types,"native_reader_policy":editor.native_reader_policy,"native_writer_policy":editor.native_writer_policy,"native_call_policy":editor.native_call_policy,
                 "assets":{token:path for token,(path,_) in editor.assets.items()}}
        service=self.agent_jobs(policy_revision=policy_revision,editor_options=options,
                                permissions=permissions,principal=principal)
        from host.cinema4d.job_control import JobControl,register
        control=JobControl(service,editor)
        register(server,control)
        return control
    def inspect_external(self,path):
        self._check()
        import c4d
        from host.cinema4d.external_document import inspect_external
        return inspect_external(c4d,path)
    def import_external(self,path):
        self._check()
        if len(self.sessions)+len(self.external_editors)>=self.capacity: raise ValueError("session capacity exhausted")
        from host.cinema4d.scene_owner import SceneOwner
        key=secrets.token_hex(16)
        scene_path,receipt_path,preview_path,_=self.store.paths(key)
        scene=self.scene_type.import_external(key,self.plugin_id,path,scene_path=scene_path,
            receipt_path=receipt_path,preview_path=preview_path)
        owner=SceneOwner(scene.execute,self.manifest,self.identity,start_sequence=scene.seq)
        self.sessions[key]=(scene,owner)
        return key
    def describe(self,key):
        self._check()
        scene,owner=self.sessions[key]
        opaque=lambda i:key+":"+str(i) if i else ""
        return {"session_id":key,"sequence":scene.seq,"closed":owner.closed,
                "objects":[{"object_id":opaque(i),"parent_id":opaque(row["parent"]),
                            "kind":row["kind"],**({"original_name":scene.import_provenance["original_names"][str(i)]}
                               if getattr(scene,"import_provenance",None) and str(i) in scene.import_provenance["original_names"] else {})}
                           for i,row in sorted(scene.expected.items())],
                "materials":[key+":m"+str(i) for i in sorted(scene.materials)]}
    def execute(self,key,raw):
        self._check()
        if key in self.bound: raise ValueError("session bound to MCP")
        return self._execute(key,raw)
    def _execute(self,key,raw):
        scene,owner=self.sessions[key]
        return owner.execute(raw)
    def bind_mcp(self,key,server,*,discovery=None):
        """One local trusted MCP binding; use only on the document owner thread."""
        self._check()
        if key in self.bound: raise ValueError("session already bound")
        if key in self.external_editors:
            if discovery is not None:raise ValueError("managed discovery requires managed scene")
            from host.cinema4d.external_editor import register
            register(server,self.external_editors[key],self.external_owners[key])
            self.bound.add(key)
            return
        scene,owner=self.sessions[key]
        if owner.closed or scene.closed or scene.transaction is not None: raise ValueError("invalid binding context")
        if discovery is not None and (discovery.scene is not scene or discovery.closed or discovery.namespace!=key):
            raise ValueError("invalid combined discovery context")
        from host.cinema4d.scene_mcp import register
        from threading import RLock
        manager=self
        class Transport:
            lock=RLock()
            def exchange(self,raw):
                manager._check()
                response=manager._execute(key,raw)
                if discovery is not None:
                    discovery.backend.sequence=scene.seq
                op=rpc.scene_validate(raw,scene.seq)
                status,result=rpc.scene_response(raw,response)
                image=None
                if op==36 and status==0:
                    from host.cinema4d.preview import read_png,png_bytes_receipt
                    image=read_png(scene.preview_path)
                    if png_bytes_receipt(image,result[0],result[1])!=scene.preview: raise RuntimeError("preview changed")
                return response,image
            def invoke_discovery(self,signature,args):
                manager._check()
                if discovery is None or scene.closed or scene.transaction is not None:
                    raise ValueError("discovery unavailable")
                before=scene.seq
                result=discovery.invoke(signature,args["receiver_id"],args["arguments"])
                if scene.closed or scene.seq!=before:
                    _,prior=manager.sessions[key]
                    prior.dispatcher.close_session(prior.session);prior.closed=True
                    if not scene.closed:
                        from host.cinema4d.scene_owner import SceneOwner
                        manager.sessions[key]=(scene,SceneOwner(scene.execute,manager.manifest,manager.identity,start_sequence=scene.seq))
                return result
            def close(self):
                if discovery is not None:discovery.close()
        register(server,Transport(),self.manifest,start_sequence=scene.seq,namespace=key,discovery=discovery)
        self.bound.add(key)
    def bind_combined_mcp(self,key,server,archive,object_evidence,link_evidence,manifest,*,plugin_file,observer,permissions,discovery_persistence=None):
        """One generic MCP catalog over the managed and installed discovery routes."""
        self._check()
        if key in self.bound:raise ValueError("session already bound")
        scene,owner=self.sessions[key]
        if scene.closed or owner.closed or scene.transaction is not None:raise ValueError("invalid discovery binding context")
        from host.cinema4d.discovery_session import DiscoverySession
        discovery=DiscoverySession(scene,archive,object_evidence,link_evidence,manifest,self.identity,
            plugin_file=plugin_file,observer=observer,permissions=permissions,discovery_persistence=discovery_persistence)
        try:self.bind_mcp(key,server,discovery=discovery)
        except Exception:
            discovery.close()
            raise
        return discovery
    def bind_discovery_mcp(self,key,server,archive,object_evidence,link_evidence,manifest,*,plugin_file,observer,permissions,discovery_persistence=None):
        """Trusted local configuration; exclusive binding to one managed scene."""
        self._check()
        if key in self.bound:raise ValueError("session already bound")
        scene,owner=self.sessions[key]
        if scene.closed or owner.closed or scene.transaction is not None:
            raise ValueError("invalid discovery binding context")
        from host.cinema4d.discovery_session import DiscoverySession
        from host.cinema4d.discovery_mcp import register
        session=DiscoverySession(scene,archive,object_evidence,link_evidence,manifest,self.identity,
            plugin_file=plugin_file,observer=observer,permissions=permissions,discovery_persistence=discovery_persistence)
        try:register(server,session)
        except Exception:
            session.close()
            raise
        self.discovery_sessions[key]=session
        self.bound.add(key)
        return session
    def close_discovery_mcp(self,key):
        """Release exclusive discovery binding or discard an uncertain document.

        A healthy scene can continue with the compatibility owner at its
        current sequence; it no longer qualifies for fresh acceptance evidence.
        """
        self._check()
        scene,owner=self.sessions[key]
        session=self.discovery_sessions[key]
        session.close()
        owner.dispatcher.close_session(owner.session)
        owner.closed=True
        if scene.closed or getattr(scene,"discovery_writes_uncheckpointed",False):
            scene.c4d.documents.KillDocument(scene.doc)
            del self.sessions[key]
        else:
            from host.cinema4d.scene_owner import SceneOwner
            self.sessions[key]=(scene,SceneOwner(scene.execute,self.manifest,self.identity,start_sequence=scene.seq))
        del self.discovery_sessions[key]
        self.bound.discard(key)
    def checkpoint(self,key):
        self._check()
        scene,owner=self.sessions[key]
        if scene.transaction is not None or owner.closed or getattr(scene,"discovery_writes_uncheckpointed",False):
            raise ValueError("scene not checkpointable")
        self.execute(key,rpc.scene_request(scene.seq+1,10))
        return self.store.publish(key,scene)
    def publish_closed(self,key):
        """Publish a checkpoint after the MCP save operation has closed it."""
        self._check()
        scene,owner=self.sessions[key]
        if not owner.closed: raise ValueError("session not closed")
        return self.store.publish(key,scene)
    def retire(self,key):
        self._check()
        scene,owner=self.sessions[key]
        if key in self.discovery_sessions:raise ValueError("close discovery binding first")
        if not scene.closed or scene.transaction is not None: raise ValueError("scene must be saved before retirement")
        scene.c4d.documents.KillDocument(scene.doc)
        del self.sessions[key]
        self.bound.discard(key)

def verify_managed_sessions(workspace,manifest,identity,plugin_id):
    """Independent licensed conformance, separate from the 182-call fixture."""
    sessions=SceneSessions(workspace,manifest,identity,plugin_id)
    a,b=sessions.open(),sessions.open()
    def invoke(key,op,*args):
        seq=sessions.describe(key)["sequence"]+1
        raw=rpc.scene_request(seq,op,*args)
        status,result=rpc.scene_response(raw,sessions.execute(key,raw))
        if status: raise RuntimeError("managed session operation rejected")
        return result
    if invoke(a,4,2)!=(1,2,0) or invoke(b,4,3)!=(1,3,0):
        raise RuntimeError("independent allocation failed")
    invoke(a,33)
    invoke(a,5,1,10010,10020,10030)
    if invoke(b,6,1)!=(10000,10000,10000): raise RuntimeError("cross-session mutation")
    invoke(a,35)
    if invoke(a,6,1)!=(10000,10000,10000): raise RuntimeError("session undo failed")
    invoke(a,5,1,10011,10022,10033)
    checkpoint=sessions.checkpoint(a)
    before=sessions.describe(a)["sequence"]
    sessions.retire(a)
    resumed=sessions.open(checkpoint)
    if resumed==a or sessions.describe(resumed)["sequence"]!=before:
        raise RuntimeError("resumption sequence failed")
    if invoke(resumed,6,1)!=(10011,10022,10033): raise RuntimeError("resumed transform mismatch")
    next_id=sessions.describe(resumed)["sequence"]+1
    if invoke(resumed,4,2)!=(next_id,2,0): raise RuntimeError("resumed allocation identity mismatch")
    if invoke(b,9,1)!=(1,3,0): raise RuntimeError("other scene changed")
    for key in (resumed,b):
        sessions.checkpoint(key)
        sessions.retire(key)
    # Real external file, not a previously managed checkpoint.
    import c4d
    source=Path(workspace)/"external-source.c4d"
    doc=c4d.documents.BaseDocument()
    doc.SetFps(24)
    obj=c4d.BaseObject(c4d.Ocube)
    if obj is None: raise RuntimeError("external fixture allocation failed")
    obj.SetName("Original cube")
    obj.SetRelPos(c4d.Vector(11,22,33))
    doc.InsertObject(obj)
    if not c4d.documents.SaveDocument(doc,str(source),c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("external fixture save failed")
    sha=digest(source)
    inspection=sessions.inspect_external(source)
    if inspection["source_sha256"]!=sha or inspection["objects"][0]["name"]!="Original cube":
        raise RuntimeError("external inspection mismatch")
    imported=sessions.import_external(source)
    info=sessions.describe(imported)
    if info["objects"][0]["original_name"]!="Original cube" or invoke(imported,6,1)!=(10011,10022,10033):
        raise RuntimeError("external import mismatch")
    invoke(imported,5,1,10044,10055,10066)
    sessions.checkpoint(imported)
    sessions.retire(imported)
    if digest(source)!=sha: raise RuntimeError("external source changed")
    from host.cinema4d.session_broker import verify_network_sessions
    network=verify_network_sessions(sessions)
    from host.cinema4d.external_editor import verify_external_editor
    external_editor=verify_external_editor(c4d,workspace)
    from host.cinema4d.agent_jobs import verify_agent_jobs,verify_procedural_jobs,verify_joint_jobs,verify_mograph_jobs
    agent_jobs=verify_agent_jobs(c4d,workspace,identity,render_previews=True)
    procedural_jobs=verify_procedural_jobs(c4d,workspace,identity)
    joint_jobs=verify_joint_jobs(c4d,workspace,identity)
    mograph_jobs=verify_mograph_jobs(c4d,workspace,identity)
    return {"verified":True,"interleaved_documents":2,"resumed":True,"monotonic_identity":True,
            "undo_isolated":True,"external_import":True,"external_source_preserved":True,"network":network,
            "external_editor":external_editor,"agent_jobs":agent_jobs,"procedural_jobs":procedural_jobs,"joint_jobs":joint_jobs,"mograph_jobs":mograph_jobs}
