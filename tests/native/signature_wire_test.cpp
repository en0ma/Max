#include "omni_generated_signature_routes.h"
#include <cassert>
using namespace omni;
int main() {
    for(const auto& route:signature_wire::managed_routes) {
        signature_wire::Request in{};
        wire::put_u32(in,0,0x3230424f);wire::put_u32(in,4,7);
        auto hex=[](char c){return c<='9'?c-'0':c-'a'+10;};
        for(std::size_t i=0;i<16;++i)in[8+i]=static_cast<std::uint8_t>(16*hex(route.id[2*i])+hex(route.id[2*i+1]));
        for(std::size_t i=0;i<4;++i)wire::put_u32(in,24+4*i,static_cast<std::uint32_t>(i+1));
        wire::Request out{};
        const signature_wire::Route* selected=nullptr;
        assert(signature_wire::decode(in,signature_wire::managed_routes,out,&selected));
        assert(selected==&route);
        assert(wire::read_u32(out,8)==route.opcode && wire::read_u32(out,4)==7);
        for(std::size_t i=0;i<4;++i)assert(wire::read_u32(out,12+4*i)==i+1);
        assert(wire::read_u32(out,28)==0 && wire::read_u32(out,32)==0);
        in[8]^=1;
        assert(!signature_wire::decode(in,signature_wire::managed_routes,out,&selected));
        assert(selected==nullptr);
        assert(out==wire::Request{});
    }
    std::size_t direct_count=0;
    for(const auto& route:signature_wire::managed_routes) {
        const auto* policy=signature_wire::read_policy(signature_wire::direct_reads,route.id);
        if(!policy) continue;
        ++direct_count;
        assert(!policy->signature.empty());
        assert(policy->minimum<=policy->maximum);
    }
    assert(direct_count==13);
    signature_wire::Request bad{};
    wire::Request out{};
    assert(!signature_wire::decode(bad,signature_wire::managed_routes,out));
}
