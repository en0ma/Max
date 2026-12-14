#pragma once
#include "omni_cinema_parameter_write.h"
#include "omni_scratch_wire.h"

namespace omni {
inline bool scratch_wire_smoke() {
    if(!GeIsMainThread()) return false;
    ScratchDocumentGuard scratch;
    if(!scratch.doc) return false;
    auto* cube=BaseObject::Alloc(Ocube);
    if(!cube) return false;
    scratch.doc->InsertObject(cube,nullptr,nullptr);
    const DescID id=ConstDescID(DescLevel(PRIM_CUBE_LEN));
    ScratchCubeWrite policy{scratch.doc,id};
    wire::ScratchEndpoint<ScratchCubeWrite> endpoint(policy);
    const auto original=endpoint.dispatch(wire::request(1,1));
    if(wire::read_u32(original,8)!=0) return false;
    std::array<std::uint32_t,3> before{};
    for(std::size_t i=0;i<3;++i) before[i]=wire::read_u32(original,12+4*i);
    std::array<std::uint32_t,3> desired{20,30,40};
    if(before==desired) desired={40,50,60};
    const auto edit=endpoint.dispatch(wire::request(2,2,before,desired));
    if(wire::read_u32(edit,8)!=0) return false;
    const auto stale=endpoint.dispatch(wire::request(3,2,before,desired));
    if(wire::read_u32(stale,8)!=static_cast<std::uint32_t>(wire::Code::stale)) return false;
    if(!policy.undo()) return false;
    const auto restored=endpoint.dispatch(wire::request(4,1));
    if(wire::read_u32(restored,8)!=0) return false;
    for(std::size_t i=0;i<3;++i)
        if(wire::read_u32(restored,12+4*i)!=before[i]) return false;
    return true;
}
}
