#pragma once
// Generated from capability_registry/desktop.py.
#include <string_view>
namespace omni::desktop {
enum class Action { read, change, allocate, insert, release, world };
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
    {"ob:4505ae4369b80b7ebc009ca3a27ff199",Action::read},
    {"ob:035c43ee7fbe15df7bd1aaf7b11ebea9",Action::read},
    {"ob:41745f29add1c6653651286dfa374f32",Action::allocate},
    {"ob:d5bb737815d9a60b760705888fb094dd",Action::insert},
    {"ob:164cf22380506726621f01551819d978",Action::release},
    {"ob:31fb5b8b50204c9ba6d6134003d24b12",Action::world},
};
inline const Policy* find(std::string_view id) {
    for(const auto& p:policies) {if(p.id==id)return &p;} return nullptr;
}
inline bool object_type(std::string_view name) {
    return name=="Onull" || name=="Ocube" || name=="Osphere" || name=="Ocamera" || name=="Olight";
}
}
