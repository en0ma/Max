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
        # Explicit protocol fixture/embedding only. Live SDK ownership
        # belongs to the external native process, never to this manager.
        if scene_type is None:raise ValueError("explicit protocol scene adapter required")
        self.owner=get_ident(); self.store=Checkpoints(workspace,identity)
        self.manifest=manifest; self.identity=identity; self.plugin_id=plugin_id
        self.capacity=capacity; self.scene_type=scene_type; self.sessions={}
        self.bound=set()
        self.discovery_sessions={}
    def _check(self):
        if get_ident()!=self.owner: raise RuntimeError("wrong owner thread")
    def open(self,checkpoint=None,*,discovery_persistence=None):
        self._check()
        if len(self.sessions)>=self.capacity: raise ValueError("session capacity exhausted")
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
            scene.release()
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
        scene.release()
        del self.sessions[key]
        self.bound.discard(key)

