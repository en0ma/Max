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
enum class ReceiverKind { object, point, polygon, document, frame24, container_int, container_float };
enum class ResultKind { vector, integer, numeric, borrowed };
struct ReadPolicy {
    std::string_view id,signature;
    ReceiverKind receiver;
    ResultKind result;
    std::uint32_t kind_mask,count;
    double minimum,maximum,bias,factor;
};
inline const ReadPolicy* read_policy(std::span<const ReadPolicy> policies,std::string_view id) {
    const ReadPolicy* found=nullptr;
    for(const auto& policy:policies) if(policy.id==id) {
        if(found) return nullptr;
        found=&policy;
    }
    return found;
}
struct WritePolicy {
    std::string_view id,signature,readback;
    std::uint32_t minimum,maximum;
    double bias,factor;
};
inline const WritePolicy* write_policy(std::span<const WritePolicy> policies,std::string_view id) {
    const WritePolicy* found=nullptr;
    for(const auto& policy:policies) if(policy.id==id) {
        if(found) return nullptr;
        found=&policy;
    }
    return found;
}
inline bool decode(const Request& in,std::span<const Route> routes,wire::Request& out,
                   const Route** selected=nullptr) {
    out={};
    if(selected) *selected=nullptr;
    if(wire::read_u32(in,0)!=0x3230424f) return false;
    const auto seq=wire::read_u32(in,4);
    if(!seq) return false;
    constexpr char hex[]="0123456789abcdef";
    std::array<char,32> id{};
    for(std::size_t i=0;i<16;++i) {
        id[2*i]=hex[in[8+i]>>4];id[2*i+1]=hex[in[8+i]&15];
    }
    const Route* found=nullptr;
    for(const auto& route:routes) if(route.id==std::string_view(id.data(),id.size())) {
        if(found || !route.opcode) return false;
        found=&route;
    }
    if(!found) return false;
    const auto opcode=found->opcode;
    wire::put_u32(out,0,0x3130424f);
    wire::put_u32(out,4,seq);
    wire::put_u32(out,8,opcode);
    for(std::size_t i=0;i<4;++i) wire::put_u32(out,12+4*i,wire::read_u32(in,24+4*i));
    if(selected) *selected=found;
    return true;
}
}
