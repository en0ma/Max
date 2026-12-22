"""Reviewed desktop subset using existing canonical native SDK identities."""
from capability_registry.external import rows as external_rows
from capability_registry.scene_catalog import contracts
from capability_registry.modeling_commands import COMMANDS

# Conversion commands execute on scratch copies and return one owned root.
# Only its verified insertion publishes a document Undo entry.
MODELING_COMMANDS=dict(COMMANDS)
DETACHED_COMMANDS=tuple(name for name,row in COMMANDS.items() if row["post"]=="detached_polygon")
GEOMETRY_WRITES=frozenset({"mesh_point_write","mesh_uv_write","mesh_normal_write","mesh_weight_write",
    "mesh_project_uv","mesh_create_ngon","mesh_weld_points","spline_segment_write","spline_tangent_write"})

WEIGHT_READS=frozenset({"joint_count","joint_weight_count","joint_index_weight","weight_joint","joint_weight","joint_rest_state","weight_geometry_matrix","joint_weight_map"})
WEIGHT_WRITES=frozenset({"add_joint","remove_joint","set_joint_weight","set_joint_rest_state","set_weight_geometry_matrix","set_bind_pose"})
READS=WEIGHT_READS|frozenset({"deform_cache_points","first_object","first_material","down","up","next_object","next_material",
                "get_type","get_name","get_pos","abs_pos","get_rot","get_scale","get_fps",
                "first_tag","next_tag","texture_material","material_channel",
                "get_min_time","get_max_time","get_time","next_track","track_curve","track_description","curve_value",
                "mesh_point_count","mesh_face_count","mesh_point_slice","mesh_face_slice",
                "modeling_description","mesh_group_slice","mesh_selection_slice","mesh_uv_slice","mesh_normal_slice",
                "mesh_weight_slice","spline_segment_slice","spline_tangent_slice"})
CHANGES=frozenset({"set_name","set_pos","set_rot","set_scale","set_material_channel"})
FACTORIES={"alloc_object":"allocate","insert_object":"insert","free_object":"release",
           "alloc_material":"allocate_material","insert_material":"insert","free_material":"release",
           "alloc_tag":"allocate_tag","insert_tag":"insert","free_tag":"release",
           "alloc_spline":"allocate_spline","alloc_polygon":"mesh","alloc_track":"allocate_track","insert_track":"insert","free_track":"release"}
PARAMETERS={**{name:"weight_change" for name in WEIGHT_WRITES},"set_joint_weight_maps":"weight_maps",
            "description_at":"describe","parameter_get":"parameter_read","parameter_set":"parameter_change",
            "cache_message":"rig_message","set_time":"timeline",
            "set_texture_material":"texture_change","track_add_key":"track_change",
            "track_set_key":"track_change","track_move_key":"track_change","track_delete_key":"track_change",
            "modeling_command":"modeling","first_track":"track_root","save_copy":"save",
            **{name:"geometry_change" for name in GEOMETRY_WRITES}}
OBJECT_TYPES=("Onull","Ocube","Osphere","Ocamera","Olight","Ocylinder","Otorus","Osds","Ojoint","Oskin")
TAG_TYPES=("Ttexture","Tphong","Tcaconstraint","Tcaik","Tweights")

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
        'enum class Action { read, change, allocate, allocate_material, allocate_tag, insert, release, world, describe, parameter_read, parameter_change, texture_change, mesh, allocate_track, track_change, track_root, save, allocate_spline, modeling, geometry_change, rig_message, weight_change, weight_maps, timeline };',
        'struct Policy { std::string_view id; Action action; };',
        'inline constexpr Policy policies[]={']
    lines.extend('    {"'+row['id']+'",Action::'+row['desktop_action']+'},' for row in rows())
    lines.extend(['};','inline bool modeling_command(std::string_view name) {',
        '    return '+' || '.join('name=="'+name+'"' for name in MODELING_COMMANDS)+';','}',
        'inline bool detached_modeling_command(std::string_view name) {',
        '    return '+' || '.join('name=="'+name+'"' for name in DETACHED_COMMANDS)+';','}',
        'inline const Policy* find(std::string_view id) {',
        '    for(const auto& p:policies) {if(p.id==id)return &p;} return nullptr;','}',
        'inline bool object_type(std::string_view name) {',
        '    return '+ ' || '.join('name=="'+name+'"' for name in OBJECT_TYPES)+';',
        '}','inline bool read_action(Action action) {',
        '    return action==Action::read || action==Action::world || action==Action::describe || action==Action::parameter_read || action==Action::track_root;',
        '}','inline bool tag_type(std::string_view name) {',
        '    return '+ ' || '.join('name=="'+name+'"' for name in TAG_TYPES)+';',
        '}','}',''])
    return '\n'.join(lines)
