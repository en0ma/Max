"""Licensed headless test of the public native modeling command route."""
from copy import copy
from pathlib import Path
from capability_registry.scene_catalog import lab_catalog
from host.cinema4d.native_mcp import Session,launch,enabled_opcodes
from host.cinema4d.native_jobs import LocalTools
from host.cinema4d.native_external_acceptance import bind,value,find_named
from host.cinema4d.scene_mcp import register

def observe_result(call,root):
    """Independently read every admitted native result node and geometry slice."""
    rows=[]
    seen=set()
    def visit(item,parent,depth):
        if depth>=32 or len(rows)>=256 or item in seen:raise RuntimeError("native result hierarchy bounds")
        seen.add(item)
        kind=value(call,"get_type",item)
        row={"parent":parent,"type":kind,"name":value(call,"get_name",item),
             "position":value(call,"get_pos",item),"rotation":value(call,"get_rot",item),
             "scale":value(call,"get_scale",item)}
        index=len(rows)
        rows.append(row)
        child=value(call,"down",item)
        if kind==5100:
            if child:raise RuntimeError("polygon result has unexpected children")
            points=value(call,"mesh_point_count",item)
            faces=value(call,"mesh_face_count",item)
            if not 3<=points<=65536 or not 1<=faces<=65536:raise RuntimeError("invalid native result geometry")
            def slices(method,count,step):
                result=[]
                for offset in range(0,count,step):
                    result.extend(value(call,method,item,offset,min(step,count-offset)))
                return result
            row.update(points=slices("mesh_point_slice",points,1365),
                       polygons=slices("mesh_face_slice",faces,1024),
                       groups=slices("mesh_group_slice",faces,4096))
        else:
            if kind!=5140 or not child:raise RuntimeError("unexpected result object type")
            while child:
                visit(child,index,depth+1)
                child=value(call,"next_object",child)
    visit(root,None,0)
    if not any(r["type"]==5100 for r in rows):raise RuntimeError("no native result polygons")
    return rows

def run_boolean(call,doc):
    # Public classic Boole object ID and two overlapping native cube operands.
    # Discover the live public property path, not a guessed dtype/creator.
    source=value(call,"insert_object",doc,value(call,"alloc_object",doc,1010865),None,None,False,True)
    call("set_name",source,"Native Boolean source",True)
    paths={}
    for index in range(512):
        row=value(call,"description_at",source,index,0)
        if row is None:break
        path=row["path"]
        key=path.split(":")[0]
        if key in ("1000","1001") and "/" not in path:
            if key in paths:raise RuntimeError("ambiguous Boolean description")
            paths[key]=path
    if set(paths)!={"1000","1001"}:raise RuntimeError("public Boolean settings missing")
    # BOOLEOBJECT_TYPE uses the public subtraction enum; read the result back.
    call("parameter_set",source,paths["1000"],{"kind":"int32","value":1},0)
    call("parameter_set",source,paths["1001"],{"kind":"bool","value":True},0)
    if value(call,"parameter_get",source,paths["1000"],0)!={"kind":"int32","value":1}:raise RuntimeError("Boolean operation readback failed")
    a=value(call,"insert_object",doc,value(call,"alloc_object",doc,5159),source,None,False,True)
    b=value(call,"insert_object",doc,value(call,"alloc_object",doc,5159),None,a,False,True)
    call("set_name",a,"Native Boolean A",True)
    call("set_name",b,"Native Boolean B",True)
    call("set_pos",b,[100.0,40.0,20.0])
    settings={"MDATA_CURRENTSTATETOOBJECT_INHERITANCE":False,
              "MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":False,
              "MDATA_CURRENTSTATETOOBJECT_NOGENERATE":False,
              "MDATA_CURRENTSTATETOOBJECT_LOD":1}
    owned=value(call,"modeling_command",source,"MCOMMAND_CURRENTSTATETOOBJECT","all",[],settings)
    result=value(call,"insert_object",doc,owned,None,None,False,True)
    call("set_name",result,"Native Boolean result",True)
    if value(call,"get_type",source)!=1010865 or value(call,"down",source)!=a or value(call,"next_object",a)!=b:
        raise RuntimeError("Boolean source ownership changed")
    return observe_result(call,result)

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
        # Native triangulation of the tagged editable result must preserve UV
        # corners and Phong settings, verified by the native owner.
        if not value(call,"modeling_command",editable,"MCOMMAND_TRIANGULATE","all",[],{}):
            raise RuntimeError("native tagged triangulation failed")
        tagged_faces=value(call,"mesh_face_count",editable)
        tagged_polys=value(call,"mesh_face_slice",editable,0,tagged_faces)
        if any(tagged_polys[i+2]!=tagged_polys[i+3] for i in range(0,len(tagged_polys),4)):raise RuntimeError("native tagged triangulation not triangular")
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
        boolean_result=run_boolean(call,doc)
        receipt=call("save_copy",doc)
        if receipt["value"] is not True:raise RuntimeError("native modeled geometry save failed")
        artifact=receipt["artifact"]
        local.input=Path(artifact["path"])
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("modeled reopen binary mismatch")
        call,doc=bind(worker,manifest,identity)
        if observe_result(call,find_named(call,doc,"Native Boolean result"))!=boolean_result:
            raise RuntimeError("native Boolean result hierarchy differs after reopen")
        source=find_named(call,doc,"Native conversion source")
        editable=find_named(call,doc,"Native conversion result")
        if value(call,"get_type",source)!=5159 or value(call,"get_type",editable)!=5100 or value(call,"mesh_point_slice",editable,0,1)!=new_point or value(call,"mesh_face_count",editable)!=tagged_faces or value(call,"mesh_face_slice",editable,0,tagged_faces)!=tagged_polys:raise RuntimeError("converted result missing after reopen")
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
    return {"native_tagged_triangulation_verified":True,"native_boolean_result_reopen_verified":True,"native_bulk_geometry_verified":True,"native_conversion_ownership_verified":True,"native_extrusion_verified":True,"native_triangulation_verified":True,
        "native_subdivision_verified":True,"native_save_reopen_geometry_verified":True,
        "fresh_process_modeling_verified":True,"scene_sha256":artifact["sha256"]}
