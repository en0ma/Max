#pragma once
// Generated from capability_registry/modeling_commands.py.
namespace omni::external::modeling {
enum class SettingKind { boolean, integer, real };
enum class Post { triangles, growth, non_growth };
struct Setting { Int32 id; SettingKind kind; double lo; double hi; };
struct Command { std::string_view name; Int32 id; bool all; bool polygon; Post post; std::size_t count; std::array<Setting,12> settings; };
inline constexpr Command commands[]={
    {"MCOMMAND_TRIANGULATE", MCOMMAND_TRIANGULATE, true, true, Post::triangles, 0, {{}}},
    {"MCOMMAND_SUBDIVIDE", MCOMMAND_SUBDIVIDE, true, true, Post::growth, 3, {{{MDATA_SUBDIVIDE_SUB, SettingKind::integer, 1, 1}, {MDATA_SUBDIVIDE_SIMPLESUB, SettingKind::integer, 1, 1}, {MDATA_SUBDIVIDE_HYPER, SettingKind::boolean, 0, 0}}}},
    {"ID_MODELING_EXTRUDE_TOOL", ID_MODELING_EXTRUDE_TOOL, false, true, Post::growth, 9, {{{MDATA_EXTRUDE_OFFSET, SettingKind::real, 0.001, 1000}, {MDATA_EXTRUDE_VARIANCE, SettingKind::real, 0, 0}, {MDATA_EXTRUDE_SUBDIVISION, SettingKind::real, 0, 0}, {MDATA_EXTRUDE_CREATENGONS, SettingKind::boolean, 0, 0}, {MDATA_EXTRUDE_PRESERVEGROUPS, SettingKind::boolean, 0, 1}, {MDATA_EXTRUDE_CREATECAPS, SettingKind::boolean, 0, 1}, {MDATA_EXTRUDE_ANGLE, SettingKind::real, 0, 3.141592653589793}, {MDATA_EXTRUDE_BEVEL, SettingKind::real, 0, 0}, {MDATA_EXTRUDE_BEVEL_VARIANCE, SettingKind::real, 0, 0}}}},
    {"MCOMMAND_OPTIMIZE", MCOMMAND_OPTIMIZE, true, false, Post::non_growth, 4, {{{MDATA_OPTIMIZE_TOLERANCE, SettingKind::real, 0, 100}, {MDATA_OPTIMIZE_POINTS, SettingKind::boolean, 0, 1}, {MDATA_OPTIMIZE_POLYGONS, SettingKind::boolean, 0, 1}, {MDATA_OPTIMIZE_UNUSEDPOINTS, SettingKind::boolean, 0, 1}}}},
};
}
