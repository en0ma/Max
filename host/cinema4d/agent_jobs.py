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
from host.cinema4d.external_editor import ExternalEditor,observed_state,topology,close,validate_value
from host.cinema4d.external_owner import ExternalOwner

TOKEN=re.compile(r"^[a-f0-9]{32}$")
MAX_JOURNAL=16*1024*1024
MAX_JOB_RESULTS=8*1024*1024
MAX_CHECKPOINT_COUNT=4096
MAX_CHECKPOINT_BYTES=8*1024**3
FORBIDDEN={"begin_edit_transaction","commit_edit_transaction","rollback_edit_transaction",
           "save_scene","package_scene","render_multipass"}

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
        from capability_registry.external_catalog import contracts
        import copy
        self.options["native_reader_policy"]=copy.deepcopy(self.options.get("native_reader_policy",()))
        self.options["native_writer_policy"]=copy.deepcopy(self.options.get("native_writer_policy",()))
        self.options["native_call_policy"]=copy.deepcopy(self.options.get("native_call_policy",()))
        inventory=catalog(external=contracts(self.options["native_reader_policy"],self.options["native_writer_policy"],self.options["native_call_policy"]))
        self.contract=fingerprint(inventory)
        self.rows={r["id"]:r for r in select(inventory,"external")}
    def usage(self):
        """Count only owned-format checkpoint artifacts in the trusted root.

        Orphans count against the quota until a trusted operator removes
        them. No automatic deletion of a possibly referenced checkpoint.
        """
        count=total=0
        for path in self.root.iterdir():
            if path.suffix not in (".c4d",".json") or not TOKEN.fullmatch(path.stem):continue
            if path.is_symlink() or not path.is_file():raise ValueError("invalid checkpoint artifact")
            count+=path.suffix==".c4d";total+=path.stat().st_size
        return count,total
    def save(self,editor):
        if fingerprint(catalog(external=list(editor.rows.values())))!=self.contract:
            raise ValueError("checkpoint native contract mismatch")
        editor.check()
        if editor.transaction is not None or editor.uncertain:raise ValueError("uncommitted or uncertain checkpoint")
        # A source-backed checkpoint must retain the trusted source path.
        # Otherwise a resumed job can silently stop checking source integrity.
        source_path=editor.source_path
        if (source_path is None)!=(editor.source_hash is None):
            raise ValueError("checkpoint source provenance missing")
        if source_path is not None:
            source_path=Path(source_path).resolve(strict=True)
            if digest(source_path)!=editor.source_hash:raise ValueError("original source changed")
        count,used=self.usage()
        if count>=MAX_CHECKPOINT_COUNT or used>=MAX_CHECKPOINT_BYTES:raise ValueError("checkpoint storage quota")
        key=secrets.token_hex(16);path=self.root/(key+".c4d");manifest=self.root/(key+".json")
        if path.exists() or path.is_symlink() or manifest.exists() or manifest.is_symlink():
            raise ValueError("checkpoint identity collision")
        try:
            editor._save_verified(path)
            data={"schema":2,"identity":self.identity,"policy":self.policy,"contract":self.contract,
                  "sha256":digest(path),"namespace":editor.namespace,"order":editor.object_order,
                  "next_id":editor.next_object_id,"material_order":editor.material_order,
                  "next_material_id":editor.next_material_id,"state_sha256":fingerprint(observed_state(editor.doc,self.c4d)),
                  "property_policy_sha256":fingerprint({"rules":editor.rules,"read_types":sorted(editor.description_read_types)}),
                  "edits":list(editor.edited.values()),"source_sha256":editor.source_hash,
                  "source_path":str(source_path) if source_path is not None else None}
            if used+path.stat().st_size+len(encoded(data))>MAX_CHECKPOINT_BYTES:
                raise ValueError("checkpoint storage quota")
            atomic_json(manifest,data)
        except Exception:
            # Never remove a possibly published manifest or referenced scene.
            # An unpublished file belongs solely to this attempted save.
            if not manifest.exists() and not manifest.is_symlink() and path.exists():path.unlink()
            raise
        return key
    def restore(self,key,*,source_path=None):
        key=local_id(key); data=read_json(self.root/(key+".json"));path=self.root/(key+".c4d")
        if (data.get("schema") not in (1,2) or data.get("identity")!=self.identity or data.get("policy")!=self.policy or
            data.get("contract")!=self.contract or path.is_symlink() or digest(path)!=data.get("sha256")):
            raise ValueError("checkpoint identity or integrity mismatch")
        # Schema 1 did not retain a path: require an explicit trusted path
        # for legacy source-backed checkpoints. Never guess a source.
        source_hash=data["source_sha256"]
        pinned=data.get("source_path")
        if source_hash is None:
            if source_path is not None or pinned is not None:
                raise ValueError("blank checkpoint has no original source")
            source_path=None
        else:
            if data["schema"]==2:
                if type(pinned) is not str or not Path(pinned).is_absolute():
                    raise ValueError("checkpoint source provenance missing")
                if source_path is not None and Path(source_path).resolve()!=Path(pinned):
                    raise ValueError("checkpoint source path mismatch")
                source_path=Path(pinned)
            elif source_path is None:
                raise ValueError("legacy checkpoint requires original source path")
            try:
                source_path=Path(source_path)
                if source_path.is_symlink() or digest(source_path)!=source_hash:
                    raise ValueError("original source changed")
                source_path=source_path.resolve(strict=True)
            except OSError as exc:
                raise ValueError("original source unavailable") from exc
        doc,_=load_external(self.c4d,path)
        editor=ExternalEditor(self.c4d,doc,self.root,source_hash,source_path=source_path,**self.options)
        if data.get("property_policy_sha256")!=fingerprint({"rules":editor.rules,"read_types":sorted(editor.description_read_types)}):
            raise ValueError("checkpoint property policy mismatch")
        order=data["order"];next_id=data["next_id"]
        if (type(order) is not list or len(order)!=len(editor.object_order) or
            any(type(i) is not int or i<1 for i in order) or len(set(order))!=len(order) or
            type(next_id) is not int or next_id<=max(order,default=0)):
            raise ValueError("checkpoint resource identity mismatch")
        materials=data.get("material_order");next_material=data.get("next_material_id")
        if (type(materials) is not list or len(materials)!=len(editor.material_order) or
            any(type(i) is not int or i<1 for i in materials) or len(set(materials))!=len(materials) or
            type(next_material) is not int or next_material<=max(materials,default=0)):
            raise ValueError("checkpoint material identity mismatch")
        editor.namespace=local_id(data["namespace"]);editor.object_order=order;editor.next_object_id=next_id
        editor.material_order=materials;editor.next_material_id=next_material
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

def preflight_value(value,schema,prior_ids):
    if type(value) is dict and "$result" in value:
        path=value["$result"]
        if (set(value)!={"$result"} or type(path) is not list or not 2<=len(path)<=12 or
            type(path[0]) is not str or path[0] not in prior_ids or
            any(type(p) not in (str,int) or (type(p) is int and p<0) for p in path[1:])):
            raise ValueError("invalid or forward result reference")
        return
    if "anyOf" in schema:
        for sub in schema["anyOf"]:
            try:preflight_value(value,sub,prior_ids);return
            except ValueError:pass
        raise ValueError("invalid parameter value")
    if schema["type"]=="array":
        if type(value) is not list or not schema["minItems"]<=len(value)<=schema["maxItems"]:
            raise ValueError("invalid array")
        for item in value:preflight_value(item,schema["items"],prior_ids)
        return
    validate_value(value,schema)


class AgentJobs:
    """Single owner process per trusted workspace. Never share writers."""
    def __init__(self,checkpoints,*,permissions=None,principal="local"):
        self.owner=get_ident();self.checkpoints=checkpoints
        if type(principal) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",principal):
            raise ValueError("invalid trusted job principal")
        self.principal=principal
        self.rows=dict(checkpoints.rows)
        permitted=frozenset({"capability:"+r["id"] for r in self.rows.values()}|{"effect:"+r["effect"] for r in self.rows.values()})
        self.permissions=permitted if permissions is None else frozenset(permissions)&permitted
        self.permission_sha256=fingerprint(sorted(self.permissions))
        self.root=checkpoints.root/"jobs";self.root.mkdir(exist_ok=True)
        self.active=set()
    def check(self):
        if get_ident()!=self.owner:raise RuntimeError("job owner thread required")
    def path(self,key):return self.root/(local_id(key)+".json")
    def load(self,key):
        self.check();data=read_json(self.path(key))
        if (data["id"]!=key or data["identity"]!=self.checkpoints.identity or
            data["contract"]!=self.checkpoints.contract or data["policy"]!=self.checkpoints.policy or
            data.get("principal")!=self.principal or data.get("permission_sha256")!=self.permission_sha256):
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
                # Check the complete static argument shape and every
                # literal before checkpointing. Only values depending on
                # earlier results are deferred to the real owner dispatcher.
                if not {"capability:"+row["id"],"effect:"+row["effect"]}<=self.permissions:
                    raise ValueError("job capability not permitted")
                fields=row["input_schema"]["properties"]
                if set(call["arguments"])!=set(fields):raise ValueError("invalid argument fields")
                for field,schema in fields.items():
                    preflight_value(call["arguments"][field],schema,ids)
                ids.add(ident)
            names={self.rows[c["capability_id"]]["name"] for c in stage}
            if any(self.rows[c["capability_id"]]["effect"]=="write" for c in stage):
                transaction_ids={r["id"] for r in self.rows.values() if r["name"] in (
                    "begin_edit_transaction","commit_edit_transaction","rollback_edit_transaction")}
                if not {"capability:"+ident for ident in transaction_ids}<=self.permissions:
                    raise ValueError("job transaction not permitted")
            if names & {"evaluate_geometry","sample_evaluated_geometry","sample_sequential_geometry","sample_joint_pose","observe_mograph_clones","render_frames"} and any(self.rows[c["capability_id"]]["effect"]=="write" for c in stage):
                raise ValueError("evaluation requires a read-only stage")
        if len(encoded(stages))>MAX_JOURNAL//2: raise ValueError("plan size limit")
        key=secrets.token_hex(16)
        data={"id":key,"identity":self.checkpoints.identity,"contract":self.checkpoints.contract,
              "policy":self.checkpoints.policy,"principal":self.principal,"permission_sha256":self.permission_sha256,
              "stages":canonical(stages),"plan_sha256":fingerprint(stages),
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
            if len(encoded(results))>MAX_JOB_RESULTS:raise ValueError("job result budget")
            writes=any(self.rows[c["capability_id"]]["effect"]=="write" for c in stage)
            if writes: owner.invoke(editor.by_name["begin_edit_transaction"],{})
            for call in stage:
                args=resolve(call["arguments"],results)
                render=self.rows[call["capability_id"]]["name"]=="render_frames"
                if render:
                    from host.cinema4d.job_artifacts import preflight,verify_result
                    preflight(self.checkpoints.root,args)
                result=owner.invoke(call["capability_id"],args)
                if render:verify_result(self.checkpoints.root,args,result)
                results[call["id"]]=result
                if len(encoded(results))>MAX_JOB_RESULTS:raise ValueError("job result budget")
            # Check the prospective journal before committing and saving;
            # the new checkpoint key has the same fixed length as the old.
            published={**data,"results":results,"cursor":data["cursor"]+1}
            published["status"]="completed" if published["cursor"]==len(data["stages"]) else "ready"
            if len(encoded(published))>MAX_JOURNAL:raise ValueError("journal size")
            if writes: owner.invoke(editor.by_name["commit_edit_transaction"],{})
            checkpoint=self.checkpoints.save(editor) if writes else data["checkpoint"]
            published["checkpoint"]=checkpoint
            data=published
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
            try:
                if owner is not None:owner.close()
            finally:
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

def primitive_factories(c4d):
    """Reviewed acceptance-only allocations, using known SDK types.
    Not an arbitrary plugin registry-to-factory promotion.
    """
    out={}
    for name,symbol in (("null","Onull"),("cube","Ocube"),("sphere","Osphere"),("camera","Ocamera"),
                        ("light","Olight"),("extrude","Oextrude"),("bend","Obend"),("joint","Ojoint"),("cloner","Omgcloner"),
                        ("plain_effector","Omgplain"),("random_effector","Omgrandom")):
        kind=getattr(c4d,symbol,None)
        if type(kind) is not int:continue
        def verify(doc,obj,kind=kind):
            return obj.GetType()==kind and obj.GetDocument()==doc
        out[name]={"type":kind,"verify":verify}
    return out

def verify_agent_jobs(c4d,workspace,identity,*,editor_options=None,render_previews=False):
    """Licensed initial agent-interface workflow from a blank document."""
    root=Path(workspace)/"agent-job-conformance"
    rules=primitive_factories(c4d)
    options={**(editor_options or {}),"resource_rules":rules}
    checkpoints=ExternalCheckpoints(c4d,root,identity,policy_revision="primitive-benchmark-v2",
        editor_options=options)
    editor=ExternalEditor.new(c4d,root,**options)
    def call(ident,operation,**args):
        return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
    ref=lambda ident:{"$result":[ident,"object_id"]}
    material_ref=lambda ident:{"$result":[ident,"material_id"]}
    plan=[
        [call("root","create_reviewed_object",factory="null",parent_id="",name="Product assembly"),
         call("cube","create_reviewed_object",factory="cube",parent_id=ref("root"),name="Product body"),
         call("camera","create_reviewed_object",factory="camera",parent_id="",name="Product camera"),
         call("light","create_reviewed_object",factory="light",parent_id="",name="Studio light")],
        [call("pose","sdk.object.SetRelPos",receiver_id=ref("cube"),a0=[0,50,0]),
         call("base","create_polygon_mesh",name="Product base",parent_id=ref("root"),
              points=[[-100,0,-100],[-100,0,100],[100,0,100],[100,0,-100]],polygons=[[0,1,2,3]]),
         call("base_points","sdk.polygon.SetAllPoints",receiver_id=ref("base"),
              a0=[[-110,0,-110],[-110,0,110],[110,0,110],[110,0,-110]]),
         call("material","create_standard_material",name="Product finish",color=[.2,.4,.7]),
         call("assign","assign_standard_material",object_id=ref("cube"),material_id=material_ref("material")),
         call("assign_base","assign_standard_material",object_id=ref("base"),material_id=material_ref("material"))],
        [call("geometry","evaluate_geometry",object_id=ref("cube"),frame=0),
         call("samples","sample_evaluated_geometry",object_id=ref("cube"),frames=[0,12,24]),
         call("scene","search_scene",query="Product",offset=0,limit=16),
         call("base_geometry","get_mesh",object_id=ref("base")),
         call("native_points","sdk.point.GetAllPoints",receiver_id=ref("base")),
         call("native_faces","sdk.polygon.GetAllPolygons",receiver_id=ref("base")),
         call("native_pose","sdk.object.GetRelPos",receiver_id=ref("cube")),
         call("native_material_name","sdk.node.GetName",receiver_id=material_ref("material")),
         call("assigned","get_material_assignment",object_id=ref("cube")),
         call("assigned_base","get_material_assignment",object_id=ref("base")),
         call("finish","get_material_color",material_id=material_ref("material"))]
    ]
    if render_previews:
        plan[1].extend([
            call("camera_pose","set_transform",object_id=ref("camera"),position=[0,50,-650],rotation=[0,0,0],scale=[1,1,1]),
            call("light_pose","set_transform",object_id=ref("light"),position=[150,250,-300],rotation=[0,0,0],scale=[1,1,1])])
        plan.append([call("preview","render_frames",camera_id=ref("camera"),first=0,last=1,width=128,height=96)])
    service=AgentJobs(checkpoints);job=service.create(editor,plan)
    service.advance(job)
    # Simulate a new service instance, with only persisted checkpoint state.
    service=AgentJobs(checkpoints)
    for _ in range(len(plan)-1):service.advance(job)
    result=service.load(job)
    if result["status"]!="completed" or result["results"]["geometry"]["points"]<1 or result["results"]["scene"]["total"]!=4:
        raise RuntimeError("agent job benchmark readback mismatch")
    samples=result["results"]["samples"]["samples"]
    if [sample["frame"] for sample in samples]!=[0,12,24] or any(
        sample["points"]<1 or sample["geometry_sha256"]!=samples[0]["geometry_sha256"] or
        sample["source_global_matrix"]!=samples[0]["source_global_matrix"] for sample in samples):
        raise RuntimeError("static product frame sample mismatch")
    outputs=result["results"]
    material=outputs["material"]["material_id"]
    if (outputs["assigned"]!={"material_id":material} or outputs["assigned_base"]!={"material_id":material} or
        not close(outputs["finish"]["value"],[.2,.4,.7]) or outputs["base_geometry"]["polygons"]!=[[0,1,2,3]] or
        not close(outputs["native_points"]["value"],outputs["base_geometry"]["points"]) or
        outputs["native_faces"]["value"]!=outputs["base_geometry"]["polygons"] or
        not close(outputs["native_pose"]["value"],[0,50,0]) or outputs["native_material_name"]["value"]!="Product finish"):

        raise RuntimeError("product geometry or finish mismatch")
    resumed=checkpoints.restore(result["checkpoint"])
    info=resumed.describe()
    rows=info["objects"]
    if (len(rows)!=5 or len(info["materials"])!=1 or info["materials"][0]["material_id"]!=material or
        not all(any(r["object_id"]==outputs[key]["object_id"] for r in rows) for key in ("cube","base"))):
        raise RuntimeError("agent job checkpoint identity mismatch")
    evidence={"verified":True,"stages":len(plan),"objects":5,"evaluated_geometry":True,"resumed":True,
              "editable_mesh":True,"material_assignment":True,"direct_sdk_signatures_verified":True}
    if render_previews:
        from host.cinema4d.job_artifacts import published_preview
        evidence["preview_frames"]=[published_preview(service,job,"preview",frame)["receipt"] for frame in (0,1)]
    return evidence


def verify_procedural_jobs(c4d,workspace,identity,*,editor_options=None):
    """Build an editable extrusion and a configured light via capability IDs.

    The licensed run must observe actual generated polygons on a clone.
    Fixture callers can install a synthetic SDK for contract testing only.
    """
    root=Path(workspace)/"procedural-job-conformance"
    options={**(editor_options or {}),"resource_rules":primitive_factories(c4d)}
    checkpoints=ExternalCheckpoints(c4d,root,identity,policy_revision="procedural-profile-v1",editor_options=options)
    editor=ExternalEditor.new(c4d,root,**options)
    def call(ident,operation,**args):
        return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
    ref=lambda ident:{"$result":[ident,"object_id"]}
    profile=[[-30,-20,0],[30,-20,0],[30,20,0],[-30,20,0]]
    plan=[
        [call("extrude","create_reviewed_object",factory="extrude",parent_id="",name="Editable extrusion"),
         call("profile","create_linear_spline",name="Profile",parent_id=ref("extrude"),points=profile,closed=True),
         call("direction","set_parameter",object_id=ref("extrude"),parameter="extrude.direction",value=c4d.EXTRUDEOBJECT_DIRECTION_Z),
         call("depth","set_parameter",object_id=ref("extrude"),parameter="extrude.offset",value=40.0),
         call("light","create_reviewed_object",factory="light",parent_id="",name="Studio key"),
         call("light_color","set_parameter",object_id=ref("light"),parameter="light.color",value=[.8,.9,1.0]),
         call("light_power","set_parameter",object_id=ref("light"),parameter="light.intensity_permille",value=.75)],
        [call("profile_read","get_linear_spline",object_id=ref("profile")),
         call("geometry","evaluate_geometry",object_id=ref("extrude"),frame=0),
         call("offset_read","get_parameter",object_id=ref("extrude"),parameter="extrude.offset"),
         call("light_read","get_parameter",object_id=ref("light"),parameter="light.color"),
         call("properties","discover_parameters",object_id=ref("extrude")),
         call("methods","discover_sdk_methods",receiver_id=ref("profile"))],
        [call("new_depth","set_parameter",object_id=ref("extrude"),
              parameter={"$result":["properties","by_name","extrude.offset"]},value=80.0),
         call("profile_label","sdk.object.SetName",receiver_id=ref("profile"),a0="Editable profile")],
        [call("geometry_after","evaluate_geometry",object_id=ref("extrude"),frame=0),
         call("offset_after","get_parameter",object_id=ref("extrude"),parameter={"$result":["properties","by_name","extrude.offset"]}),
         call("profile_parent","sdk.object.GetUp",receiver_id=ref("profile")),
         call("profile_point","sdk.point.GetPoint",receiver_id=ref("profile"),a0=2)]
    ]
    service=AgentJobs(checkpoints);job=service.create(editor,plan)
    service.advance(job)
    service=AgentJobs(checkpoints)
    for _ in range(3):service.advance(job)
    result=service.load(job);out=result["results"]
    def generated(result):
        return [row for row in result["geometry"] if row["origin"]=="generator_cache" and row["polygons"]>0]
    before,after=generated(out["geometry"]),generated(out["geometry_after"])
    if (result["status"]!="completed" or not before or not after or before==after or
        not close(out["profile_read"]["points"],profile) or not out["profile_read"]["closed"] or
        not close(out["offset_read"]["value"],40.0) or not close(out["offset_after"]["value"],80.0) or
        not close(out["light_read"]["value"],[.8,.9,1.0]) or
        out["profile_parent"]["value"]!=out["extrude"]["object_id"] or not close(out["profile_point"]["value"],profile[2]) or
        out["profile_label"]!={"name":"Editable profile"} or
        out["methods"]["by_name"]["SetName"]!=editor.by_name["sdk.object.SetName"] or
        out["methods"]["by_name"]["GetPoint"]!=editor.by_name["sdk.point.GetPoint"]):
        raise RuntimeError("procedural job readback mismatch")
    restored=checkpoints.restore(result["checkpoint"])
    rows=restored.describe()["objects"]
    profile_row=next((row for row in rows if row["object_id"]==out["profile"]["object_id"]),None)
    if len(rows)!=3 or profile_row is None or profile_row["parent_id"]!=out["extrude"]["object_id"]:
        raise RuntimeError("procedural hierarchy mismatch")
    return {"verified":True,"stages":4,"editable_profile":True,"generated_geometry":True,
            "parameter_revision":True,"light_settings":True,"resumed":True}


def verify_joint_jobs(c4d,workspace,identity):
    """Licensed joint-chain animation and evaluated pose conformance."""
    root=Path(workspace)/"joint-job-conformance"
    options={"resource_rules":primitive_factories(c4d)}
    checkpoints=ExternalCheckpoints(c4d,root,identity,policy_revision="joint-pose-v1",editor_options=options)
    editor=ExternalEditor.new(c4d,root,**options)
    def call(ident,operation,**args):return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
    ref=lambda ident:{"$result":[ident,"object_id"]}
    plan=[
        [call("root","create_reviewed_object",factory="joint",parent_id="",name="Root joint"),
         call("mid","create_reviewed_object",factory="joint",parent_id=ref("root"),name="Mid joint"),
         call("tip","create_reviewed_object",factory="joint",parent_id=ref("mid"),name="Tip joint"),
         call("mid_pose","sdk.object.SetRelPos",receiver_id=ref("mid"),a0=[0,50,0]),
         call("tip_pose","sdk.object.SetRelPos",receiver_id=ref("tip"),a0=[0,50,0]),
         call("mesh","create_polygon_mesh",name="Weighted strip",parent_id="",
              points=[[-10,0,0],[10,0,0],[10,50,0],[-10,50,0]],polygons=[[0,1,2,3]]),
         call("weights","create_skin_weights",object_id=ref("mesh"),joint_ids=[ref("root"),ref("mid")],
              weights=[[1.,1.,0.,0.],[0.,0.,1.,1.]])],
        [call("start","upsert_vector_keyframe",object_id=ref("root"),channel="rotation",frame=0,value=[0,0,0],interpolation="linear"),
         call("end","upsert_vector_keyframe",object_id=ref("root"),channel="rotation",frame=24,value=[0,0,1.0],interpolation="linear")],
        [call("pose","sample_joint_pose",object_id=ref("root"),frames=[0,12,24]),
         call("weights_read","get_skin_weights",object_id=ref("mesh")),
         call("native_joint_parent","sdk.object.GetUp",receiver_id=ref("tip")),
         call("native_joint_position","sdk.object.GetRelPos",receiver_id=ref("tip"))]
    ]
    service=AgentJobs(checkpoints);job=service.create(editor,plan)
    service.advance(job);service=AgentJobs(checkpoints);service.advance(job);service.advance(job)
    result=service.load(job);out=result["results"];poses=out["pose"]
    tip=out["tip"]["object_id"];mid=out["mid"]["object_id"]
    samples=[next(j for j in sample["joints"] if j["object_id"]==tip) for sample in poses["samples"]]
    if (result["status"]!="completed" or poses["joint_count"]!=3 or any(j["parent_id"]!=mid for j in samples) or
        close(samples[0]["global_matrix"][:3],samples[-1]["global_matrix"][:3]) or
        out["native_joint_parent"]["value"]!=mid or not close(out["native_joint_position"]["value"],[0,50,0]) or
        out["weights_read"]["joint_ids"]!=[out["root"]["object_id"],mid] or
        not close(out["weights_read"]["weights"],[[1.,1.,0.,0.],[0.,0.,1.,1.]])):
        raise RuntimeError("joint pose conformance mismatch")
    return {"verified":True,"joints":3,"animated_pose":True,"resumed":True,"weight_maps_verified":True,"skin_deformation_verified":False}


def verify_mograph_jobs(c4d,workspace,identity,*,editor_options=None):
    """Licensed linear cloner count and transform observation benchmark."""
    root=Path(workspace)/"mograph-job-conformance"
    options={**(editor_options or {}),"resource_rules":primitive_factories(c4d)}
    checkpoints=ExternalCheckpoints(c4d,root,identity,policy_revision="linear-mograph-v1",editor_options=options)
    editor=ExternalEditor.new(c4d,root,**options)
    def call(ident,operation,**args):return {"id":ident,"capability_id":editor.by_name[operation],"arguments":args}
    ref=lambda ident:{"$result":[ident,"object_id"]}
    plan=[
        [call("cloner","create_reviewed_object",factory="cloner",parent_id="",name="Linear cloner"),
         call("cube","create_reviewed_object",factory="cube",parent_id=ref("cloner"),name="Source cube"),
         call("mode","set_parameter",object_id=ref("cloner"),parameter="mograph.mode",value=c4d.ID_MG_MOTIONGENERATOR_MODE_LINEAR),
         call("step","set_parameter",object_id=ref("cloner"),parameter="mograph.step_mode",value=c4d.MG_LINEAR_MODE_STEP),
         call("count","set_parameter",object_id=ref("cloner"),parameter="mograph.count",value=4),
         call("position","set_parameter",object_id=ref("cloner"),parameter="mograph.position",value=[150,0,0])],
        [call("first","observe_mograph_clones",object_id=ref("cloner"),frame=0,offset=0,limit=8)],
        [call("revision","set_parameter",object_id=ref("cloner"),parameter="mograph.count",value=6)],
        [call("second","observe_mograph_clones",object_id=ref("cloner"),frame=0,offset=0,limit=8)]
    ]
    service=AgentJobs(checkpoints);job=service.create(editor,plan)
    service.advance(job);service=AgentJobs(checkpoints)
    for _ in range(3):service.advance(job)
    result=service.load(job);out=result["results"]
    first,second=out["first"],out["second"]
    if (result["status"]!="completed" or first["count"]!=4 or second["count"]!=6 or
        first["matrix_sha256"]==second["matrix_sha256"] or
        len({tuple(row["matrix"][:3]) for row in second["clones"]})!=6):
        raise RuntimeError("MoGraph observation mismatch")
    restored=checkpoints.restore(result["checkpoint"])
    rows=restored.describe()["objects"]
    if len(rows)!=2 or not any(row["object_id"]==out["cube"]["object_id"] and
        row["parent_id"]==out["cloner"]["object_id"] for row in rows):
        raise RuntimeError("MoGraph source hierarchy mismatch")
    return {"verified":True,"initial_clones":4,"revised_clones":6,"editable_source":True,"resumed":True}
