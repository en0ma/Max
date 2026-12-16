#pragma once
// Generated from capability_registry/external.py.
#include <string_view>
namespace omni::external {
enum class Method { first_object, first_material, down, next_object, up, next_material, get_type, get_name, set_name, get_pos, set_pos, get_rot, set_rot, get_scale, set_scale, save_copy, get_time, set_time };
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
};
inline const Policy* find(std::string_view id) {for(const auto& p:policies)if(p.id==id)return &p;return nullptr;}
}
