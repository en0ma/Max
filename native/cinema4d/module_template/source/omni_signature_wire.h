#pragma once
#include "omni_scratch_wire.h"
#include <span>
#include <string_view>
namespace omni::signature_wire {
// OB02: magic, sequence, complete 128-bit Genome ID, receiver, 3 u32 values.
// This initial envelope preserves the reviewed managed value codecs.
// No executable text, pointer or caller-selected compatibility opcode.
using Request=std::array<std::uint8_t,40>;
struct Route { std::string_view id; std::uint32_t opcode; };
inline bool decode(const Request& in,std::span<const Route> routes,wire::Request& out) {
    out={};
    if(wire::read_u32(in,0)!=0x3230424f) return false;
    const auto seq=wire::read_u32(in,4);
    if(!seq) return false;
    constexpr char hex[]="0123456789abcdef";
    std::array<char,32> id{};
    for(std::size_t i=0;i<16;++i) {
        id[2*i]=hex[in[8+i]>>4];id[2*i+1]=hex[in[8+i]&15];
    }
    std::uint32_t opcode=0;
    for(const auto& route:routes) if(route.id==std::string_view(id.data(),id.size())) {
        if(opcode || !route.opcode) return false;
        opcode=route.opcode;
    }
    if(!opcode) return false;
    wire::put_u32(out,0,0x3130424f);
    wire::put_u32(out,4,seq);
    wire::put_u32(out,8,opcode);
    for(std::size_t i=0;i<4;++i) wire::put_u32(out,12+4*i,wire::read_u32(in,24+4*i));
    return true;
}
}
