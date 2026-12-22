#pragma once
// Generated from capability_registry/desktop.py.
#include <string_view>
namespace omni::desktop {
enum class Action { read, change, allocate, allocate_material, allocate_tag, insert, release, world, describe, parameter_read, parameter_change, texture_change, mesh, allocate_track, track_change, track_root, save, allocate_spline, modeling, geometry_change, rig_message, weight_change, weight_maps, timeline };
struct Policy { std::string_view id; Action action; };
inline constexpr Policy policies[]={
    {"ob:5b9a6f2df8545144839665e645f79965",Action::read},
    {"ob:6cf5a58391a7ee842a0b6a2aa421e402",Action::read},
    {"ob:8ee89e931c8fd2e4c0a64144c5ae0a3e",Action::read},
    {"ob:75e2a5d95bd851cfedfa41f1470628cf",Action::read},
    {"ob:b0b32373567dad8af361b8158209b8bf",Action::read},
    {"ob:4799e4d6c2c6bc1eea25d3538c90c78d",Action::read},
    {"ob:5659b0fd9bf699b145fceacd3b6d2f39",Action::read},
    {"ob:352f47bd8a71d1e4df26ad75ba9a6103",Action::read},
    {"ob:93c43bfba4ecca167918b07f143eb3d8",Action::change},
    {"ob:fbd8eec68439a534b0b03b37b5f5c7d1",Action::read},
    {"ob:a982e0b5a39cdfeb010f6f2cf0191042",Action::change},
    {"ob:4983778fc7e898bf76372272fa51175a",Action::read},
    {"ob:bb654304b6fa1823e1a5ecf2e4c78493",Action::change},
    {"ob:13a46c8cea9338e52e0728b7e0ae3183",Action::read},
    {"ob:f0eaee08e679263a08531546b00fffa7",Action::change},
    {"ob:d3bf811966a6fd59d0deeac5b9ce097d",Action::save},
    {"ob:a729757b4a098b3bd0142bead8309f03",Action::read},
    {"ob:44abee99e0e37668f81cbb9b649423a0",Action::timeline},
    {"ob:4505ae4369b80b7ebc009ca3a27ff199",Action::read},
    {"ob:035c43ee7fbe15df7bd1aaf7b11ebea9",Action::read},
    {"ob:828a36afeb651019511e85eb06eab880",Action::describe},
    {"ob:b129830c1e734813fcdea2a73e6c6817",Action::parameter_read},
    {"ob:01699482cddb5449abfe59f015227e92",Action::parameter_change},
    {"ob:41745f29add1c6653651286dfa374f32",Action::allocate},
    {"ob:c2fad425db8bfda43cf65ee809165180",Action::allocate_material},
    {"ob:d5bb737815d9a60b760705888fb094dd",Action::insert},
    {"ob:9bb561977dcb1ddc98ca2516f6fb2ac2",Action::insert},
    {"ob:164cf22380506726621f01551819d978",Action::release},
    {"ob:314deec9cc61c6f082e8821ea2ab5ba5",Action::release},
    {"ob:64fedcb882824d2277c940abc562279b",Action::read},
    {"ob:a25b63f795dc79a55828ee7d82be6f09",Action::read},
    {"ob:d0688242bda395f100c5d9c552fd4c05",Action::rig_message},
    {"ob:11f0f6fd4cabf06301f2e8623aaad9ca",Action::allocate_tag},
    {"ob:03b891f1fa0a10387d53c13aa17d7399",Action::insert},
    {"ob:ce5c9fc6929f2485a0e4d53c3b2438a8",Action::release},
    {"ob:711e6a7eb82a30b539f6a3b7b710ba57",Action::allocate_track},
    {"ob:37533782125897c57794e3ede9c25d24",Action::release},
    {"ob:f5c58ec0d7a1f71126b8a9d4b675cb4b",Action::insert},
    {"ob:5d6c967ccf3b562d449243db61b1d36a",Action::track_root},
    {"ob:304b91571909421acad9e9f4bfa7440e",Action::read},
    {"ob:ee17dca86bf748ee287ba930a3a43111",Action::read},
    {"ob:35398da86c313202af147dd43795d42a",Action::track_change},
    {"ob:12672540666219e76f645c64e0347832",Action::track_change},
    {"ob:743e982c0da5d9e719536a0322d681d9",Action::track_change},
    {"ob:144c6a3a5bc2de80876813959bb7b2bd",Action::track_change},
    {"ob:cc7587b742a99b0ca5587a01b4153f0d",Action::read},
    {"ob:2984d20d0a40bc166e9a4db0f8d87ffd",Action::read},
    {"ob:b673c2f9e1e827defb769434e8ff0e24",Action::modeling},
    {"ob:708001ae3b16cff1840a393aa75b974a",Action::allocate_spline},
    {"ob:dc2cec89889414d98383b48ed56b1c25",Action::mesh},
    {"ob:8af5d1ad5d9fe91bea36e952b51bccad",Action::read},
    {"ob:22be569908b0078c5023da741116bb2a",Action::weight_change},
    {"ob:a5ba6a9fc7fda97cb77c20eb03eacb35",Action::read},
    {"ob:7b7c863768777fc0827d19d7add714ec",Action::weight_change},
    {"ob:5bd093f70f24cc6150942f5027eb836a",Action::read},
    {"ob:c6b48e7bb6b10b5298d752267aa8bf7f",Action::weight_change},
    {"ob:0268487793e4b604d6a4d0b8035c0b28",Action::read},
    {"ob:e87201e35f58fd11c37db09a0645ffb5",Action::weight_maps},
    {"ob:371d20779f24f0b40d30698d9c049ab3",Action::read},
    {"ob:6c6ec0842c9cb923d70717b519394ea4",Action::read},
    {"ob:caceca0de9705897d6ecfcf5cbf9a092",Action::read},
    {"ob:982910547480f5b4cba5d98f9378b580",Action::read},
    {"ob:b67fec4863957b430309228a6ec74030",Action::read},
    {"ob:d9b4287bba4c52106f93517d53401816",Action::weight_change},
    {"ob:70fe82c4f885f7a9c4a16c2673ee7c3e",Action::weight_change},
    {"ob:7da3bf2005e7593c389146f51d65f264",Action::weight_change},
    {"ob:0d67ec77afe0178187b93cc2c518d236",Action::read},
    {"ob:df48c35d5ee3e74e1d44f1f47cb126ab",Action::read},
    {"ob:3d1b8c617e58b73eb1dadc81478d08cb",Action::read},
    {"ob:f24e4e957babd2826db10329b2dc7ee1",Action::change},
    {"ob:f6f3216c8eec6c946312deff179d5eb2",Action::read},
    {"ob:9a364aaa3d18f4646e4d7354d1cbc9c4",Action::texture_change},
    {"ob:765d3c0a6957913bcead42c1d4dd2997",Action::read},
    {"ob:29de6f0d09a10cddc6f5069afca242b7",Action::read},
    {"ob:7071932afe2880c2cd013e10d10379f1",Action::geometry_change},
    {"ob:eb90a360a09f05dfbd1ada22f0ac884a",Action::geometry_change},
    {"ob:f3b4b95db0b02123b8d673feb1ab3516",Action::geometry_change},
    {"ob:9a7f57e43eb230e5b9a9e57c481629cd",Action::read},
    {"ob:e3de783af2cea35ececd8d0cc05a93d2",Action::read},
    {"ob:665ddc67c1feffe8020a4b09f985982f",Action::read},
    {"ob:61280889cbc50e23925164a1faca5b5f",Action::read},
    {"ob:469b43afff48b77c4ba8534add93b8a0",Action::read},
    {"ob:4ac46727730fb7a06cc7e6663bb55469",Action::read},
    {"ob:f841f4a9b130432b0ca4d8c6d3f1a0e3",Action::read},
    {"ob:69f4216811cd3024ac66d16e263c7be9",Action::read},
    {"ob:e5c5dc6ffe2bd881f874b7dfd6459f0b",Action::read},
    {"ob:f543a9faef426d80ecb71d42027b5829",Action::geometry_change},
    {"ob:94dbf84b680b07dcc5044e0e1173aba3",Action::geometry_change},
    {"ob:0ea8c12e14fc16fc8f889de67802e432",Action::geometry_change},
    {"ob:90d8697b12e1a98f05e970cf45a27bf0",Action::geometry_change},
    {"ob:663a30141cdb036d097aea889987eb64",Action::geometry_change},
    {"ob:7d2acd2503c8b71884a9fc6ac3486edd",Action::geometry_change},
    {"ob:459fecaa958959d134ca366c7d82d142",Action::read},
    {"ob:31fb5b8b50204c9ba6d6134003d24b12",Action::world},
};
inline bool modeling_command(std::string_view name) {
    return name=="MCOMMAND_AUTOMATICUV" || name=="MCOMMAND_PACKUVRASTERIZED" || name=="MCOMMAND_UVUNWRAP" || name=="MCOMMAND_UVWELDRELAX" || name=="MCOMMAND_MELT" || name=="ID_NGON_REMOVE_MENU" || name=="MCOMMAND_MIRROR" || name=="ID_MODELING_KNIFE_PLANE" || name=="ID_MODELING_KNIFE_PATH" || name=="MCOMMAND_KNIFE" || name=="MCOMMAND_TRIANGULATE" || name=="MCOMMAND_SUBDIVIDE" || name=="ID_MODELING_EXTRUDE_TOOL" || name=="ID_MODELING_EXTRUDE_INNER_TOOL" || name=="MCOMMAND_UNTRIANGULATE" || name=="ID_MODELING_LOOP_TOOL" || name=="ID_MODELING_RING_TOOL" || name=="MCOMMAND_SELECTALL" || name=="MCOMMAND_DESELECTALL" || name=="MCOMMAND_SELECTINVERSE" || name=="MCOMMAND_SELECTGROW" || name=="MCOMMAND_SELECTSHRINK" || name=="MCOMMAND_CONVERTSELECTION" || name=="MCOMMAND_SELECTPOINTTOPOLY" || name=="MCOMMAND_SELECTPOLYTOPOINT" || name=="MCOMMAND_SPLINE_LINEUP" || name=="MCOMMAND_SPLINE_EQUALLENGTH" || name=="MCOMMAND_SPLINE_EQUALDIRECTION" || name=="MCOMMAND_SPLINE_SOFTINTERPOLATION" || name=="MCOMMAND_SPLINE_REORDER" || name=="MCOMMAND_SPLINE_BREAKSEGMENT" || name=="MCOMMAND_SPLINE_JOINSEGMENT" || name=="MCOMMAND_SPLINE_ADDPOINT" || name=="MCOMMAND_SPLINE_REVERSE" || name=="MCOMMAND_SPLINE_MOVEUP" || name=="MCOMMAND_SPLINE_MOVEDOWN" || name=="MCOMMAND_SPLINE_HARDINTERPOLATION" || name=="MCOMMAND_BREAKPHONG" || name=="MCOMMAND_UNBREAKPHONG" || name=="MCOMMAND_PHONGTOSELECTION" || name=="MCOMMAND_HIDESELECTED" || name=="MCOMMAND_HIDEUNSELECTED" || name=="MCOMMAND_HIDEINVERT" || name=="MCOMMAND_UNHIDE" || name=="MCOMMAND_SELECTADJACENT" || name=="MCOMMAND_MIRRORSELECTION" || name=="MCOMMAND_SELECTCONNECTED" || name=="MCOMMAND_DISCONNECT" || name=="MCOMMAND_ALIGNNORMALS" || name=="MCOMMAND_REVERSENORMALS" || name=="MCOMMAND_DELETE" || name=="MCOMMAND_SPLIT" || name=="MCOMMAND_JOIN" || name=="MCOMMAND_MAKEEDITABLE" || name=="MCOMMAND_CURRENTSTATETOOBJECT" || name=="ID_XBEVELTOOL" || name=="ID_MODELING_WELD_TOOL" || name=="ID_MODELING_EDGECUT_TOOL" || name=="ID_MODELING_BRIDGE_TOOL" || name=="MCOMMAND_OPTIMIZE";
}
inline bool detached_modeling_command(std::string_view name) {
    return name=="MCOMMAND_SPLIT" || name=="MCOMMAND_JOIN" || name=="MCOMMAND_MAKEEDITABLE" || name=="MCOMMAND_CURRENTSTATETOOBJECT";
}
inline const Policy* find(std::string_view id) {
    for(const auto& p:policies) {if(p.id==id)return &p;} return nullptr;
}
inline bool object_type(std::string_view name) {
    return name=="Onull" || name=="Ocube" || name=="Osphere" || name=="Ocamera" || name=="Olight" || name=="Ocylinder" || name=="Otorus" || name=="Osds" || name=="Ojoint" || name=="Oskin";
}
inline bool read_action(Action action) {
    return action==Action::read || action==Action::world || action==Action::describe || action==Action::parameter_read || action==Action::track_root;
}
inline bool tag_type(std::string_view name) {
    return name=="Ttexture" || name=="Tphong" || name=="Tcaconstraint" || name=="Tcaik" || name=="Tweights";
}
}
