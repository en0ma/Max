#pragma once
// Generated from capability_registry/contextual.py. Never admit arbitrary signatures.
#include <string_view>
namespace omni::contextual {
enum class Method { get_time, set_time, execute_passes, get_cache, get_deform_cache, get_type, alloc_object, get_first_object, insert_object };
struct Policy { std::string_view id; Method method; bool write; };
inline constexpr Policy policies[]={
    {"ob:a729757b4a098b3bd0142bead8309f03",Method::get_time,false},
    {"ob:44abee99e0e37668f81cbb9b649423a0",Method::set_time,true},
    {"ob:a0ea563de29170188073508fe90b57ce",Method::execute_passes,true},
    {"ob:b8cf194db909fe0c8febffc59998a197",Method::get_cache,false},
    {"ob:a5f5b400fdba28c9c5e7a17a6affaa71",Method::get_deform_cache,false},
    {"ob:5659b0fd9bf699b145fceacd3b6d2f39",Method::get_type,false},
    {"ob:41745f29add1c6653651286dfa374f32",Method::alloc_object,true},
    {"ob:5b9a6f2df8545144839665e645f79965",Method::get_first_object,false},
    {"ob:d5bb737815d9a60b760705888fb094dd",Method::insert_object,true},
};
inline const Policy* find(std::string_view id) {for(const auto& p:policies)if(p.id==id)return &p;return nullptr;}
}
