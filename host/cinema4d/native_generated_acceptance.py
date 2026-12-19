"""Licensed test of generated native methods and independent checkpoint resume."""
from copy import copy
from binding_codegen.discovery_acceptance import GETTER,SETTER,reviews
from capability_registry.registry import key_for
from capability_registry.scene_catalog import lab_catalog
from host.cinema4d.native_mcp import Session,launch,enabled_opcodes
from host.cinema4d.native_jobs import LocalTools
from host.cinema4d.native_discovery_session import NativeDiscoverySession,read_evidence
from host.cinema4d.scene_mcp import register

def run_generated(args,expected_identity):
    objects=read_evidence(args.discovery_object_evidence)
    links=read_evidence(args.discovery_link_evidence)
    sdk,host,binary=expected_identity
    selection={"schema_version":1,"archive_sha256":sdk,"host_build":host,"binary_sha256":binary,
               "reviews":[{k:v for k,v in row.items() if k!="guard"} for row in reviews()]}
    local=copy(args);local.input=None;local.resume=None
    def bind(worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("generated acceptance identity changed")
        tools=LocalTools();session=Session(worker,manifest,identity)
        discovery=NativeDiscoverySession(worker,args.archive,objects,links,selection)
        session.discovery=discovery
        register(tools,session,manifest,start_sequence=worker.sequence,namespace=worker.namespace,
                 enabled_opcodes=enabled_opcodes(manifest),discovery=discovery)
        if set(tools.functions)!={"search_capabilities","describe_capability","invoke_capability","invoke_batch"}:
            raise RuntimeError("unexpected MCP surface")
        invoke=tools.functions["invoke_capability"]
        def call(ident,arguments):
            result=invoke(ident,arguments)
            if result.isError or result.structuredContent["capability_id"]!=ident:
                raise RuntimeError("generated acceptance invocation failed")
            return result.structuredContent["result"]
        return call,{r["name"]:r["id"] for r in lab_catalog(manifest)}
    value=[13.0,27.0,41.0]
    with launch(local) as (worker,manifest,identity):
        call,ids=bind(worker,manifest,identity)
        receiver=call(ids["create_object"],{"kind":"cube","parent_id":""})["object_id"]
        def direct(sig,arguments):return call(key_for(sig),{"receiver_id":receiver,"arguments":arguments})
        if direct(GETTER,[])!={"value":[0.0,0.0,0.0]}:raise RuntimeError("generated initial read mismatch")
        if direct(SETTER,[value])!={"value":value} or direct(GETTER,[])!={"value":value}:
            raise RuntimeError("generated mutation mismatch")
        call(ids["save_scene"],{})
        if not worker.scene or "checkpoint" not in worker.scene:raise RuntimeError("generated checkpoint absent")
        checkpoint=worker.directory;scene_hash=worker.scene["sha256"];sequence=worker.sequence
    local.resume=checkpoint
    with launch(local) as (worker,manifest,identity):
        if worker.sequence!=sequence:raise RuntimeError("generated resume sequence mismatch")
        call,ids=bind(worker,manifest,identity)
        if call(key_for(GETTER),{"receiver_id":receiver,"arguments":[]})!={"value":value}:
            raise RuntimeError("generated persisted value mismatch")
        second=[17.0,29.0,43.0]
        if call(key_for(SETTER),{"receiver_id":receiver,"arguments":[second]})!={"value":second}:
            raise RuntimeError("generated resumed mutation mismatch")
        if call(key_for(GETTER),{"receiver_id":receiver,"arguments":[]})!={"value":second}:
            raise RuntimeError("generated resumed read mismatch")
        call(ids["save_scene"],{})
        if not worker.scene or "checkpoint" not in worker.scene:raise RuntimeError("generated resumed checkpoint absent")
    return {"generated_direct_verified":True,"checkpoint_resume_verified":True,"scene_sha256":scene_hash,
            "owner_policy_sha256":links["owner_policy_sha256"]}
