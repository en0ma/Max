#pragma once
#include <bit>
#include <cmath>
#include <cstdint>
#include <vector>
namespace omni::external::description_selector {
// Keep exact signed and floating-point payloads in the existing index buffer.
// Unrecognized custom data retains only its SDK type code.
inline void cycle_payload(const GeData& value,std::vector<std::int32_t>& out){
    auto bits=[&](std::uint64_t n){
        out.push_back(std::bit_cast<std::int32_t>(static_cast<std::uint32_t>(n>>32)));
        out.push_back(std::bit_cast<std::int32_t>(static_cast<std::uint32_t>(n)));
    };
    auto real=[&](double x){bits(std::bit_cast<std::uint64_t>(x));};
    switch(value.GetType()){
        case DA_LONG:out.push_back(1);out.push_back(value.GetInt32());return;
        case DA_LLONG:out.push_back(2);bits(static_cast<std::uint64_t>(value.GetInt64()));return;
        case DA_REAL:
            if(std::isfinite(value.GetFloat())){out.push_back(3);real(value.GetFloat());return;}
            break;
        case DA_VECTOR:{
            const auto& v=value.GetVector();
            if(std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z)){
                out.push_back(4);real(v.x);real(v.y);real(v.z);return;
            }
            break;
        }
        case DA_MATRIX:{
            const auto& m=value.GetMatrix();
            const auto start=out.size();
            out.push_back(6);
            for(const auto& v:{m.off,m.sqmat.v1,m.sqmat.v2,m.sqmat.v3})for(double x:{v.x,v.y,v.z}){
                if(!std::isfinite(x)){out.resize(start);out.push_back(0);return;}
                real(x);
            }
            return;
        }
        case DA_TIME:{
            const auto t=value.GetTime();
            if(native_call::valid_time({t.GetNumerator(),t.GetDenominator()})){
                out.push_back(5);real(t.GetNumerator());real(t.GetDenominator());return;
            }
            break;
        }
        default:break;
    }
    out.push_back(0);
}
}
