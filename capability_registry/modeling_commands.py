"""Documented public SendModelingCommand settings, not creative wrappers.

A command policy supplies native symbols, modes, typed settings and bounded
postconditions. It is deliberately separate from discovery of arbitrary IDs.
Native execution contracts are independently verified by the document owner.
"""
import math

MAX_INDEX = 2**31 - 1
COMPONENT_MODES = ("polygon", "point", "edge", "ngon")
SELECTION_POSTS = ("selection_inverse", "selection_path", "selection_grow", "selection_shrink", "selection_connected")

# SDK symbols are resolved by the C++ compiler, not copied numeric IDs.
# Every setting is explicit to avoid inheriting GUI preferences.
ENUM_VALUES={
    "MDATA_BEVEL_MASTER_MODE":("MDATA_BEVEL_MASTER_MODE_CHAMFER","MDATA_BEVEL_MASTER_MODE_SOLID",),
    "MDATA_BEVEL_OFFSET_MODE":("MDATA_BEVEL_OFFSET_MODE_FIXED",),
    "MDATA_BEVEL_SHAPING_MODE":("MDATA_BEVEL_SHAPING_MODE_ROUND",),
    "MDATA_BEVEL_MITERING":("MDATA_BEVEL_MITERING_DEFAULT",),
    "MDATA_BEVEL_CORNER_ENDING":("MDATA_BEVEL_CORNER_ENDING_DEFAULT",),
    "MDATA_BEVEL_PROUNDING_TYPE":("MDATA_BEVEL_PROUNDING_TYPE_FLAT",),
    "MDATA_EDGECUT_NGONMODE":("MDATA_EDGECUT_NGONMODE_NONE",),
}

COMMANDS={
    "MCOMMAND_KNIFE":{"modes":("all","polygon"),"settings":(
        ("MDATA_KNIFE_P1","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_V1","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_P2","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_V2","vector",-1.7976931348623157e+308,1.7976931348623157e+308),
        ("MDATA_KNIFE_ANGLE","real",-1.7976931348623157e+308,1.7976931348623157e+308),
    ),"post":"growth"},
    "MCOMMAND_TRIANGULATE":{"modes":("all","polygon"),"settings":(),"post":"triangles"},
    "MCOMMAND_SUBDIVIDE":{"modes":("all","polygon","ngon"),"settings":(
        ("MDATA_SUBDIVIDE_SUB","int",1,1),
        ("MDATA_SUBDIVIDE_SIMPLESUB","int",1,1),
        ("MDATA_SUBDIVIDE_HYPER","bool",0,0),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_TOOL":{"modes":("polygon","ngon"),"settings":(
        ("MDATA_EXTRUDE_OFFSET","real",0.001,1000),
        ("MDATA_EXTRUDE_VARIANCE","real",0,0),
        ("MDATA_EXTRUDE_SUBDIVISION","real",0,0),
        ("MDATA_EXTRUDE_CREATENGONS","bool",0,1),
        ("MDATA_EXTRUDE_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDE_CREATECAPS","bool",0,1),
        ("MDATA_EXTRUDE_ANGLE","real",0,3.141592653589793),
        ("MDATA_EXTRUDE_BEVEL","real",0,0),
        ("MDATA_EXTRUDE_BEVEL_VARIANCE","real",0,0),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_INNER_TOOL":{"modes":("polygon","ngon"),"settings":(
        ("MDATA_EXTRUDEINNER_OFFSET","real",0.001,1000),
        ("MDATA_EXTRUDEINNER_VARIANCE","real",0,0),
        ("MDATA_EXTRUDEINNER_SUBDIVISION","int",0,0),
        ("MDATA_EXTRUDEINNER_CREATENGONS","bool",0,1),
        ("MDATA_EXTRUDEINNER_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDEINNER_ANGLE","real",0,3.141592653589793),
    ),"post":"growth"},
    "MCOMMAND_UNTRIANGULATE":{"modes":("all",),"settings":(
        ("MDATA_UNTRIANGULATE_ANGLE","bool",1,1),
        ("MDATA_UNTRIANGULATE_NGONS","bool",1,1),
        ("MDATA_UNTRIANGULATE_ANGLE_RAD","real",0.0001,0.01),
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
    "MCOMMAND_SELECTINVERSE":{"modes":COMPONENT_MODES,"settings":(),"post":"selection_inverse"},
    "MCOMMAND_SELECTGROW":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_grow"},
    "MCOMMAND_SELECTSHRINK":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_shrink"},
    "MCOMMAND_SELECTCONNECTED":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_connected"},
    "MCOMMAND_DISCONNECT":{"modes":("polygon",),"settings":(
        ("MDATA_DISCONNECT_PRESERVEGROUPS","bool",0,1),
    ),"post":"disconnect"},
    "MCOMMAND_REVERSENORMALS":{"modes":("all","polygon"),"settings":(
        ("MDATA_REVERSENORMALS_USERNORMALS","bool",0,0),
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
    "ID_XBEVELTOOL":{"modes":("edge",),"settings":(
        ("MDATA_BEVEL_MASTER_MODE","enum",0,1),
        ("MDATA_BEVEL_OFFSET_MODE","enum",0,0),
        ("MDATA_BEVEL_RADIUS","real",0.001,100),
        ("MDATA_BEVEL_SUB","real",0,4),
        ("MDATA_BEVEL_DEPTH","real",1,1),
        ("MDATA_BEVEL_LIMIT","bool",1,1),
        ("MDATA_BEVEL_EXTRUSION","real",0,0),
        ("MDATA_BEVEL_POLY_ANGLE","real",0,3.141592653589793),
        ("MDATA_BEVEL_GROUP","bool",0,1),
        ("MDATA_BEVEL_SHAPING_MODE","enum",0,0),
        ("MDATA_BEVEL_SHAPING_TENSION","real",0,0),
        ("MDATA_BEVEL_MITERING","enum",0,0),
        ("MDATA_BEVEL_CORNER_ENDING","enum",0,0),
        ("MDATA_BEVEL_PROUNDING_TYPE","enum",0,0),
        ("MDATA_BEVEL_CORNER_NGON","bool",0,1),
        ("MDATA_BEVEL_ROUNDING_NGON","bool",0,1),
        ("MDATA_BEVEL_SELECTION_PHONG_BREAK","bool",0,0),
        ("MDATA_BEVEL_SELECTION_PHONG_BREAK_M","bool",0,0),
    ),"post":"growth"},
    "ID_MODELING_WELD_TOOL":{"modes":("point",),"settings":(
        ("MDATA_WELD_TOPOINT","bool",0,0),
        ("MDATA_WELD_VISIBLE","bool",0,0),
    ),"post":"weld"},
    "ID_MODELING_EDGECUT_TOOL":{"modes":("edge",),"settings":(
        ("MDATA_EDGECUT_OFFSET","real",0.5,0.5),
        ("MDATA_EDGECUT_SCALE","real",1,1),
        ("MDATA_EDGECUT_SUBDIV","real",1,4),
        ("MDATA_EDGECUT_CREATENGONS","bool",0,1),
        ("MDATA_EDGECUT_NGONMODE","enum",0,0),
    ),"post":"point_growth"},
    "ID_MODELING_BRIDGE_TOOL":{"modes":("polygon",),"settings":(
        ("MDATA_BRIDGE_SUBDIVISION","int",0,0),
        ("MDATA_BRIDGE_KEEP_POLYGONS","bool",1,1),
        ("MDATA_BRIDGE_RESTRICT","bool",0,0),
        ("MDATA_BRIDGE_USE_SMART_BRIDGE","bool",0,0),
        ("MDATA_BRIDGE_REVERSE","bool",0,0),
        ("MDATA_BRIDGE_SPIN_STEPS","int",0,0),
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
    current = type(selection) is str and selection == "current"
    if current:
        if mode == "all" or row["post"] in ("selection_path", "bridge"):
            raise ValueError("explicit ordered modeling operands required")
    elif type(selection) is not list or len(selection)>4096 or not all(
        type(i) is int and 0<=i<=MAX_INDEX for i in selection) or len(set(selection))!=len(selection):
        raise ValueError("invalid modeling selection")
    if (mode=="all" and selection) or (mode!="all" and not selection and row["post"]!="selection_inverse"):
        raise ValueError("explicit component selection required")
    if row["post"]=="weld" and not current and len(selection)<2:raise ValueError("weld needs at least two distinct points")
    if row["post"]=="selection_path" and len(selection)!=1:raise ValueError("loop/ring requires one seed edge")
    if row["post"]=="bridge" and len(selection)!=2:raise ValueError("bridge requires two ordered distinct polygon indices")
    if type(settings) is not dict or set(settings)!={s[0] for s in row["settings"]}:
        raise ValueError("explicit public modeling settings required")
    values=[]
    for name,kind,lo,hi in row["settings"]:
        v=settings[name]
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
        values.append(float(v))
    return values

def generated_header():
    lines=["#pragma once","// Generated from capability_registry/modeling_commands.py.",
           "namespace omni::external::modeling {",
           "enum class SettingKind { boolean, integer, real, choice, vector };",
           "enum class Post { triangles, growth, non_growth, selection_inverse, shrink, detached_polygon, weld, point_growth, ngon_merge, bridge, selection_path, selection_grow, selection_shrink, selection_connected, disconnect, reverse_normals };",
           "struct Setting { Int32 id; SettingKind kind; double lo; double hi; std::array<Int32,4> choices{}; };",
           "struct Command { std::string_view name; Int32 id; bool all; bool polygon; bool point; bool edge; bool ngon; Post post; std::size_t count; std::array<Setting,24> settings; };",
           "inline constexpr Command commands[]={"]
    for name,row in COMMANDS.items():
        kinds={"bool":"boolean","int":"integer","real":"real","enum":"choice","vector":"vector"}
        fields=", ".join("{"+f"{s}, SettingKind::{kinds[k]}, {lo}, {hi}"+(", {"+", ".join(ENUM_VALUES[s])+"}" if k=="enum" else "")+"}" for s,k,lo,hi in row["settings"])
        modes=", ".join("true" if m in row["modes"] else "false" for m in ("all",*COMPONENT_MODES))
        lines.append(f'    {{"{name}", {name}, {modes}, Post::{row["post"]}, {len(row["settings"])}, {{{{{fields}}}}}}},')
    return "\n".join(lines+["};","}",""])
