"""Licensed external-document acceptance using the existing direct SDK routes."""
from pathlib import Path
from types import SimpleNamespace
import secrets

CUBE=5159
PHONG=5612

def bind(worker,manifest,identity):
    from host.cinema4d.native_mcp import Session
    from host.cinema4d.native_jobs import LocalTools
    from host.cinema4d.external_session import ExternalSession
    from host.cinema4d.scene_mcp import register
    tools=LocalTools()
    session=Session(worker,manifest,identity)
    discovery=ExternalSession(worker)
    session.discovery=discovery
    register(tools,session,manifest,start_sequence=worker.sequence,namespace=worker.namespace,
             enabled_opcodes=[],discovery=discovery)
    ids={r["method"]:r["id"] for r in discovery.rows.values()}
    def call(method,receiver,*args):
        try:
            result=tools.functions["invoke_capability"](ids[method],{"receiver_id":receiver,"arguments":list(args)})
            if result.isError or result.structuredContent.get("capability_id")!=ids[method]:
                raise RuntimeError("external licensed invocation failed")
            return result.structuredContent["result"]
        except Exception as exc:
            if method in ids:exc.native_method=method
            raise
    return call,worker.namespace+":document"

def value(call,method,receiver,*args):
    return call(method,receiver,*args)["value"]

def find_named(call,doc,name):
    item=value(call,"first_object",doc)
    for _ in range(512):
        if not item:break
        if value(call,"get_name",item)==name:return item
        item=value(call,"next_object",item)
    raise RuntimeError("external licensed object not found")

def tag_count(call,obj):
    tag=value(call,"first_tag",obj)
    count=0
    for _ in range(256):
        if not tag:return count
        count+=value(call,"get_type",tag)==PHONG
        tag=value(call,"next_tag",tag)
    raise RuntimeError("external licensed tag traversal limit")

def run_external(args,source,expected_identity,*,start=None):
    from host.cinema4d.native_mcp import launch
    start=start or launch
    local=SimpleNamespace(**vars(args))
    local.input=Path(source)
    local.resume=None
    name="OmniBridge acceptance "+secrets.token_hex(8)
    with start(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("external licensed build mismatch")
        call,doc=bind(worker,manifest,identity)
        owned=value(call,"alloc_object",doc,CUBE)
        obj=value(call,"insert_object",doc,owned,None,None,False,True)
        call("set_name",obj,name,True)
        call("set_pos",obj,[13.0,27.0,41.0])
        before=tag_count(call,obj)
        detached=value(call,"alloc_tag",doc,PHONG)
        tag=value(call,"insert_tag",obj,detached,None)
        if value(call,"get_type",tag)!=PHONG or tag_count(call,obj)!=before+1:
            raise RuntimeError("external licensed tag transfer mismatch")
        receipt=call("save_copy",doc)
        if receipt["value"] is not True:raise RuntimeError("external licensed save failed")
        artifact=receipt["artifact"]
        local.input=Path(artifact["path"])
    with start(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("external licensed reopen build mismatch")
        call,doc=bind(worker,manifest,identity)
        obj=find_named(call,doc,name)
        if value(call,"get_type",obj)!=CUBE or value(call,"get_pos",obj)!=[13.0,27.0,41.0] or tag_count(call,obj)!=before+1:
            raise RuntimeError("external licensed reopen mismatch")
    return {"factory_and_tag_transfer_verified":True,"fresh_process_reopen_verified":True,
            "scene_sha256":artifact["sha256"]}
