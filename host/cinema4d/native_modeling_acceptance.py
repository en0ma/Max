"""Licensed headless test of the public native modeling command route."""
from copy import copy
from math import dist, isfinite
from pathlib import Path
from capability_registry.scene_catalog import lab_catalog
from host.cinema4d.native_mcp import Session,launch,enabled_opcodes
from host.cinema4d.native_jobs import LocalTools
from host.cinema4d.native_external_acceptance import bind,value,find_named
from host.cinema4d.scene_mcp import register
from host.cinema4d.native_modeling_cases import run_cases,check_reopen

def observe_result(call,root):
    """Independently read every admitted native result node and geometry slice."""
    rows=[]
    seen=set()
    budget=2*1024*1024
    def visit(item,parent,depth):
        nonlocal budget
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
            if type(points) is not int or type(faces) is not int or points<3 or faces<1:
                raise RuntimeError("invalid native result geometry")
            budget-=4+3*points+6*faces
            if budget<0:raise RuntimeError("native result geometry budget")
            def slices(method,count,step,width):
                result=[]
                for offset in range(0,count,step):
                    size=min(step,count-offset)
                    chunk=value(call,method,item,offset,size)
                    if not isinstance(chunk,list) or len(chunk)!=width*size:
                        raise RuntimeError("native result slice length mismatch")
                    result.extend(chunk)
                return result
            row.update(points=slices("mesh_point_slice",points,1365,3),
                       polygons=slices("mesh_face_slice",faces,1024,4),
                       groups=slices("mesh_group_slice",faces,4096,1))
            if (any(type(x) not in (int,float) or not isfinite(x) for x in row["points"])
                    or any(type(x) is not int or not 0<=x<points for x in row["polygons"])
                    or any(type(x) is not int or not 0<=x<faces for x in row["groups"])):
                raise RuntimeError("invalid native result slice values")
            next_group=0
            for group in row["groups"]:
                if group>next_group:raise RuntimeError("noncanonical native polygon groups")
                if group==next_group:next_group+=1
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

def observe_bend_source(call,source):
    """Observe the authored fixture without evaluating or modifying it."""
    bend=value(call,"down",source)
    if (value(call,"get_type",source)!=5100 or not bend or
            value(call,"get_type",bend)!=5128 or value(call,"next_object",bend) or value(call,"down",bend)):
        raise RuntimeError("native Bend source hierarchy differs")
    if value(call,"mesh_point_count",source)!=6 or value(call,"mesh_face_count",source)!=4:
        raise RuntimeError("native Bend source geometry differs")
    return {"points":value(call,"mesh_point_slice",source,0,6),
            "polygons":value(call,"mesh_face_slice",source,0,4),
            "groups":value(call,"mesh_group_slice",source,0,4),
            "nodes":[{method:value(call,method,node) for method in
                      ("get_name","get_pos","get_rot","get_scale")} for node in (source,bend)]}

def verify_bend_geometry(before,rows):
    # This fixture is an untransformed, six-point authored mesh. Compare
    # native point sets independently of SDK point ordering; a successful
    # command that merely copies the undeformed mesh must not pass.
    if len(rows)!=1 or rows[0]["type"]!=5100:
        raise RuntimeError("native Bend result is not a polygon leaf")
    result=rows[0]
    if (result["position"]!=[0.,0.,0.] or result["rotation"]!=[0.,0.,0.] or
            result["scale"]!=[1.,1.,1.] or len(result["points"])!=18 or len(result["polygons"])!=16):
        raise RuntimeError("native Bend fixture result shape differs")
    def point_set(points):
        return sorted(tuple(points[i:i+3]) for i in range(0,len(points),3))
    if all(dist(a,b)<=1e-6 for a,b in zip(point_set(before["points"]),point_set(result["points"]))):
        raise RuntimeError("native Bend evaluation returned unchanged geometry")

def run_bend(call,doc,source):
    call("set_name",source,"Native Bend source",True)
    bend=value(call,"down",source)
    if not bend:raise RuntimeError("native Bend fixture missing deformer")
    call("set_name",bend,"Native Bend deformer",True)
    before=observe_bend_source(call,source)
    settings={"MDATA_CURRENTSTATETOOBJECT_INHERITANCE":False,
              "MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":False,
              "MDATA_CURRENTSTATETOOBJECT_NOGENERATE":False,
              "MDATA_CURRENTSTATETOOBJECT_LOD":1}
    owned=value(call,"modeling_command",source,"MCOMMAND_CURRENTSTATETOOBJECT","all",[],settings)
    result=value(call,"insert_object",doc,owned,None,None,False,True)
    call("set_name",result,"Native Bend result",True)
    if observe_bend_source(call,source)!=before:
        raise RuntimeError("native Bend conversion modified its authored source")
    rows=observe_result(call,result)
    verify_bend_geometry(before,rows)
    return before,rows

def run_selected_triangulation(call,doc):
    points=[0.,0.,0.,100.,0.,0.,200.,0.,0.,0.,100.,0.,100.,100.,0.,200.,100.,0.]
    source=[0,1,4,3,1,2,5,4]
    owned=value(call,"alloc_polygon",doc,6,2,points,source)
    mesh=value(call,"insert_object",doc,owned,None,None,False,True)
    call("set_name",mesh,"Native selected triangulation",True)
    if value(call,"mesh_point_slice",mesh,0,6)!=points or value(call,"mesh_face_slice",mesh,0,2)!=source:
        raise RuntimeError("native selected triangulation setup differs")
    if value(call,"modeling_command",mesh,"MCOMMAND_TRIANGULATE","polygon",[0],{}) is not True:
        raise RuntimeError("native selected triangulation failed")
    rows=observe_result(call,mesh)
    verify_selected_triangulation(rows,points)
    return rows

def verify_selected_triangulation(rows,points):
    if len(rows)!=1 or rows[0]["type"]!=5100 or rows[0]["points"]!=points:
        raise RuntimeError("native selected triangulation changed points")
    def oriented(face):
        return min(face[i:]+face[:i] for i in range(len(face)))
    quads=[]
    triangles=[]
    polys=rows[0]["polygons"]
    for i in range(0,len(polys),4):
        a,b,c,d=polys[i:i+4]
        if c==d:triangles.append(oriented((a,b,c)))
        else:quads.append(oriented((a,b,c,d)))
    allowed=[sorted((oriented((0,1,4)),oriented((0,4,3)))),
             sorted((oriented((0,1,3)),oriented((1,4,3))))]
    if quads!=[(1,2,5,4)] or sorted(triangles) not in allowed:
        raise RuntimeError("native selected triangulation changed unselected topology or winding")

def verify_face_edits(rows,points,faces):
    """Check the open seam and winding by position, independent of point IDs."""
    if len(rows)!=1 or rows[0]["type"]!=5100:
        raise RuntimeError("unexpected face edit result")
    coordinates=rows[0]["points"]
    polygons=rows[0]["polygons"]
    if len(coordinates)!=36 or len(polygons)!=12 or len(set(polygons))!=12:
        raise RuntimeError("disconnect did not separate both seam points")
    def corners(data,ids):
        values=[tuple(data[3*i:3*i+3]) for i in ids]
        return min(values[j:]+values[:j] for j in range(4))
    for i in range(0,12,4):
        original=faces[i:i+4]
        expected=corners(points,original[::-1] if i<8 else original)
        if corners(coordinates,polygons[i:i+4])!=expected:
            raise RuntimeError("selected face winding or positions differ")

def run_face_edits(call,doc):
    # Adjacent quads and an independent island. Selection expansion must
    # stop at the island boundary and current must use the live selection.
    points=[0.,0.,0.,100.,0.,0.,200.,0.,0.,0.,100.,0.,100.,100.,0.,200.,100.,0.,
            300.,0.,0.,400.,0.,0.,400.,100.,0.,300.,100.,0.]
    faces=[0,1,4,3,1,2,5,4,6,7,8,9]
    owned=value(call,"alloc_polygon",doc,10,3,points,faces)
    mesh=value(call,"insert_object",doc,owned,None,None,False,True)
    call("set_name",mesh,"Native face edits",True)
    for symbol,expected in (("MCOMMAND_SELECTSHRINK",[]),("MCOMMAND_SELECTGROW",[0,1]),
                            ("MCOMMAND_SELECTCONNECTED",[0,1])):
        if value(call,"modeling_command",mesh,symbol,"polygon",[0],{})!=expected:
            raise RuntimeError("unexpected native selection for "+symbol)
    if value(call,"mesh_selection_slice",mesh,"polygon",1,4)!={"count":2,"indices":[1]}:
        raise RuntimeError("unexpected native polygon selection page")
    if value(call,"modeling_command",mesh,"MCOMMAND_REVERSENORMALS","polygon","current",
             {"MDATA_REVERSENORMALS_USERNORMALS":False}) is not True:
        raise RuntimeError("native normal reversal failed")
    if value(call,"modeling_command",mesh,"MCOMMAND_DISCONNECT","polygon",[0],
             {"MDATA_DISCONNECT_PRESERVEGROUPS":True}) is not True:
        raise RuntimeError("native face disconnect failed")
    rows=observe_result(call,mesh)
    verify_face_edits(rows,points,faces)
    return rows

def run_large_selection(call,doc):
    # Both allocation and replacement span multiple OB03 requests.
    def grid(n):
        points=[float(v) for y in range(n+1) for x in range(n+1) for v in (x,y,0)]
        faces=[]
        for y in range(n):
            for x in range(n):
                a=(n+1)*y+x
                faces.extend((a,a+1,a+n+2,a+n+1))
        return (n+1)**2,n*n,points,faces
    owned=value(call,"alloc_polygon",doc,*grid(38))
    mesh=value(call,"insert_object",doc,owned,None,None,False,True)
    call("set_name",mesh,"Native large selection",True)
    replacement=grid(40)
    if value(call,"resize_polygon",mesh,*replacement) is not True:
        raise RuntimeError("chunked mesh resize failed")
    observed=observe_result(call,mesh)[0]
    if observed["points"]!=replacement[2] or observed["polygons"]!=replacement[3]:
        raise RuntimeError("chunked mesh readback mismatch")
    if value(call,"modeling_command",mesh,"MCOMMAND_SUBDIVIDE","all",[],{
            "MDATA_SUBDIVIDE_SUB":1,"MDATA_SUBDIVIDE_SIMPLESUB":1,"MDATA_SUBDIVIDE_HYPER":False}) is not True:
        raise RuntimeError("native selection fixture subdivision failed")
    count=value(call,"mesh_point_count",mesh)
    if count!=6561 or value(call,"modeling_command",mesh,"MCOMMAND_SELECTINVERSE","point",[],{})!={"count":count,"mode":"point"}:
        raise RuntimeError("unexpected native large selection count")
    for offset in range(0,count,4095):
        page=value(call,"mesh_selection_slice",mesh,"point",offset,4095)
        if page!={"count":count,"indices":list(range(offset,min(count,offset+4095)))}:
            raise RuntimeError("native selection page mismatch")
    if value(call,"modeling_command",mesh,"MCOMMAND_SELECTINVERSE","point","current",{})!=[]:
        raise RuntimeError("native large selection reuse failed")
    return observe_result(call,mesh)

def run_generators(call,doc):
    """Evaluate named generators with source identities and transforms retained."""
    results={}
    params={"MDATA_CURRENTSTATETOOBJECT_INHERITANCE":False,
            "MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":False,
            "MDATA_CURRENTSTATETOOBJECT_NOGENERATE":False,
            "MDATA_CURRENTSTATETOOBJECT_LOD":1}
    def insert(symbol,parent=None):
        owned=value(call,"alloc_object",doc,symbol)
        return value(call,"insert_object",doc,owned,parent,None,False,True)
    # The managed seed contains an authored polygon with a Bend child.
    first=value(call,"down",value(call,"first_object",doc))
    source=value(call,"next_object",first)
    bend=value(call,"down",source)
    angle=value(call,"description_at",bend,"BENDOBJECT_STRENGTH",0)["path"]
    lease=value(call,"alloc_track",bend,angle)
    track=value(call,"insert_track",bend,lease)
    if value(call,"track_add_key",track,0,0.)!=0.:raise RuntimeError("missing Bend start key")
    track=value(call,"first_track",bend)
    fps=value(call,"get_fps",doc)
    if value(call,"track_add_key",track,fps,0.75)!=0.75:raise RuntimeError("missing Bend end key")
    for second in (0,1):
        call("set_time",doc,float(second))
        owned=value(call,"modeling_command",source,"MCOMMAND_CURRENTSTATETOOBJECT","all",[],params)
        result=value(call,"insert_object",doc,owned,None,None,False,True)
        name="Animated Bend "+str(second)
        call("set_name",result,name,True)
        results[name]=observe_result(call,result)
    if results["Animated Bend 0"][0]["points"]==results["Animated Bend 1"][0]["points"]:
        raise RuntimeError("animated deformer samples match")
    call("set_time",doc,0.)
    for generator in ("Obooleangenerator","Osymmetrygenerator","Oremesh"):
        root=insert(generator)
        call("set_name",root,"Source "+generator,True)
        positions={"Obooleangenerator":[[0.,0.,0.],[70.,40.,20.],[-40.,10.,30.]],
                   "Osymmetrygenerator":[[150.,0.,0.]],"Oremesh":[[0.,0.,0.]]}[generator]
        children=[]
        for pos in positions:
            child=insert("Osphere" if generator=="Oremesh" else "Ocube",root)
            call("set_pos",child,pos)
            children.append((child,pos))
        if generator=="Oremesh":
            coords=[-60.,80.,0.,0.,100.,0.,60.,80.,0.]
            spline=value(call,"alloc_spline",doc,coords,"LINEAR")
            guide=value(call,"insert_object",doc,spline,None,None,False,True)
            call("set_name",guide,"Remesh guide",True)
            if value(call,"mesh_point_slice",guide,0,3)!=coords:raise RuntimeError("guide transfer differs")
            path=value(call,"description_at",root,"ID_REMESH_GUIDE_SPLINES",0)["path"]
            links=value(call,"parameter_get",root,path,0)
            data=links["value"]
            data["items"]=[{"receiver_id":guide,"flags":data["default_flags"]}]
            call("parameter_set",root,path,links,0)
            if value(call,"parameter_get",root,path,0)!=links:raise RuntimeError("guide membership differs")
        owned=value(call,"modeling_command",root,"MCOMMAND_CURRENTSTATETOOBJECT","all",[],params)
        result=value(call,"insert_object",doc,owned,None,None,False,True)
        name="Evaluated "+generator
        call("set_name",result,name,True)
        for child,pos in children:
            if value(call,"get_pos",child)!=pos:raise RuntimeError("generator operand changed")
        rows=observe_result(call,result)
        if generator=="Osymmetrygenerator" and sum(len(r.get("polygons",[])) for r in rows)<=24:
            raise RuntimeError("symmetry did not add reflected faces")
        results[name]=rows
    return results

def run_advanced(args,expected_identity):
    from host.cinema4d.modeling_comparison import Comparison
    local=copy(args)
    local.compare_modeling=True
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("advanced fixture binary mismatch")
        call,doc=bind(worker,manifest,identity)
        call=Comparison(call,worker.directory)
        generators=run_generators(call,doc)
        results=run_cases(call,doc)
        cube=value(call,"insert_object",doc,value(call,"alloc_object",doc,5159),None,None,False,True)
        lease=value(call,"modeling_command",cube,"MCOMMAND_MAKEEDITABLE","all",[],{})
        value(call,"insert_object",doc,lease,None,None,False,True)
        timings=call.finish()
        local.compare_modeling=False
        receipt=call("save_copy",doc)
        if receipt["value"] is not True:raise RuntimeError("advanced modeling save failed")
        local.input=Path(receipt["artifact"]["path"])
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("advanced reopen binary mismatch")
        call,doc=bind(worker,manifest,identity)
        check_reopen(call,doc,results)
        for name,rows in generators.items():
            if observe_result(call,find_named(call,doc,name))!=rows:
                raise RuntimeError("native generator result differs after reopen "+name)
    return {"comparisons":timings,"verified":sorted([*results,*generators]),"scene_sha256":receipt["artifact"]["sha256"]}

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
        # Use the existing managed, SDK-resolved Bend parameter contract to
        # author a nonzero angle. No guessed description IDs or Python SDK.
        bend_mesh=call("create_mesh",{"parent_id":"","points":6,"faces":4})["object_id"]
        for i,point in enumerate(([-20,-50,0],[20,-50,0],[-20,0,0],[20,0,0],[-20,50,0],[20,50,0])):
            call("set_point",{"object_id":bend_mesh,"index":i,"position":point})
        for i,face in enumerate(([0,1,3],[0,3,2],[2,3,5],[2,5,4])):
            call("set_triangle",{"object_id":bend_mesh,"index":i,"vertices":face})
        bend=call("create_object",{"kind":"bend","parent_id":bend_mesh})["object_id"]
        if call("set_scalar_parameter",{"object_id":bend,"parameter":"bend.strength_mrad","value":500})!={"parameter":"bend.strength_mrad","value":500}:
            raise RuntimeError("native Bend angle setup failed")
        call("save_scene",{})
        local.input=Path(worker.scene["path"])
    advanced=run_advanced(local,expected_identity)
    with launch(local) as (worker,manifest,identity):
        if identity!=expected_identity:raise RuntimeError("modeling binary mismatch")
        call,doc=bind(worker,manifest,identity)
        root=value(call,"first_object",doc)
        mesh=value(call,"down",root)
        if not mesh:raise RuntimeError("modeling operand missing")
        call("set_name",mesh,"Native command fixture",True)
        bend_source=value(call,"next_object",mesh)
        if not bend_source:raise RuntimeError("native Bend source missing")
        bend_before,bend_result=run_bend(call,doc,bend_source)
        selected_result=run_selected_triangulation(call,doc)
        face_result=run_face_edits(call,doc)
        large_result=run_large_selection(call,doc)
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
        # Exercise tagged growth on the native converted cube, independently
        # of the tagless modeling fixture below.
        tagged_before=observe_result(call,editable)
        if value(call,"modeling_command",editable,"MCOMMAND_SUBDIVIDE","all",[],{
                "MDATA_SUBDIVIDE_SUB":1,"MDATA_SUBDIVIDE_SIMPLESUB":1,"MDATA_SUBDIVIDE_HYPER":False}) is not True:
            raise RuntimeError("native tagged subdivision failed")
        tagged_after=observe_result(call,editable)
        if len(tagged_after[0]["polygons"])<=len(tagged_before[0]["polygons"]):
            raise RuntimeError("tagged subdivision did not grow geometry")
        tagged_faces=value(call,"mesh_face_count",editable)
        tagged_polys=tagged_after[0]["polygons"]
        new_point=value(call,"mesh_point_slice",editable,0,1)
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
        if observe_result(call,find_named(call,doc,"Native Bend result"))!=bend_result:
            raise RuntimeError("native Bend result geometry differs after reopen")
        if observe_result(call,find_named(call,doc,"Native selected triangulation"))!=selected_result:
            raise RuntimeError("native selected triangulation differs after reopen")
        if observe_result(call,find_named(call,doc,"Native face edits"))!=face_result:
            raise RuntimeError("native face edits differ after reopen")
        if observe_result(call,find_named(call,doc,"Native large selection"))!=large_result:
            raise RuntimeError("native large selection mesh differs after reopen")
        if observe_result(call,find_named(call,doc,"Native conversion result"))!=tagged_after:
            raise RuntimeError("native tagged subdivision geometry differs after reopen")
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
        bend_source=value(call,"next_object",mesh)
        if not bend_source or observe_bend_source(call,bend_source)!=bend_before:
            raise RuntimeError("native Bend authored source differs after reopen")
        if value(call,"mesh_face_count",mesh)!=face_count or value(call,"mesh_point_count",mesh)!=point_count or value(call,"mesh_face_slice",mesh,0,face_count)!=faces or value(call,"mesh_point_slice",mesh,0,point_count)!=points or value(call,"mesh_group_slice",mesh,0,face_count)!=groups:
            raise RuntimeError("fresh process modeled geometry differs")
        if value(call,"modeling_command",mesh,"MCOMMAND_TRIANGULATE","all",[],{}) is not True:
            raise RuntimeError("reopened geometry not usable by native command")
    return {"advanced":advanced,"native_face_edits_reopen_verified":True,"native_large_selection_reuse_verified":True,
        "native_selected_triangulation_reopen_verified":True,"native_bend_evaluation_reopen_verified":True,"native_tagged_triangulation_verified":True,"native_tagged_subdivision_reopen_verified":True,"native_boolean_result_reopen_verified":True,"native_bulk_geometry_verified":True,"native_conversion_ownership_verified":True,"native_extrusion_verified":True,"native_triangulation_verified":True,
        "native_subdivision_verified":True,"native_save_reopen_geometry_verified":True,
        "fresh_process_modeling_verified":True,"scene_sha256":artifact["sha256"]}
