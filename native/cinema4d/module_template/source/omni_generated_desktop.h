#pragma once
// Generated from capability_registry/desktop.py.
#include <string_view>
namespace omni::desktop {
enum class Action { read, change, allocate, allocate_material, allocate_tag, insert, release, world, describe, parameter_read, parameter_change, texture_change, mesh, allocate_track, track_change, track_root, save };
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
    {"ob:11f0f6fd4cabf06301f2e8623aaad9ca",Action::allocate_tag},
    {"ob:03b891f1fa0a10387d53c13aa17d7399",Action::insert},
    {"ob:ce5c9fc6929f2485a0e4d53c3b2438a8",Action::release},
    {"ob:711e6a7eb82a30b539f6a3b7b710ba57",Action::allocate_track},
    {"ob:37533782125897c57794e3ede9c25d24",Action::release},
    {"ob:f5c58ec0d7a1f71126b8a9d4b675cb4b",Action::insert},
    {"ob:5d6c967ccf3b562d449243db61b1d36a",Action::track_root},
    {"ob:304b91571909421acad9e9f4bfa7440e",Action::read},
    {"ob:ee17dca86bf748ee287ba930a3a43111",Action::read},
    {"ob:144c6a3a5bc2de80876813959bb7b2bd",Action::track_change},
    {"ob:cc7587b742a99b0ca5587a01b4153f0d",Action::read},
    {"ob:2984d20d0a40bc166e9a4db0f8d87ffd",Action::read},
    {"ob:dc2cec89889414d98383b48ed56b1c25",Action::mesh},
    {"ob:0d67ec77afe0178187b93cc2c518d236",Action::read},
    {"ob:df48c35d5ee3e74e1d44f1f47cb126ab",Action::read},
    {"ob:3d1b8c617e58b73eb1dadc81478d08cb",Action::read},
    {"ob:f24e4e957babd2826db10329b2dc7ee1",Action::change},
    {"ob:f6f3216c8eec6c946312deff179d5eb2",Action::read},
    {"ob:9a364aaa3d18f4646e4d7354d1cbc9c4",Action::texture_change},
    {"ob:765d3c0a6957913bcead42c1d4dd2997",Action::read},
    {"ob:29de6f0d09a10cddc6f5069afca242b7",Action::read},
    {"ob:4ac46727730fb7a06cc7e6663bb55469",Action::read},
    {"ob:f841f4a9b130432b0ca4d8c6d3f1a0e3",Action::read},
    {"ob:31fb5b8b50204c9ba6d6134003d24b12",Action::world},
};
inline const Policy* find(std::string_view id) {
    for(const auto& p:policies) {if(p.id==id)return &p;} return nullptr;
}
inline bool object_type(std::string_view name) {
    return name=="Onull" || name=="Ocube" || name=="Osphere" || name=="Ocamera" || name=="Olight" || name=="Ocylinder" || name=="Otorus";
}
}
