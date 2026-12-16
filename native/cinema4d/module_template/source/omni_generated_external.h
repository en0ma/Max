#pragma once
// Generated from capability_registry/external.py.
#include <string_view>
namespace omni::external {
enum class Method { first_object, first_material, down, next_object, up, next_material, get_type, get_name, set_name, get_pos, set_pos, get_rot, set_rot, get_scale, set_scale, save_copy, get_time, set_time, get_graph, graph_root, graph_id, graph_kind, graph_find, graph_ports, graph_get_real, graph_set_real, graph_child_at, graph_connectable, graph_connect, graph_wires, get_fps, evaluate, polygonize, abs_pos, graph_create_empty, graph_asset_at, graph_add_child, description_at, parameter_get, parameter_set, graph_remove, graph_group };
struct Policy { std::string_view id; Method method; };
inline constexpr Policy policies[]={
    {"ob:5b9a6f2df8545144839665e645f79965",Method::first_object},
    {"ob:6cf5a58391a7ee842a0b6a2aa421e402",Method::first_material},
    {"ob:8ee89e931c8fd2e4c0a64144c5ae0a3e",Method::down},
    {"ob:75e2a5d95bd851cfedfa41f1470628cf",Method::next_object},
    {"ob:b0b32373567dad8af361b8158209b8bf",Method::up},
    {"ob:4799e4d6c2c6bc1eea25d3538c90c78d",Method::next_material},
    {"ob:5659b0fd9bf699b145fceacd3b6d2f39",Method::get_type},
    {"ob:352f47bd8a71d1e4df26ad75ba9a6103",Method::get_name},
    {"ob:93c43bfba4ecca167918b07f143eb3d8",Method::set_name},
    {"ob:fbd8eec68439a534b0b03b37b5f5c7d1",Method::get_pos},
    {"ob:a982e0b5a39cdfeb010f6f2cf0191042",Method::set_pos},
    {"ob:4983778fc7e898bf76372272fa51175a",Method::get_rot},
    {"ob:bb654304b6fa1823e1a5ecf2e4c78493",Method::set_rot},
    {"ob:13a46c8cea9338e52e0728b7e0ae3183",Method::get_scale},
    {"ob:f0eaee08e679263a08531546b00fffa7",Method::set_scale},
    {"ob:d3bf811966a6fd59d0deeac5b9ce097d",Method::save_copy},
    {"ob:a729757b4a098b3bd0142bead8309f03",Method::get_time},
    {"ob:44abee99e0e37668f81cbb9b649423a0",Method::set_time},
    {"ob:c89dc6ee76f95ba7e431d9c70e5c5ea6",Method::get_graph},
    {"ob:0df3af5697d51dafe840ae7d20a97f2e",Method::graph_root},
    {"ob:996d2d4ecd054d32968c389d3cde4be1",Method::graph_id},
    {"ob:4a5dcc75bf3dc3e4c25336584dfd4472",Method::graph_kind},
    {"ob:8625126fd90baa6162776972de9b8f63",Method::graph_find},
    {"ob:f86ad86e532d2019c3b83a1628c7774a",Method::graph_ports},
    {"ob:ea40469a94e43235e4251155035fe7a4",Method::graph_get_real},
    {"ob:922a4e95c84d84a36a954878e107a026",Method::graph_set_real},
    {"ob:0cfe7ae2f59c2c25000ec5a9bcec6ee3",Method::graph_child_at},
    {"ob:733b6ce34087ea4858ccf3e524350ff9",Method::graph_connectable},
    {"ob:daca9d6529ed32609c0460d5764057f8",Method::graph_connect},
    {"ob:1e8cef84a47f6d8da5cf7d4468e4284a",Method::graph_wires},
    {"ob:4505ae4369b80b7ebc009ca3a27ff199",Method::get_fps},
    {"ob:a0ea563de29170188073508fe90b57ce",Method::evaluate},
    {"ob:1ced141ae79d87c4bbf670f830bc2ab0",Method::polygonize},
    {"ob:035c43ee7fbe15df7bd1aaf7b11ebea9",Method::abs_pos},
    {"ob:eabf075f860f5de37fbc1f2473246b89",Method::graph_create_empty},
    {"ob:27b186d2ffcd6c2eafa15096388c9cec",Method::graph_asset_at},
    {"ob:c1b0625aa7141b8b7a629def076ba0e3",Method::graph_add_child},
    {"ob:828a36afeb651019511e85eb06eab880",Method::description_at},
    {"ob:b129830c1e734813fcdea2a73e6c6817",Method::parameter_get},
    {"ob:01699482cddb5449abfe59f015227e92",Method::parameter_set},
    {"ob:34613b24d68a7df05fe94efa4f197996",Method::graph_remove},
    {"ob:8f9a648ec1781a99a274068602958dc2",Method::graph_group},
};
inline const Policy* find(std::string_view id) {for(const auto& p:policies)if(p.id==id)return &p;return nullptr;}
}
