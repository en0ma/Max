"""Licensed headless test of the public native modeling command route."""
from copy import copy
from pathlib import Path
from capability_registry.scene_catalog import lab_catalog
from host.cinema4d.native_mcp import Session,launch,enabled_opcodes
from host.cinema4d.native_jobs import LocalTools
from host.cinema4d.native_external_acceptance import bind,value
from host.cinema4d.scene_mcp import register

def run_modeling(args,expected_identity):
    local=copy(args);local.input=None;local.resume=None
    # Seed a small, static, tagless triangle mesh using the existing managed
    # fixture. The subsequent external copy is not restricted to its counts.
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("modeling fixture binary mismatch")
        tools=LocalTools()
        session=Session(worker,manifest,identity)
        register(tools,session,manifest,start_sequence=worker.sequence,namespace=worker.namespace,
                 enabled_opcodes=enabled_opcodes(manifest))
        ids={r["name"]:r["id"] for r in lab_catalog(manifest)}
        def call(method,arguments):
            result=tools.functions["invoke_capability"](ids[method],arguments)
            if result.isError:raise RuntimeError("modeling fixture construction failed")
            return result.structuredContent["result"]
        mesh=call("create_mesh",{"parent_id":"","points":4,"faces":2})["object_id"]
        for i,point in enumerate(([0,0,0],[100,0,0],[100,100,0],[0,100,0])):
            call("set_point",{"object_id":mesh,"index":i,"position":point})
        call("set_triangle",{"object_id":mesh,"index":0,"vertices":[0,1,2]})
        call("set_triangle",{"object_id":mesh,"index":1,"vertices":[0,2,3]})
        call("save_scene",{})
        local.input=Path(worker.scene["path"])
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("modeling binary mismatch")
        call,doc=bind(worker,manifest,identity)
        root=value(call,"first_object",doc)
        mesh=value(call,"down",root)
        if not mesh:raise RuntimeError("modeling operand missing")
        call("set_name",mesh,"Native command fixture",True)
        # Exercise the actual bulk factory, transfer, and resize on a second mesh.
        points=[0,0,0,100,0,0,100,100,0,0,100,0]
        owned=value(call,"alloc_polygon",doc,4,1,points,[0,1,2,3])
        bulk=value(call,"insert_object",doc,owned,None,None,False,True)
        call("set_name",bulk,"Native bulk fixture",True)
        if not value(call,"resize_polygon",bulk,4,2,points,[0,1,2,2,0,2,3,3]):raise RuntimeError("native bulk resize failed")
        if value(call,"mesh_point_count",bulk)!=4 or value(call,"mesh_face_count",bulk)!=2 or value(call,"mesh_point_slice",bulk,0,4)!=points or value(call,"mesh_face_slice",bulk,0,2)!=[0,1,2,2,0,2,3,3] or value(call,"mesh_group_slice",bulk,0,2)!=[0,1]:raise RuntimeError("native bulk readback failed")
        if value(call,"modeling_command",bulk,"MCOMMAND_SELECTINVERSE","point",[0],{})!=[1,2,3]:raise RuntimeError("native point selection failed")
        cube=value(call,"insert_object",doc,value(call,"alloc_object",doc,5159),None,None,False,True)
        call("set_name",cube,"Native conversion source",True)
        converted=value(call,"modeling_command",cube,"MCOMMAND_MAKEEDITABLE","all",[],{})
        editable=value(call,"insert_object",doc,converted,None,None,False,True)
        call("set_name",editable,"Native conversion result",True)
        if value(call,"get_type",cube)!=5159 or value(call,"get_type",editable)!=5100:raise RuntimeError("native conversion ownership failed")
        old_point=value(call,"mesh_point_slice",editable,0,1)
        new_point=[old_point[0]+1.0,old_point[1],old_point[2]]
        if not value(call,"mesh_point_write",editable,0,new_point) or value(call,"mesh_point_slice",editable,0,1)!=new_point:
            raise RuntimeError("native tagged point slice write failed")
        # No tool activation, UI document or mouse interaction.
        options={"MDATA_EXTRUDE_OFFSET":10.0,"MDATA_EXTRUDE_VARIANCE":0.0,
            "MDATA_EXTRUDE_SUBDIVISION":0.0,"MDATA_EXTRUDE_CREATENGONS":False,
            "MDATA_EXTRUDE_PRESERVEGROUPS":True,"MDATA_EXTRUDE_CREATECAPS":False,
            "MDATA_EXTRUDE_ANGLE":3.14,"MDATA_EXTRUDE_BEVEL":0.0,"MDATA_EXTRUDE_BEVEL_VARIANCE":0.0}
        if value(call,"modeling_command",mesh,"ID_MODELING_EXTRUDE_TOOL","polygon",[0],options) is not True:
            raise RuntimeError("native extrusion not verified")
        if value(call,"modeling_command",mesh,"MCOMMAND_TRIANGULATE","all",[],{}) is not True:
            raise RuntimeError("native triangulation not verified")
        if value(call,"modeling_command",mesh,"MCOMMAND_SUBDIVIDE","all",[],{
                "MDATA_SUBDIVIDE_SUB":1,"MDATA_SUBDIVIDE_SIMPLESUB":1,"MDATA_SUBDIVIDE_HYPER":False}) is not True:
            raise RuntimeError("native subdivision not verified")
        face_count=value(call,"mesh_face_count",mesh)
        point_count=value(call,"mesh_point_count",mesh)
        if face_count<=2 or point_count<=4:raise RuntimeError("modeling did not grow mesh")
        faces=value(call,"mesh_face_slice",mesh,0,face_count)
        points=value(call,"mesh_point_slice",mesh,0,point_count)
        groups=value(call,"mesh_group_slice",mesh,0,face_count)
        receipt=call("save_copy",doc)
        if receipt["value"] is not True:raise RuntimeError("native modeled geometry save failed")
        artifact=receipt["artifact"]
        local.input=Path(artifact["path"])
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("modeled reopen binary mismatch")
        call,doc=bind(worker,manifest,identity)
        from host.cinema4d.native_external_acceptance import find_named
        source=find_named(call,doc,"Native conversion source")
        editable=find_named(call,doc,"Native conversion result")
        if value(call,"get_type",source)!=5159 or value(call,"get_type",editable)!=5100 or value(call,"mesh_point_slice",editable,0,1)!=new_point:raise RuntimeError("converted result missing after reopen")
        root=value(call,"first_object",doc)
        mesh=None
        for _ in range(1024):
            if not root:break
            child=value(call,"down",root)
            if child and value(call,"get_name",child)=="Native command fixture":
                mesh=child;break
            root=value(call,"next_object",root)
        # Independent in-owner save/reopen checks compare exact mesh state.
        # A fresh process also verifies the object is still native editable
        # geometry and can be used by another native modeling operation.
        if not mesh or value(call,"get_type",mesh)!=5100:
            raise RuntimeError("modeled native polygon object missing after reopen")
        if value(call,"mesh_face_count",mesh)!=face_count or value(call,"mesh_point_count",mesh)!=point_count or value(call,"mesh_face_slice",mesh,0,face_count)!=faces or value(call,"mesh_point_slice",mesh,0,point_count)!=points or value(call,"mesh_group_slice",mesh,0,face_count)!=groups:
            raise RuntimeError("fresh process modeled geometry differs")
        if value(call,"modeling_command",mesh,"MCOMMAND_TRIANGULATE","all",[],{}) is not True:
            raise RuntimeError("reopened geometry not usable by native command")
    return {"native_bulk_geometry_verified":True,"native_conversion_ownership_verified":True,"native_extrusion_verified":True,"native_triangulation_verified":True,
        "native_subdivision_verified":True,"native_save_reopen_geometry_verified":True,
        "fresh_process_modeling_verified":True,"scene_sha256":artifact["sha256"]}
