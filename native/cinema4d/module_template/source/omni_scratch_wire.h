#pragma once
#include "omni_parameter_write.h"
#include <cstdint>
#include <array>
#include <thread>

namespace omni {
namespace wire {
// Experimental fixed-size little-endian frames. No native struct layout,
// pointer, function name, arbitrary parameter ID or code crosses the boundary.
using Request=std::array<std::uint8_t,36>;
using Response=std::array<std::uint8_t,24>;
enum class Code : std::uint32_t { ok=0, malformed=1, sequence=2, invalid=3, stale=4,
                                  restored=5, uncertain=6, quarantined=7, wrong_thread=8 };
template<std::size_t N>
std::uint32_t read_u32(const std::array<std::uint8_t,N>& bytes,std::size_t p) {
    return std::uint32_t(bytes[p]) | (std::uint32_t(bytes[p+1])<<8) |
        (std::uint32_t(bytes[p+2])<<16) | (std::uint32_t(bytes[p+3])<<24);
}
template<std::size_t N>
void put_u32(std::array<std::uint8_t,N>& bytes,std::size_t p,std::uint32_t v) {
    for(std::size_t i=0;i<4;++i) bytes[p+i]=static_cast<std::uint8_t>(v>>(8*i));
}
inline Request request(std::uint32_t sequence,std::uint32_t op,
                       const std::array<std::uint32_t,3>& expected={},
                       const std::array<std::uint32_t,3>& desired={}) {
    Request out{};
    put_u32(out,0,0x3130424f); // OB01
    put_u32(out,4,sequence);
    put_u32(out,8,op);
    for(std::size_t i=0;i<3;++i) {
        put_u32(out,12+4*i,expected[i]);
        put_u32(out,24+4*i,desired[i]);
    }
    return out;
}
inline Response response(std::uint32_t seq,Code code,const std::array<std::uint32_t,3>& dimensions={}) {
    Response out{};
    put_u32(out,0,0x3130424f);
    put_u32(out,4,seq);
    put_u32(out,8,static_cast<std::uint32_t>(code));
    for(std::size_t i=0;i<3;++i) put_u32(out,12+4*i,dimensions[i]);
    return out;
}
inline bool dimensions(const Value& v,std::array<std::uint32_t,3>& out) {
    if(v.kind!=ValueKind::vector3 || !writable_value(v)) return false;
    for(std::size_t i=0;i<3;++i) {
        double x=v.numbers[i];
        if(x<1 || x>10000 || std::floor(x)!=x) return false;
        out[i]=static_cast<std::uint32_t>(x);
    }
    return true;
}
// The policy owns an isolated scratch object. This is NOT a general native
// invocation endpoint. Call only on the policy's owner thread.
template<class Policy>
class ScratchEndpoint {
    Policy& policy;
    std::thread::id owner=std::this_thread::get_id();
    std::uint32_t last=0;
    bool uncertain=false;
public:
    explicit ScratchEndpoint(Policy& p):policy(p) {}
    ScratchEndpoint(const ScratchEndpoint&)=delete;
    ScratchEndpoint& operator=(const ScratchEndpoint&)=delete;
    Response dispatch(const Request& in) {
        const auto seq=read_u32(in,4);
        if(owner!=std::this_thread::get_id()) return response(seq,Code::wrong_thread);
        if(read_u32(in,0)!=0x3130424f) return response(seq,Code::malformed);
        if(last==UINT32_MAX || seq!=last+1) return response(seq,Code::sequence);
        last=seq;
        if(uncertain) return response(seq,Code::quarantined);
        const auto op=read_u32(in,8);
        std::array<std::uint32_t,3> old{};
        std::array<std::uint32_t,3> next{};
        for(std::size_t i=0;i<3;++i) {
            old[i]=read_u32(in,12+4*i);
            next[i]=read_u32(in,24+4*i);
        }
        if(op==1) {
            if(old!=std::array<std::uint32_t,3>{} || next!=std::array<std::uint32_t,3>{})
                return response(seq,Code::invalid);
        } else if(op==2) {
            for(std::size_t i=0;i<3;++i)
                if(old[i]<1 || old[i]>10000 || next[i]<1 || next[i]>10000)
                    return response(seq,Code::invalid);
            const auto status=guarded_write(policy,vector_value(old[0],old[1],old[2]),
                                             vector_value(next[0],next[1],next[2]));
            if(status==WriteStatus::stale_value) return response(seq,Code::stale);
            if(status==WriteStatus::restored) return response(seq,Code::restored);
            if(status==WriteStatus::state_uncertain) {
                uncertain=true;
                return response(seq,Code::uncertain);
            }
            if(status!=WriteStatus::applied && status!=WriteStatus::unchanged)
                return response(seq,Code::invalid);
        } else return response(seq,Code::invalid);
        Value v;
        std::array<std::uint32_t,3> result{};
        if(!policy.read(v) || !dimensions(v,result) || (op==2 && result!=next)) {
            uncertain=true;
            return response(seq,Code::uncertain);
        }
        return response(seq,Code::ok,result);
    }
};
}
}
