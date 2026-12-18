"""Small, independent public SDK fixtures for licensed headless acceptance."""
from math import pi
from capability_registry.modeling_commands import COMMANDS, ENUM_VALUES, request
from host.cinema4d.native_external_acceptance import value

def settings(symbol,**overrides):
    """Use only reviewed options. Validate each fixture before host execution."""
    result={}
    for name,kind,lo,_ in COMMANDS[symbol]["settings"]:
        if name in overrides:result[name]=overrides.pop(name)
        elif kind=="enum":result[name]=ENUM_VALUES[name][0]
        elif kind=="bool":result[name]=bool(lo)
        elif kind=="profile":result[name]=[]
        elif kind=="vector":result[name]=[0.,0.,0.]
        else:result[name]=max(0,lo)
    if overrides:raise ValueError("unregistered fixture settings")
    return result

def cases():
    # Labels also identify the expected result after a fresh process reopen.
    yield "inner","ID_MODELING_EXTRUDE_INNER_TOOL","polygon",[4],dict(
        MDATA_EXTRUDEINNER_OFFSET=8.,MDATA_EXTRUDEINNER_SUBDIVISION=2,
        MDATA_EXTRUDEINNER_PRESERVEGROUPS=True,MDATA_EXTRUDEINNER_ANGLE=pi)
    yield "inward","ID_MODELING_EXTRUDE_TOOL","polygon",[4],dict(
        MDATA_EXTRUDE_OFFSET=-10.,MDATA_EXTRUDE_SUBDIVISION=2.,
        MDATA_EXTRUDE_PRESERVEGROUPS=True,MDATA_EXTRUDE_ANGLE=pi)
    yield "bevel","ID_XBEVELTOOL","edge",[16],dict(
        MDATA_BEVEL_RADIUS=5.,MDATA_BEVEL_SUB=2.,MDATA_BEVEL_DEPTH=1.,MDATA_BEVEL_POLY_ANGLE=pi)
    yield "profile","ID_XBEVELTOOL","edge",[16],dict(
        MDATA_BEVEL_RADIUS=5.,MDATA_BEVEL_SUB=4.,MDATA_BEVEL_DEPTH=1.,MDATA_BEVEL_POLY_ANGLE=pi,
        MDATA_BEVEL_SHAPING_MODE="MDATA_BEVEL_SHAPING_MODE_USER",MDATA_BEVEL_SHAPING_SPLINE=[[0,0],[0.4,0.8],[1,1]])
    yield "edge cut","ID_MODELING_EDGECUT_TOOL","edge",[16,18],dict(
        MDATA_EDGECUT_OFFSET=0.5,MDATA_EDGECUT_SCALE=1.,MDATA_EDGECUT_SUBDIV=2.)
    yield "select all","MCOMMAND_SELECTALL","polygon",[],{}
    yield "clear","MCOMMAND_DESELECTALL","polygon",[1,2],{}
    yield "spline_lineup","MCOMMAND_SPLINE_LINEUP","all",[],{}
    yield "spline_lineup_selected","MCOMMAND_SPLINE_LINEUP","point",[1,2,3],{}
    yield "spline_equallength","MCOMMAND_SPLINE_EQUALLENGTH","all",[],{}
    yield "spline_equallength_selected","MCOMMAND_SPLINE_EQUALLENGTH","point",[1],{}
    yield "spline_equaldirection","MCOMMAND_SPLINE_EQUALDIRECTION","all",[],{}
    yield "spline_equaldirection_selected","MCOMMAND_SPLINE_EQUALDIRECTION","point",[1],{}
    yield "spline_softinterpolation","MCOMMAND_SPLINE_SOFTINTERPOLATION","all",[],{}
    yield "spline_reorder","MCOMMAND_SPLINE_REORDER","point",[2],{}
    yield "spline_breaksegment","MCOMMAND_SPLINE_BREAKSEGMENT","point",[1],{}
    yield "spline_joinsegment","MCOMMAND_SPLINE_JOINSEGMENT","point",[1, 2],{}
    yield "spline_addpoint","MCOMMAND_SPLINE_ADDPOINT","all",[],{"MDATA_SPLINE_ADDPOINTPOSITION":0.5}
    yield "spline_reverse","MCOMMAND_SPLINE_REVERSE","all",[],{}
    yield "spline_moveup","MCOMMAND_SPLINE_MOVEUP","all",[],{}
    yield "spline_movedown","MCOMMAND_SPLINE_MOVEDOWN","all",[],{}
    yield "spline_hardinterpolation","MCOMMAND_SPLINE_HARDINTERPOLATION","all",[],{}
    yield "spline_hardinterpolation_selected","MCOMMAND_SPLINE_HARDINTERPOLATION","point",[1],{}
    yield "break_phong","MCOMMAND_BREAKPHONG","edge",[16],{}
    yield "clear_phong","MCOMMAND_UNBREAKPHONG","edge",[16],{}
    yield "select_phong","MCOMMAND_PHONGTOSELECTION","edge",[],{}
    yield "hide","MCOMMAND_HIDESELECTED","polygon",[4],{}
    yield "isolate","MCOMMAND_HIDEUNSELECTED","polygon",[4],{}
    yield "invert_hidden","MCOMMAND_HIDEINVERT","polygon",[],{}
    yield "reveal","MCOMMAND_UNHIDE","polygon",[],{}
    yield "point_ring","MCOMMAND_SELECTADJACENT","point",[5],{}
    yield "mirror_points","MCOMMAND_MIRRORSELECTION","point",[4],dict(MDATA_MIRRORSELECTION_TOLERANCE=.01,MDATA_MIRRORSELECTION_PLANE=0)
    yield "to_points","MCOMMAND_SELECTPOLYTOPOINT","polygon",[4],{}
    yield "convert_faces","MCOMMAND_CONVERTSELECTION","point",[5,6,9,10],{}
    yield "to_faces","MCOMMAND_SELECTPOINTTOPOLY","point",[5,6,9,10],{}
    yield "loop","ID_MODELING_LOOP_TOOL","edge",[16],{}
    yield "ring","ID_MODELING_RING_TOOL","edge",[16],{}
    yield "center weld","ID_MODELING_WELD_TOOL","point",[5,6],{}
    yield "delete","MCOMMAND_DELETE","polygon",[4],{}
    yield "split","MCOMMAND_SPLIT","polygon",[4],{}
    yield "join","MCOMMAND_JOIN","all",[],{}
    yield "rings","ID_MODELING_BRIDGE_TOOL","edge",[0,8],dict(MDATA_BRIDGE_RESTRICT=True)
    yield "bridge","ID_MODELING_BRIDGE_TOOL","polygon",[0,1],dict(MDATA_BRIDGE_SUBDIVISION=2)
    yield "align","MCOMMAND_ALIGNNORMALS","all",[],{}
    yield "mixed","ID_MODELING_BRIDGE_TOOL","edge",[0,4],dict(MDATA_BRIDGE_RESTRICT=True,MDATA_BRIDGE_USE_SMART_BRIDGE=True)
    yield "optimize","MCOMMAND_OPTIMIZE","all",[],dict(MDATA_OPTIMIZE_UNUSEDPOINTS=True)
    yield "knife","MCOMMAND_KNIFE","all",[],dict(
        MDATA_KNIFE_P1=[125.,-20.,0.],MDATA_KNIFE_P2=[125.,320.,0.],
        MDATA_KNIFE_V1=[0.,0.,1.],MDATA_KNIFE_V2=[0.,0.,1.])
    yield "plane","ID_MODELING_KNIFE_PLANE","all",[],dict(
        MDATA_KNIFEPLANE_PLANE="MDATA_KNIFEPLANE_PLANE_YZ",MDATA_KNIFEPLANE_OFFSET=125.,
        MDATA_KNIFEPLANE_DIST=25.)
    yield "path","ID_MODELING_KNIFE_PATH","edge",[16,18],dict(
        MDATA_KNIFEPATH_OFFSET=0.5,MDATA_KNIFEPATH_DISTANCE=50.)
    yield "untriangulate","MCOMMAND_UNTRIANGULATE","all",[],dict(MDATA_UNTRIANGULATE_ANGLE_RAD=0.001)
    yield "melt","MCOMMAND_MELT","polygon",[0,1,2],{}
    yield "remove group","ID_NGON_REMOVE_MENU","all",[],{}
    yield "mirror","MCOMMAND_MIRROR","all",[],dict(
        MDATA_MIRROR_POINT=[-50.,0.,0.],MDATA_MIRROR_VECTOR=[1.,0.,0.],MDATA_MIRROR_DUPLICATE=True)
    for label,symbol in (("automatic","MCOMMAND_AUTOMATICUV"),("pack","MCOMMAND_PACKUVRASTERIZED")):
        yield label,symbol,"all",[],dict(MDATA_AUTOMATICUV_SPACING=0.02 if label=="automatic" else 0.07,
            MDATA_AUTOMATICUV_SPACINGASPECT=1.,MDATA_AUTOMATICUV_ALLOWSTRETCH=0.1)
    yield "unwrap","MCOMMAND_UVUNWRAP","all",[],dict(MDATA_UVUNWRAP_REALIGN=True)
    yield "relax","MCOMMAND_UVWELDRELAX","all",[],dict(MDATA_UVWELDRELAX_REALIGN=True)

def grid():
    points=[float(v) for y in range(4) for x in range(4) for v in (100*x,100*y,0)]
    faces=[]
    for y in range(3):
        for x in range(3):
            a=4*y+x
            faces.extend((a,a+1,a+5,a+4))
    return points,faces

def operands(label):
    points,faces=grid()
    if label=="mirror_points":points[::3]=[x-150 for x in points[::3]]
    if label=="align":faces[16:20]=reversed(faces[16:20])
    if label=="mixed":
        points=[0.,0.,0.,100.,0.,0.,50.,100.,0.,0.,0.,100.,100.,0.,100.,100.,100.,100.,0.,100.,100.]
        faces=[0,1,2,2,6,5,4,3]
    if label=="optimize":points.extend([10.,20.,30.])
    if label=="rings":
        points=[float(v) for z in (0,100) for x,y in ((0,0),(100,0),(150,50),(75,130),(0,80)) for v in (x,y,z)]
        faces=[0,1,2,3,0,3,4,4,8,7,6,5,9,8,5,5]
    if label=="bridge":
        points=[float(v) for z in (0,100) for x,y in ((0,0),(100,0),(100,100),(0,100)) for v in (x,y,z)]
        faces=[3,2,1,0,4,5,6,7]
    if label=="untriangulate":
        points=[0.,0.,0.,100.,0.,0.,150.,50.,0.,75.,130.,0.,0.,80.,0.]
        faces=[0,1,2,2,0,2,3,3,0,3,4,4]
    if label in ("automatic","pack","unwrap","relax"):
        points[3*5+2]=45.
    return points,faces

def snapshot(call,item,label):
    p=value(call,"mesh_point_count",item)
    if label.startswith("spline_"):
        if label in ("spline_lineup","spline_lineup_selected"):
            if p!=(5 if label.endswith("_selected") else 4):raise RuntimeError("spline size")
            return {"points":value(call,"mesh_point_slice",item,0,p)}
        if label in ("spline_breaksegment","spline_addpoint","spline_joinsegment"):
            if p!=(4 if label=="spline_joinsegment" else 5):raise RuntimeError("spline size")
            return {"points":value(call,"mesh_point_slice",item,0,p)}
        if p!=4:raise RuntimeError("spline count changed")
        return {"points":value(call,"mesh_point_slice",item,0,p),"handles":value(call,"spline_tangent_slice",item,0,p)}
    f=value(call,"mesh_face_count",item)
    if not (3<=p<=1365 and 1<=f<=1024):raise RuntimeError("unexpected fixture size "+label)
    result={"points":value(call,"mesh_point_slice",item,0,p),"faces":value(call,"mesh_face_slice",item,0,f),
            "groups":value(call,"mesh_group_slice",item,0,f)}
    if label in ("automatic","pack","unwrap","relax","tagged seam","projection","uv join","uv split"):
        result["uv"]=value(call,"mesh_uv_slice",item,0,f)
    if label in ("point_ring","mirror_points"):result["selected"]=value(call,"mesh_selection_slice",item,"point",0,128)
    if label in ("select all","clear"):result["selected"]=value(call,"mesh_selection_slice",item,"polygon",0,128)
    if label in ("hide","isolate","invert_hidden","reveal"):
        result["hidden"]=value(call,"mesh_selection_slice",item,"hidden_polygon",0,128)
    if label in ("to_points","to_faces","convert_faces"):
        result["selected"]=value(call,"mesh_selection_slice",item,"point" if label=="to_points" else "polygon",0,128)
    if label.endswith("_phong"):
        result["breaks"]=value(call,"mesh_selection_slice",item,"phong_break",0,128)
        result["edges"]=value(call,"mesh_selection_slice",item,"edge",0,128)
    if label in ("loop","ring"):result["edges"]=value(call,"mesh_selection_slice",item,"edge",0,128)
    return result

def verify_case(label,before,after):
    p,f=before
    if label=="spline_lineup_selected":
        from math import isfinite
        xyz=after["points"]
        if (len(xyz)!=15 or not all(isfinite(x) for x in xyz) or xyz[:6]!=p[:6] or xyz[9:]!=p[9:] or
            abs(xyz[6])>1e-5 or abs(xyz[8])>1e-5 or not 0<xyz[7]<100 or xyz==p):
            raise RuntimeError("selected lineup geometry")
        return
    if label in ("spline_equallength_selected","spline_equaldirection_selected","spline_hardinterpolation_selected"):
        from math import hypot,isclose,isfinite
        h=after["handles"]
        if after["points"]!=p or len(h)!=len(f) or h[:6]!=f[:6] or h[12:]!=f[12:] or h==f or not all(isfinite(v) for v in h):
            raise RuntimeError("selected tangent scope")
        if label=="spline_hardinterpolation_selected":
            if h[6:12]!=[0.]*6:raise RuntimeError("selected hard interpolation")
        else:
            a,b=hypot(*h[6:9]),hypot(*h[9:12])
            if not a or not b:raise RuntimeError("missing selected tangent")
            if label=="spline_equallength_selected":
                if not isclose(a,b,rel_tol=1e-7):raise RuntimeError("selected tangent length")
            elif not isclose(sum(x*y for x,y in zip(h[6:9],h[9:12])),-a*b,rel_tol=1e-7):
                raise RuntimeError("selected tangent direction")
        return
    if label=="spline_lineup":
        from math import isfinite
        xyz=after["points"]
        if (len(xyz)!=12 or not all(isfinite(x) for x in xyz) or
            xyz[:3]!=p[:3] or xyz[-3:]!=p[-3:] or xyz==p or
            any(abs(xyz[i])>1e-5 for i in (3,5,6,8)) or not 0<xyz[4]<xyz[7]<100):
            raise RuntimeError("spline lineup geometry")
        return
    if label.startswith("spline_"):
        if label in ("spline_breaksegment","spline_addpoint","spline_joinsegment"):
            expected=p
            if label=="spline_breaksegment":expected=p[:6]+p[3:]
            if label=="spline_addpoint":expected=p[:6]+[85.,40.,0.]+p[6:]
            if after!={"points":expected}:raise RuntimeError("spline coordinates "+label)
            return
        if label in ("spline_equallength","spline_equaldirection","spline_softinterpolation"):
            from math import hypot,isclose
            if p!=after["points"] or f==after["handles"]:raise RuntimeError("spline tangent update "+label)
            for i in (6,12):
                left,right=after["handles"][i:i+3],after["handles"][i+3:i+6]
                a,b=hypot(*left),hypot(*right)
                if not a or not b:raise RuntimeError("missing tangent")
                if label=="spline_equallength":
                    if not isclose(a,b,rel_tol=1e-7):raise RuntimeError("tangent length")
                elif not isclose(sum(x*y for x,y in zip(left,right)),-a*b,rel_tol=1e-7):
                    raise RuntimeError("tangent direction")
            return
        order={"spline_reorder":[2,3,0,1],"spline_reverse":[3,2,1,0],"spline_moveup":[1,2,3,0],"spline_movedown":[3,0,1,2],
               "spline_hardinterpolation":[0,1,2,3]}[label]
        expected=[v for i in order for v in p[3*i:3*i+3]]
        handles=[]
        for i in order:
            pair=f[6*i:6*i+6]
            handles.extend(pair[3:]+pair[:3] if label=="spline_reverse" else pair)
        if label=="spline_hardinterpolation":handles=[0.]*24
        if after!={"points":expected,"handles":handles}:raise RuntimeError("spline remapping "+label)
        return
    pts,faces=after["points"],after["faces"]
    checks={
        "point_ring":after.get("selected",{}).get("indices")==[1,4,5,6,9] and pts==p and faces==f,
        "mirror_points":after.get("selected",{}).get("indices")==[7] and pts==p and faces==f,
        "to_points":after.get("selected",{}).get("indices")==[5,6,9,10] and pts==p and faces==f,
        "convert_faces":after.get("selected",{}).get("indices")==[4] and pts==p and faces==f,
        "to_faces":after.get("selected",{}).get("indices")==[4] and pts==p and faces==f,
        "select all":after.get("selected",{}).get("indices")==list(range(9)) and pts==p and faces==f,
        "clear":after.get("selected",{}).get("indices")==[] and pts==p and faces==f,
        "delete":len(faces)==len(f)-4,
        "align":pts==p and faces!=f and len(faces)==len(f),
        "mixed":pts[:len(p)]==p and len(faces)>len(f),
        "optimize":pts==p[:-3] and faces==f,
        "split":len(pts)==12 and len(faces)==4,
        "join":len(pts)==2*len(p) and len(faces)==2*len(f) and max(pts[2::3])==200.,
        "rings":pts==p and len(faces)==len(f)+20,
        "bridge":len(pts)==48 and len(faces)==56,
        "center weld":len(pts)==len(p)-3,
        "target weld":len(pts)==len(p)-3 and p[18:21] in [pts[i:i+3] for i in range(0,len(pts),3)],
        "mirror":len(pts)==2*len(p) and len(faces)==2*len(f) and min(pts[0::3])==-400.,
        "inward":min(pts[2::3])<0 and len(faces)>len(f),
        "remove group":pts==p and faces==f and len(set(after["groups"]))==len(f)//4,
    }
    if label in ("hide","isolate","invert_hidden","reveal"):
        expected={"hide":[4],"isolate":[i for i in range(9) if i!=4],"invert_hidden":list(range(9)),"reveal":[]}
        valid=pts==p and faces==f and after["hidden"]["indices"]==expected[label]
    elif label.endswith("_phong"):
        # Face 4 side 0 shares face 1 side 2 on the fixture grid.
        valid=(pts==p and faces==f and after["edges"]["indices"]==[6] and
               after["breaks"]["indices"]==([] if label=="clear_phong" else [6]))
    elif label in ("loop","ring"):
        valid=pts==p and faces==f and after["edges"]["count"]>1
    elif label in ("untriangulate","melt"):
        valid=pts==p and faces==f and len(set(after["groups"]))<len(f)//4
    elif label=="patch":
        valid=pts==p and len(faces)>len(f) and len(set(after["groups"]))==len(f)//4+1
    elif label in ("uv join","uv split"):
        expected=18 if label=="uv join" else 1
        valid=len(faces)==4*expected and len(after["uv"])==12*expected and any(after["uv"])
    elif label=="tagged seam":
        valid=len(pts)>len(p) and len(faces)==len(f) and len(after["uv"])==3*len(f)
    elif "uv" in after:
        valid=pts==p and faces==f and len(after["uv"])==3*len(f) and any(after["uv"])
    else:
        valid=checks.get(label,len(pts)>len(p) and len(faces)>=len(f))
    if not valid:raise RuntimeError("advanced modeling observation differs for "+label)

def run_cases(call,doc):
    results={}
    def insert(owned,parent=None):
        return value(call,"insert_object",doc,owned,parent,None,False,True)
    def command(mesh,symbol,mode="all",selection=None,**options):
        indices=selection or []
        params=settings(symbol,**options)
        request(symbol,mode,indices,params)
        return value(call,"modeling_command",mesh,symbol,mode,indices,params)
    def record(label,mesh,original):
        call("set_name",mesh,"Advanced "+label,True)
        observed=snapshot(call,mesh,label)
        verify_case(label,original,observed)
        results[label]=observed
    for label,symbol,mode,indices,options in cases():
        if label.startswith("spline_"):
            xyz=[0.,0.,0.,80.,0.,0.,90.,80.,0.,0.,100.,0.]
            handles=[float(v) for i in range(1,5) for v in (-i,0,0,i,0,0)]
            if label.startswith("spline_equallength"):handles[9]=5.
            if label.startswith("spline_equaldirection"):handles[10]=3.
            if label=="spline_softinterpolation":handles=[0.]*24
            if label=="spline_lineup":xyz[4]=20.
            if label=="spline_lineup_selected":xyz=[-20.,-20.,0.,0.,0.,0.,80.,40.,0.,0.,100.,0.,20.,120.,0.]
            linear=label in ("spline_breaksegment","spline_addpoint","spline_joinsegment","spline_lineup","spline_lineup_selected")
            profile=dict(points=xyz,segments=[dict(count=len(xyz)//3,closed=label=="spline_reorder")])
            if label=="spline_joinsegment":profile["segments"]=[dict(count=2,closed=False)]*2
            if not linear:profile["handles"]=handles
            item=insert(value(call,"alloc_spline",doc,profile,"LINEAR" if linear else "BEZIER"))
            if command(item,symbol,mode,indices,**options) is not True:raise RuntimeError(label)
            record(label,item,(xyz,handles))
            continue
        p,f=operands(label)
        def allocate():
            return value(call,"alloc_polygon",doc,len(p)//3,len(f)//4,p,f)
        if label=="join":
            mesh=insert(value(call,"alloc_object",doc,"Onull"))
            insert(allocate(),mesh)
            child=insert(allocate(),mesh)
            call("set_pos",child,[0.,0.,200.])
        else:mesh=insert(allocate())
        if label in ("clear_phong","select_phong"):command(mesh,"MCOMMAND_BREAKPHONG","edge",[16])
        if label=="reveal":command(mesh,"MCOMMAND_HIDESELECTED","polygon",[4])
        if label=="remove group":command(mesh,"MCOMMAND_MELT","polygon",[0,1,2])
        if label in ("pack","unwrap","relax"):
            command(mesh,"MCOMMAND_AUTOMATICUV",MDATA_AUTOMATICUV_SPACING=0.02,MDATA_AUTOMATICUV_SPACINGASPECT=1.)
        result=command(mesh,symbol,mode,indices,**options)
        if label in ("split","join"):mesh=insert(result)
        elif label in ("point_ring","mirror_points"):
            if result!=([7] if label=="mirror_points" else [1,4,5,6,9]):raise RuntimeError("point selection differs")
        elif label=="select_phong":
            if result!=[6]:raise RuntimeError("wrong Phong edge")
        elif label in ("to_points","to_faces","convert_faces"):
            if result!=([5,6,9,10] if label=="to_points" else [4]):raise RuntimeError("selection conversion differs")
        elif label in ("select all","clear"):
            if result!=(list(range(9)) if label=="select all" else []):raise RuntimeError("selection membership differs")
        elif label in ("loop","ring"):
            if type(result) is not list or len(result)<2:raise RuntimeError("missing native edge path")
        elif result is not True:raise RuntimeError("native command failed for "+label)
        record(label,mesh,(p,f))
        if label=="automatic":
            seam=insert(allocate())
            command(seam,"MCOMMAND_AUTOMATICUV",**options)
            command(seam,"MCOMMAND_REVERSENORMALS","polygon",[4])
            command(seam,"MCOMMAND_DISCONNECT","polygon",[4],MDATA_DISCONNECT_PRESERVEGROUPS=True)
            record("tagged seam",seam,(p,f))
    p,f=grid()
    mesh=insert(value(call,"alloc_polygon",doc,16,9,p,f))
    if value(call,"mesh_weld_points",mesh,5,6) is not True:raise RuntimeError("target weld failed")
    record("target weld",mesh,(p,f))
    mesh=insert(value(call,"alloc_polygon",doc,16,9,p,f))
    if value(call,"mesh_project_uv",mesh,"TEXTURETAG_PROJECTION_FLAT",[150.,150.,0.],[0.,0.,0.],[150.,150.,150.]) is not True:
        raise RuntimeError("native projection failed")
    record("projection",mesh,(p,f))
    part=insert(command(mesh,"MCOMMAND_SPLIT","polygon",[4]))
    record("uv split",part,(p,f))
    parent=insert(value(call,"alloc_object",doc,"Onull"))
    for z in (0.,200.):
        child=insert(value(call,"alloc_polygon",doc,16,9,p,f),parent)
        call("set_pos",child,[0.,0.,z])
        if not value(call,"mesh_project_uv",child,"TEXTURETAG_PROJECTION_FLAT",[150.,150.,0.],[0.,0.,0.],[150.,150.,150.]):
            raise RuntimeError("join projection failed")
    record("uv join",insert(command(parent,"MCOMMAND_JOIN")),(p,f))
    # Five loose points next to a source triangle. The kernel chooses how to
    # tessellate the pentagon, the observer checks the authored boundary.
    p=[-50.,0.,0.,-25.,0.,0.,-25.,25.,0.,*operands("untriangulate")[0]]
    f=[0,1,2,2]
    mesh=insert(value(call,"alloc_polygon",doc,8,1,p,f))
    if value(call,"mesh_create_ngon",mesh,[3,4,5,6,7]) is not True:
        raise RuntimeError("native N-gon creation failed")
    record("patch",mesh,(p,f))
    return results

def check_reopen(call,doc,expected):
    # Walk roots once to stay within the scene sequence limit.
    remaining=set(expected)
    item=value(call,"first_object",doc)
    while item:
        name=value(call,"get_name",item)
        if name.startswith("Advanced "):
            label=name[len("Advanced "):]
            if label not in remaining or snapshot(call,item,label)!=expected[label]:
                raise RuntimeError("advanced modeling reopen mismatch "+label)
            remaining.remove(label)
        item=value(call,"next_object",item)
    if remaining:raise RuntimeError("missing advanced modeling result "+min(remaining))
