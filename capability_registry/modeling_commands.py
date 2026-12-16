"""Documented public SendModelingCommand settings, not creative wrappers.

A command policy supplies native symbols, modes, typed settings and bounded
postconditions. It is deliberately separate from discovery of arbitrary IDs.
Only in-place triangle/quad modeling on tagless static leaves is admitted.
"""
import math

# SDK symbols are resolved by the C++ compiler, not copied numeric IDs.
# Every setting is explicit to avoid inheriting GUI preferences.
COMMANDS={
    "MCOMMAND_TRIANGULATE":{"modes":("all","polygon"),"settings":(),"post":"triangles"},
    "MCOMMAND_SUBDIVIDE":{"modes":("all","polygon"),"settings":(
        ("MDATA_SUBDIVIDE_SUB","int",1,1),
        ("MDATA_SUBDIVIDE_SIMPLESUB","int",1,1),
        ("MDATA_SUBDIVIDE_HYPER","bool",0,0),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_TOOL":{"modes":("polygon",),"settings":(
        ("MDATA_EXTRUDE_OFFSET","real",0.001,1000),
        ("MDATA_EXTRUDE_VARIANCE","real",0,0),
        ("MDATA_EXTRUDE_SUBDIVISION","real",0,0),
        ("MDATA_EXTRUDE_CREATENGONS","bool",0,0),
        ("MDATA_EXTRUDE_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDE_CREATECAPS","bool",0,1),
        ("MDATA_EXTRUDE_ANGLE","real",0,3.141592653589793),
        ("MDATA_EXTRUDE_BEVEL","real",0,0),
        ("MDATA_EXTRUDE_BEVEL_VARIANCE","real",0,0),
    ),"post":"growth"},
    "ID_MODELING_EXTRUDE_INNER_TOOL":{"modes":("polygon",),"settings":(
        ("MDATA_EXTRUDEINNER_OFFSET","real",0.001,1000),
        ("MDATA_EXTRUDEINNER_VARIANCE","real",0,0),
        ("MDATA_EXTRUDEINNER_SUBDIVISION","int",0,0),
        ("MDATA_EXTRUDEINNER_CREATENGONS","bool",0,0),
        ("MDATA_EXTRUDEINNER_PRESERVEGROUPS","bool",0,1),
        ("MDATA_EXTRUDEINNER_ANGLE","real",0,3.141592653589793),
    ),"post":"growth"},
    "MCOMMAND_SELECTINVERSE":{"modes":("polygon","point","edge"),"settings":(),"post":"selection_inverse"},
    "MCOMMAND_DELETE":{"modes":("point","polygon"),"settings":(),"post":"shrink"},
    "MCOMMAND_MAKEEDITABLE":{"modes":("all",),"settings":(),"post":"detached_polygon"},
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
    if type(mode) is not str or mode not in row["modes"] or type(selection) is not list or len(selection)>4096 or not all(
        type(i) is int and 0<=i<65536 for i in selection) or len(set(selection))!=len(selection):
        raise ValueError("invalid modeling selection")
    if (mode=="all" and selection) or (mode!="all" and not selection and row["post"]!="selection_inverse"):
        raise ValueError("explicit component selection required")
    if type(settings) is not dict or set(settings)!={s[0] for s in row["settings"]}:
        raise ValueError("explicit public modeling settings required")
    values=[]
    for name,kind,lo,hi in row["settings"]:
        v=settings[name]
        if (kind=="bool" and type(v) is not bool or kind=="int" and type(v) is not int or
            kind=="real" and (type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v)) or not lo<=v<=hi):
            raise ValueError("invalid modeling setting "+name)
        values.append(float(v))
    return values

def generated_header():
    lines=["#pragma once","// Generated from capability_registry/modeling_commands.py.",
           "namespace omni::external::modeling {",
           "enum class SettingKind { boolean, integer, real };",
           "enum class Post { triangles, growth, non_growth, selection_inverse, shrink, detached_polygon };",
           "struct Setting { Int32 id; SettingKind kind; double lo; double hi; };",
           "struct Command { std::string_view name; Int32 id; bool all; bool polygon; bool point; bool edge; Post post; std::size_t count; std::array<Setting,12> settings; };",
           "inline constexpr Command commands[]={"]
    for name,row in COMMANDS.items():
        kinds={"bool":"boolean","int":"integer","real":"real"}
        fields=", ".join("{"+f"{s}, SettingKind::{kinds[k]}, {lo}, {hi}"+"}" for s,k,lo,hi in row["settings"])
        modes=", ".join("true" if m in row["modes"] else "false" for m in ("all","polygon","point","edge"))
        lines.append(f'    {{"{name}", {name}, {modes}, Post::{row["post"]}, {len(row["settings"])}, {{{{{fields}}}}}}},')
    return "\n".join(lines+["};","}",""])
