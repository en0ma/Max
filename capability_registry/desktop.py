"""Reviewed desktop subset using existing canonical native SDK identities."""
from capability_registry.external import rows as external_rows
from capability_registry.scene_catalog import contracts

READS=frozenset({"first_object","first_material","down","up","next_object","next_material",
                "get_type","get_name","get_pos","abs_pos","get_rot","get_scale","get_fps",
                "first_tag","next_tag","texture_material","material_channel",
                "get_min_time","get_max_time","get_time","next_track","track_curve","track_description","curve_value",
                "mesh_point_count","mesh_face_count","mesh_point_slice","mesh_face_slice"})
CHANGES=frozenset({"set_name","set_pos","set_rot","set_scale","set_material_channel"})
FACTORIES={"alloc_object":"allocate","insert_object":"insert","free_object":"release",
           "alloc_material":"allocate_material","insert_material":"insert","free_material":"release",
           "alloc_tag":"allocate_tag","insert_tag":"insert","free_tag":"release",
           "alloc_polygon":"mesh","alloc_track":"allocate_track","insert_track":"insert","free_track":"release"}
PARAMETERS={"description_at":"describe","parameter_get":"parameter_read","parameter_set":"parameter_change",
            "set_texture_material":"texture_change","track_add_key":"track_change",
            "first_track":"track_root","save_copy":"save"}
OBJECT_TYPES=("Onull","Ocube","Osphere","Ocamera","Olight","Ocylinder","Otorus")

def rows():
    selected=[]
    for row in external_rows():
        method=row["method"]
        if method not in READS|CHANGES|FACTORIES.keys()|PARAMETERS.keys():continue
        row.update(scope="desktop_selected_document",desktop_action=(
            "read" if method in READS else "change" if method in CHANGES else FACTORIES[method] if method in FACTORIES else PARAMETERS[method]))
        selected.append(row)
    matrix=next(row for row in contracts() if row["opcode"]==39)
    selected.append({"id":matrix["id"],"name":matrix["native_readback_signature"],
        "signature":matrix["native_readback_signature"],"method":"get_mg","receiver":"object",
        "effect":"read","arguments":[],"result_type":"matrix","runtime_enabled":False,
        "execution_strategy":"generated_cpp","acceptance_only":True,"contextual":True,
        "scope":"desktop_selected_document","desktop_action":"world"})
    return selected

def generated_header():
    lines=['#pragma once','// Generated from capability_registry/desktop.py.',
        '#include <string_view>','namespace omni::desktop {',
        'enum class Action { read, change, allocate, allocate_material, allocate_tag, insert, release, world, describe, parameter_read, parameter_change, texture_change, mesh, allocate_track, track_change, track_root, save };',
        'struct Policy { std::string_view id; Action action; };',
        'inline constexpr Policy policies[]={']
    lines.extend('    {"'+row['id']+'",Action::'+row['desktop_action']+'},' for row in rows())
    lines.extend(['};','inline const Policy* find(std::string_view id) {',
        '    for(const auto& p:policies) {if(p.id==id)return &p;} return nullptr;','}',
        'inline bool object_type(std::string_view name) {',
        '    return '+ ' || '.join('name=="'+name+'"' for name in OBJECT_TYPES)+';',
        '}','}',''])
    return '\n'.join(lines)
