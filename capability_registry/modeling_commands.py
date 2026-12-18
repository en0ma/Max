"""Documented public SendModelingCommand settings, not creative wrappers.

A command policy supplies native symbols, modes, typed settings and bounded
postconditions. It is deliberately separate from discovery of arbitrary IDs.
Native execution contracts are independently verified by the document owner.
"""
import math

MAX_INDEX = 2**31 - 1
COMPONENT_MODES = ("polygon", "point", "edge", "ngon")
SELECTION_POSTS = ("selection_all", "selection_none", "selection_inverse", "selection_path", "selection_grow", "selection_shrink", "selection_connected","selection_convert","selection_phong","selection_neighbors")

# SDK symbols are resolved by the C++ compiler, not copied numeric IDs.
# Every setting is explicit to avoid inheriting GUI preferences.
ENUM_VALUES={
    "MDATA_SUBDIVIDE_PATTERN":("MDATA_SUBDIVIDE_PATTERN_CATMULL_CLARK", "MDATA_SUBDIVIDE_PATTERN_LOOP", "MDATA_SUBDIVIDE_PATTERN_OPPOSITE"),
    "MDATA_KNIFEPATH_OFFSET_MODE":("MDATA_KNIFEPATH_OFFSET_MODE_PROPORTIONAL", "MDATA_KNIFEPATH_OFFSET_MODE_EDGEDISTANCE"),
    "MDATA_KNIFEPATH_MODE":("MDATA_KNIFEPATH_MODE_LOOP", "MDATA_KNIFEPATH_MODE_PATH"),
    "MDATA_KNIFEPLANE_PLANE":("MDATA_KNIFEPLANE_PLANE_XY", "MDATA_KNIFEPLANE_PLANE_YZ", "MDATA_KNIFEPLANE_PLANE_XZ"),
    "MDATA_KNIFEPLANE_PLANE_MODE":("MDATA_KNIFEPLANE_PLANE_MODE_LOCAL", "MDATA_KNIFEPLANE_PLANE_MODE_WORLD"),
    "MDATA_KNIFEPLANE_MODE":("MDATA_KNIFEPLANE_MODE_ALL", "MDATA_KNIFEPLANE_MODE_SPLIT"),
    "MDATA_BEVEL_MASTER_MODE":("MDATA_BEVEL_MASTER_MODE_CHAMFER","MDATA_BEVEL_MASTER_MODE_SOLID",),
    "MDATA_BEVEL_OFFSET_MODE":("MDATA_BEVEL_OFFSET_MODE_FIXED", "MDATA_BEVEL_OFFSET_MODE_RADIAL", "MDATA_BEVEL_OFFSET_MODE_PROPORTIONAL"),
    "MDATA_BEVEL_SHAPING_MODE":("MDATA_BEVEL_SHAPING_MODE_ROUND","MDATA_BEVEL_SHAPING_MODE_USER"),
    "MDATA_BEVEL_MITERING":("MDATA_BEVEL_MITERING_DEFAULT", "MDATA_BEVEL_MITERING_UNIFORM", "MDATA_BEVEL_MITERING_RADIAL", "MDATA_BEVEL_MITERING_PATCH"),
    "MDATA_BEVEL_CORNER_ENDING":("MDATA_BEVEL_CORNER_ENDING_DEFAULT", "MDATA_BEVEL_CORNER_ENDING_EXTEND", "MDATA_BEVEL_CORNER_ENDING_INSET"),
    "MDATA_BEVEL_PROUNDING_TYPE":("MDATA_BEVEL_PROUNDING_TYPE_FLAT", "MDATA_BEVEL_PROUNDING_TYPE_FULL", "MDATA_BEVEL_PROUNDING_TYPE_CONVEX"),
    "MDATA_EDGECUT_NGONMODE":("MDATA_EDGECUT_NGONMODE_NONE", "MDATA_EDGECUT_NGONMODE_ALL", "MDATA_EDGECUT_NGONMODE_CORNER"),
}

AUTOMATIC_UV=(
    ("MDATA_AUTOMATICUV_TAGINDEX","int",0,0),
    ("MDATA_AUTOMATICUV_OVERLAPIDENTICAL","bool",0,1),
    ("MDATA_AUTOMATICUV_OVERLAPMIRRORED","bool",0,1),
    ("MDATA_AUTOMATICUV_SPACING","real",0,1),
    ("MDATA_AUTOMATICUV_USENORMALS","bool",0,1),
    ("MDATA_AUTOMATICUV_SPACINGASPECT","real",0.01,100),
    ("MDATA_AUTOMATICUV_FORCESEAMS","bool",0,1),
    ("MDATA_AUTOMATICUV_ALLOWSTRETCH","real",0,0.5),
    ("MDATA_AUTOMATICUV_MERGEMULTIOBJECT","bool",0,0),
)

COMMANDS={
    "MCOMMAND_AUTOMATICUV":{"modes":("all",),"settings":AUTOMATIC_UV,"post":"uv"},
    "MCOMMAND_PACKUVRASTERIZED":{"modes":("all",),"settings":AUTOMATIC_UV,"post":"uv"},
    "MCOMMAND_UVUNWRAP":{"modes":("all","polygon"),"settings":(
        ("MDATA_UVUNWRAP_POLYGON","bool",0,1),
        ("MDATA_UVUNWRAP_PIN","bool",0,0),
        ("MDATA_UVUNWRAP_REALIGN","bool",0,1),
    ),"post":"uv"},
    "MCOMMAND_UVWELDRELAX":{"modes":("all","polygon"),"settings":(
        ("MDATA_UVWELDRELAX_POLYGON","bool",0,1),
        ("MDATA_UVWELDRELAX_PIN","bool",0,0),
        ("MDATA_UVWELDRELAX_REALIGN","bool",0,1),
    ),"post":"uv"},
    "MCOMMAND_MELT":{"modes":("polygon",),"settings":(),"post":"ngon_merge"},
    "ID_NGON_REMOVE_MENU":{"modes":("all",),"settings":(),"post":"ngon_remove"},
    "MCOMMAND_MIRROR":{"modes":("all",),"settings":(
        ("MDATA_MIRROR_POINT","vector",-1e7,1e7),
        ("MDATA_MIRROR_VECTOR","vector",-1,1),
        ("MDATA_MIRROR_DUPLICATE","bool",0,1),
        ("MDATA_MIRROR_SNAPPOINTS","bool",0,0),
        ("MDATA_MIRROR_WELD","bool",0,0),
        ("MDATA_MIRROR_SELECTIONS","bool",0,0),
        ("MDATA_MIRROR_ONPLANE","bool",0,0),
        ("MDATA_MIRROR_TOLERANCE","real",0,0),
    ),"post":"mirror"},
    "ID_MODELING_KNIFE_PLANE":{"modes":("all","polygon"),"settings":(
        ("MDATA_KNIFEPLANE_MODE","enum",0,1),
        ("MDATA_KNIFEPLANE_PLANE_MODE","enum",0,1),
        ("MDATA_KNIFEPLANE_PLANE","enum",0,2),
        ("MDATA_KNIFEPLANE_PIVOT_POSITION","vector",-1e7,1e7),
        ("MDATA_KNIFEPLANE_PIVOT_ROTATION","vector",-math.tau,math.tau),
        ("MDATA_KNIFEPLANE_OFFSET","real",-1e7,1e7),
        ("MDATA_KNIFEPLANE_CONUT","int",1,16),
        ("MDATA_KNIFEPLANE_DIST","real",0.001,1e7),
        ("MDATA_KNIFEPLANE_SELECTED","bool",0,1),
        ("MDATA_KNIFEPLANE_SELECT_CUT","bool",0,1),
        ("MDATA_KNIFEPLANE_CUTPOLYS","bool",1,1),
    ),"post":"growth"},
    "ID_MODELING_KNIFE_PATH":{"modes":("edge",),"settings":(
        ("MDATA_KNIFEPATH_MODE","enum",0,1),
        ("MDATA_KNIFEPATH_OFFSET_MODE","enum",0,1),
        ("MDATA_KNIFEPATH_OFFSET","real",0.001,0.999),
        ("MDATA_KNIFEPATH_DISTANCE","real",0.001,1e7),
        ("MDATA_KNIFEPATH_CUT_NUMBER","int",1,16),
        ("MDATA_KNIFEPATH_SELECTED","bool",1,1),
        ("MDATA_KNIFEPATH_SELECT_CUT","bool",0,1),
        ("MDATA_KNIFEPATH_CUTPOLYS","bool",1,1),
        ("MDATA_KNIFEPATH_PRESERVE_CURVATURE","bool",0,1),
    ),"post":"growth"},
    "MCOMMAND_KNIFE":{"modes":("all","polygon"),"settings":(
        ("MDATA_KNIFE_P1","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_V1","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_P2","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_V2","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_ANGLE","real",-1.7976931348623157e+308,1.7976931348623157e+308),
    ),"post":"growth"},
    "MCOMMAND_TRIANGULATE":{"modes":("all","polygon"),"settings":(),"post":"triangles"},
    "MCOMMAND_SUBDIVIDE":{"modes":("all","polygon","ngon"),"settings":(
        ("MDATA_SUBDIVIDE_SUB","int",1,5),
        ("MDATA_SUBDIVIDE_SIMPLESUB","int",1,16),
        ("MDATA_SUBDIVIDE_HYPER","bool",0,1),
        ("MDATA_SUBDIVIDE_PATTERN","enum",0,2),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_TOOL":{"modes":("polygon","ngon"),"settings":(
        ("MDATA_EXTRUDE_OFFSET","real",-1000,1000),
        ("MDATA_EXTRUDE_VARIANCE","real",0,0),
        ("MDATA_EXTRUDE_SUBDIVISION","real",0,32),
        ("MDATA_EXTRUDE_CREATENGONS","bool",0,1),
        ("MDATA_EXTRUDE_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDE_CREATECAPS","bool",0,1),
        ("MDATA_EXTRUDE_ANGLE","real",0,3.141592653589793),
        ("MDATA_EXTRUDE_BEVEL","real",0,100),
        ("MDATA_EXTRUDE_BEVEL_VARIANCE","real",0,0),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_INNER_TOOL":{"modes":("polygon","ngon"),"settings":(
        ("MDATA_EXTRUDEINNER_OFFSET","real",-1000,1000),
        ("MDATA_EXTRUDEINNER_VARIANCE","real",0,0),
        ("MDATA_EXTRUDEINNER_SUBDIVISION","int",0,32),
        ("MDATA_EXTRUDEINNER_CREATENGONS","bool",0,1),
        ("MDATA_EXTRUDEINNER_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDEINNER_ANGLE","real",0,3.141592653589793),
    ),"post":"growth"},
    "MCOMMAND_UNTRIANGULATE":{"modes":("all",),"settings":(
        ("MDATA_UNTRIANGULATE_ANGLE","bool",1,1),
        ("MDATA_UNTRIANGULATE_NGONS","bool",1,1),
        ("MDATA_UNTRIANGULATE_ANGLE_RAD","real",0.0001,math.pi),
    ),"post":"ngon_merge"},
    "ID_MODELING_LOOP_TOOL":{"modes":("edge",),"settings":(
        ("MDATA_LOOP_SEL_STOP_AT_SELECTIONS","bool",0,1),
        ("MDATA_LOOP_SEL_STOP_AT_NON_QUADS","bool",0,1),
        ("MDATA_LOOP_SEL_STOP_AT_POLES","bool",0,1),
    ),"post":"selection_path"},
    "ID_MODELING_RING_TOOL":{"modes":("edge",),"settings":(
        ("MDATA_RING_SEL_STOP_AT_SELECTIONS","bool",0,1),
        ("MDATA_RING_SEL_STOP_AT_NON_QUADS","bool",0,1),
        ("MDATA_RING_SEL_STOP_AT_POLES","bool",0,1),
    ),"post":"selection_path"},
    "MCOMMAND_SELECTALL":{"modes":COMPONENT_MODES,"settings":(),"post":"selection_all"},
    "MCOMMAND_DESELECTALL":{"modes":COMPONENT_MODES,"settings":(),"post":"selection_none"},
    "MCOMMAND_SELECTINVERSE":{"modes":COMPONENT_MODES,"settings":(),"post":"selection_inverse"},
    "MCOMMAND_SELECTGROW":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_grow"},
    "MCOMMAND_SELECTSHRINK":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_shrink"},
    "MCOMMAND_CONVERTSELECTION":{"modes":("point",),"settings":(),"post":"selection_convert"},
    "MCOMMAND_SELECTPOINTTOPOLY":{"modes":("point",),"settings":(),"post":"selection_convert"},
    "MCOMMAND_SELECTPOLYTOPOINT":{"modes":("polygon",),"settings":(),"post":"selection_convert"},
    "MCOMMAND_SPLINE_LINEUP":{"modes":("all","point"),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_EQUALLENGTH":{"modes":("all","point"),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_EQUALDIRECTION":{"modes":("all","point"),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_SOFTINTERPOLATION":{"modes":("all",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_REORDER":{"modes":("point",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_BREAKSEGMENT":{"modes":("point",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_JOINSEGMENT":{"modes":("point",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_ADDPOINT":{"modes":("all",),"settings":(("MDATA_SPLINE_ADDPOINTPOSITION","real",0.000001,0.999999),),"post":"spline_order"},
    "MCOMMAND_SPLINE_REVERSE":{"modes":("all",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_MOVEUP":{"modes":("all",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_MOVEDOWN":{"modes":("all",),"settings":(),"post":"spline_order"},
    "MCOMMAND_SPLINE_HARDINTERPOLATION":{"modes":("all","point"),"settings":(),"post":"spline_order"},
    "MCOMMAND_BREAKPHONG":{"modes":("edge",),"settings":(),"post":"phong"},
    "MCOMMAND_UNBREAKPHONG":{"modes":("edge",),"settings":(),"post":"phong"},
    "MCOMMAND_PHONGTOSELECTION":{"modes":("edge",),"settings":(),"post":"selection_phong"},
    "MCOMMAND_HIDESELECTED":{"modes":("polygon","point"),"settings":(),"post":"visibility"},
    "MCOMMAND_HIDEUNSELECTED":{"modes":("polygon","point"),"settings":(),"post":"visibility"},
    "MCOMMAND_HIDEINVERT":{"modes":("polygon","point"),"settings":(),"post":"visibility"},
    "MCOMMAND_UNHIDE":{"modes":("polygon","point"),"settings":(),"post":"visibility"},
    "MCOMMAND_SELECTADJACENT":{"modes":("point",),"settings":(),"post":"selection_neighbors"},
    "MCOMMAND_MIRRORSELECTION":{"modes":("point",),"settings":(
        ("MDATA_MIRRORSELECTION_TOLERANCE","real",0.000001,100),
        ("MDATA_MIRRORSELECTION_PLANE","int",0,2),
    ),"post":"selection_neighbors"},
    "MCOMMAND_SELECTCONNECTED":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_connected"},
    "MCOMMAND_DISCONNECT":{"modes":("polygon",),"settings":(
        ("MDATA_DISCONNECT_PRESERVEGROUPS","bool",0,1),
    ),"post":"disconnect"},
    "MCOMMAND_ALIGNNORMALS":{"modes":("all",),"settings":(
        ("MDATA_ALIGNNORMALS_USERNORMALS","bool",0,0),
    ),"post":"align_normals"},
    "MCOMMAND_REVERSENORMALS":{"modes":("all","polygon"),"settings":(
        ("MDATA_REVERSENORMALS_USERNORMALS","bool",0,1),
    ),"post":"reverse_normals"},
    "MCOMMAND_DELETE":{"modes":("point","polygon"),"settings":(),"post":"shrink"},
    "MCOMMAND_SPLIT":{"modes":("polygon",),"settings":(("MDATA_SPLIT_KEEPPOLYGONS","bool",1,1),),"post":"detached_polygon"},
    "MCOMMAND_JOIN":{"modes":("all",),"settings":(("MDATA_JOIN_MERGE_SELTAGS","bool",0,0),),"post":"detached_polygon"},
    "MCOMMAND_MAKEEDITABLE":{"modes":("all",),"settings":(),"post":"detached_polygon"},
    "MCOMMAND_CURRENTSTATETOOBJECT":{"modes":("all",),"settings":(
        ("MDATA_CURRENTSTATETOOBJECT_INHERITANCE","bool",0,0),
        ("MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION","bool",0,0),
        ("MDATA_CURRENTSTATETOOBJECT_NOGENERATE","bool",0,0),
        ("MDATA_CURRENTSTATETOOBJECT_LOD","real",1,1),
    ),"post":"detached_polygon"},
    "ID_XBEVELTOOL":{"modes":("edge","point","polygon"),"settings":(
        ("MDATA_BEVEL_MASTER_MODE","enum",0,1),
        ("MDATA_BEVEL_OFFSET_MODE","enum",0,2),
        ("MDATA_BEVEL_RADIUS","real",0.001,100),
        ("MDATA_BEVEL_SUB","real",0,16),
        ("MDATA_BEVEL_DEPTH","real",-1,1),
        ("MDATA_BEVEL_LIMIT","bool",1,1),
        ("MDATA_BEVEL_EXTRUSION","real",-100,100),
        ("MDATA_BEVEL_POLY_ANGLE","real",0,3.141592653589793),
        ("MDATA_BEVEL_GROUP","bool",0,1),
        ("MDATA_BEVEL_SHAPING_MODE","enum",0,1),
        ("MDATA_BEVEL_SHAPING_TENSION","real",-1,1),
        ("MDATA_BEVEL_MITERING","enum",0,3),
        ("MDATA_BEVEL_CORNER_ENDING","enum",0,2),
        ("MDATA_BEVEL_PROUNDING_TYPE","enum",0,2),
        ("MDATA_BEVEL_CORNER_NGON","bool",0,1),
        ("MDATA_BEVEL_ROUNDING_NGON","bool",0,1),
        ("MDATA_BEVEL_SELECTION_PHONG_BREAK","bool",0,0),
        ("MDATA_BEVEL_SELECTION_PHONG_BREAK_M","bool",0,0),
        ("MDATA_BEVEL_SHAPING_SPLINE","profile",2,32),
    ),"post":"growth"},
    "ID_MODELING_WELD_TOOL":{"modes":("point",),"settings":(
        ("MDATA_WELD_TOPOINT","bool",0,0),
        ("MDATA_WELD_VISIBLE","bool",0,0),
    ),"post":"weld"},
    "ID_MODELING_EDGECUT_TOOL":{"modes":("edge",),"settings":(
        ("MDATA_EDGECUT_OFFSET","real",0.001,0.999),
        ("MDATA_EDGECUT_SCALE","real",0.001,1),
        ("MDATA_EDGECUT_SUBDIV","real",1,32),
        ("MDATA_EDGECUT_CREATENGONS","bool",0,1),
        ("MDATA_EDGECUT_NGONMODE","enum",0,2),
    ),"post":"point_growth"},
    "ID_MODELING_BRIDGE_TOOL":{"modes":("polygon","edge"),"settings":(
        ("MDATA_BRIDGE_SUBDIVISION","int",0,16),
        ("MDATA_BRIDGE_KEEP_POLYGONS","bool",1,1),
        ("MDATA_BRIDGE_RESTRICT","bool",0,1),
        ("MDATA_BRIDGE_USE_SMART_BRIDGE","bool",0,1),
        ("MDATA_BRIDGE_REVERSE","bool",0,1),
        ("MDATA_BRIDGE_SPIN_STEPS","int",-4,4),
    ),"post":"bridge"},
    "MCOMMAND_OPTIMIZE":{"modes":("all",),"settings":(
        ("MDATA_OPTIMIZE_TOLERANCE","real",0,100),
        ("MDATA_OPTIMIZE_POINTS","bool",0,1),
        ("MDATA_OPTIMIZE_POLYGONS","bool",0,1),
        ("MDATA_OPTIMIZE_UNUSEDPOINTS","bool",0,1),
    ),"post":"non_growth"},
}

def request(command,mode,selection,settings):
    if type(command) is not str or command not in COMMANDS:raise ValueError("unsupported public modeling command")
    row=COMMANDS[command]
    if type(mode) is not str or mode not in row["modes"]:
        raise ValueError("invalid modeling mode")
    if command in ("MCOMMAND_PHONGTOSELECTION","MCOMMAND_HIDEINVERT","MCOMMAND_UNHIDE"):
        if selection!=[] or settings!={}:raise ValueError("command takes empty operands")
        return []
    current = type(selection) is str and selection == "current"
    if current:
        if mode == "all" or row["post"] in ("selection_path", "bridge"):
            raise ValueError("explicit ordered modeling operands required")
    elif type(selection) is not list or len(selection)>4096 or not all(
        type(i) is int and 0<=i<=MAX_INDEX for i in selection) or len(set(selection))!=len(selection):
        raise ValueError("invalid modeling selection")
    if (mode=="all" and selection) or (mode!="all" and not selection and row["post"] not in ("selection_all","selection_none","selection_inverse")):
        raise ValueError("explicit component selection required")
    if row["post"]=="spline_order" and mode=="point":
        if command=="MCOMMAND_SPLINE_LINEUP":
            if current or len(selection)<3 or any(b!=a+1 for a,b in zip(selection,selection[1:])):
                raise ValueError("Line Up requires contiguous ordered knots")
        elif command in ("MCOMMAND_SPLINE_EQUALLENGTH","MCOMMAND_SPLINE_EQUALDIRECTION","MCOMMAND_SPLINE_HARDINTERPOLATION"):
            if current or len(selection)!=1:raise ValueError("explicit single knot required")
        else:
            required=2 if command=="MCOMMAND_SPLINE_JOINSEGMENT" else 1
            if current or len(selection)!=required or 0 in selection:raise ValueError("explicit spline knot indices required")
    if row["post"]=="weld" and not current and len(selection)<2:raise ValueError("weld needs at least two distinct points")
    if row["post"]=="selection_path" and len(selection)!=1:raise ValueError("loop/ring requires one seed edge")
    if row["post"]=="bridge" and len(selection)!=2:raise ValueError("bridge requires two ordered face indices or boundary edge seeds")
    if command=="ID_XBEVELTOOL" and type(settings) is dict and "MDATA_BEVEL_SHAPING_SPLINE" not in settings:
        settings={**settings,"MDATA_BEVEL_SHAPING_SPLINE":[]}
    if command=="MCOMMAND_SUBDIVIDE" and type(settings) is dict and "MDATA_SUBDIVIDE_PATTERN" not in settings:
        settings={**settings,"MDATA_SUBDIVIDE_PATTERN":"MDATA_SUBDIVIDE_PATTERN_CATMULL_CLARK"}
    if type(settings) is not dict or set(settings)!={s[0] for s in row["settings"]}:
        raise ValueError("explicit public modeling settings required")
    values=[]
    for name,kind,lo,hi in row["settings"]:
        v=settings[name]
        if kind=="profile":
            custom=settings["MDATA_BEVEL_SHAPING_MODE"]=="MDATA_BEVEL_SHAPING_MODE_USER"
            if type(v) is not list or (not custom and v) or (custom and not lo<=len(v)<=hi):
                raise ValueError("custom bevel requires 2 to 32 knots")
            values.append(float(len(v)))
            previous=-1.
            for pair in v:
                if (type(pair) is not list or len(pair)!=2 or
                    any(type(x) not in (int,float) or not 0<=x<=1 for x in pair) or pair[0]<=previous):
                    raise ValueError("normalized bevel knots must have increasing X")
                previous=pair[0]
                values.extend(map(float,pair))
            if custom and (v[0][0]!=0 or v[-1][0]!=1):raise ValueError("bevel profile must span X from 0 to 1")
            continue
        if kind=="vector":
            if type(v) is not list or len(v)!=3 or not all(type(x) in (int,float) and lo<=x<=hi and math.isfinite(x) for x in v):
                raise ValueError("invalid modeling vector "+name)
            values.extend(float(x) for x in v)
            continue
        if kind=="enum":
            choices=ENUM_VALUES[name]
            if type(v) is not str or v not in choices:raise ValueError("unsupported public modeling enum "+name)
            values.append(float(choices.index(v)))
            continue
        if (kind=="bool" and type(v) is not bool or kind=="int" and type(v) is not int or
            kind=="real" and (type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v)) or not lo<=v<=hi):
            raise ValueError("invalid modeling setting "+name)
        if name in ("MDATA_EXTRUDE_SUBDIVISION","MDATA_BEVEL_SUB","MDATA_EDGECUT_SUBDIV") and int(v)!=v:
            raise ValueError("whole subdivisions required")
        if name in ("MDATA_EXTRUDE_OFFSET","MDATA_EXTRUDEINNER_OFFSET") and abs(v)<0.001:
            raise ValueError("nonzero extrusion required")
        if name in ("MDATA_UVUNWRAP_POLYGON","MDATA_UVWELDRELAX_POLYGON","MDATA_KNIFEPLANE_SELECTED") and v!=(mode=="polygon"):
            raise ValueError("selection restriction disagrees with mode")
        if name=="MDATA_BRIDGE_USE_SMART_BRIDGE" and v and mode!="edge":raise ValueError("smart patch requires edge mode")
        if name=="MDATA_BRIDGE_RESTRICT" and v!=(mode=="edge"):raise ValueError("restrict Bridge only for boundary loops")
        values.append(float(v))
    if command=="MCOMMAND_MIRROR" and not math.isclose(math.hypot(*settings["MDATA_MIRROR_VECTOR"]),1,abs_tol=1e-7):
        raise ValueError("unit mirror plane normal required")
    return values

def generated_header():
    lines=["#pragma once","// Generated from capability_registry/modeling_commands.py.",
           "namespace omni::external::modeling {",
           "enum class SettingKind { boolean, integer, real, choice, vector, profile };",
           "enum class Post { triangles, growth, non_growth, selection_all, selection_none, selection_inverse, shrink, detached_polygon, weld, point_growth, ngon_merge, bridge, selection_path, selection_grow, selection_shrink, selection_connected, selection_convert, selection_neighbors, spline_order, phong, selection_phong, visibility, disconnect, reverse_normals, align_normals, uv, mirror, ngon_remove, ngon_create };",
           "struct Setting { Int32 id; SettingKind kind; double lo; double hi; std::array<Int32,4> choices{}; };",
           "struct Command { std::string_view name; Int32 id; bool all; bool polygon; bool point; bool edge; bool ngon; Post post; std::size_t count; std::array<Setting,24> settings; };",
           "inline constexpr Command commands[]={"]
    for name,row in COMMANDS.items():
        kinds={"bool":"boolean","int":"integer","real":"real","enum":"choice","vector":"vector","profile":"profile"}
        fields=", ".join("{"+f"{s}, SettingKind::{kinds[k]}, {lo}, {hi}"+(", {"+", ".join(ENUM_VALUES[s])+"}" if k=="enum" else "")+"}" for s,k,lo,hi in row["settings"])
        modes=", ".join("true" if m in row["modes"] else "false" for m in ("all",*COMPONENT_MODES))
        lines.append(f'    {{"{name}", {name}, {modes}, Post::{row["post"]}, {len(row["settings"])}, {{{{{fields}}}}}}},')
    return "\n".join(lines+["};","}",""])
