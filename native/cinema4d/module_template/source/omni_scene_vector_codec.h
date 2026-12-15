#pragma once
#include <array>
#include <cmath>
#include <cstdint>

namespace omni {
struct SceneVectorCodec {
    std::uint32_t minimum, maximum;
    double bias, factor;
};

inline bool decode_scene_vector(const SceneVectorCodec& codec,
                                const std::array<std::uint32_t,3>& wire,
                                std::array<double,3>& value) {
    if(!std::isfinite(codec.factor) || codec.factor<=0 || !std::isfinite(codec.bias) || codec.minimum>codec.maximum) return false;
    std::array<double,3> result{};
    for(std::size_t i=0;i<3;++i) {
        if(wire[i]<codec.minimum || wire[i]>codec.maximum) return false;
        result[i]=(static_cast<double>(wire[i])-codec.bias)/codec.factor;
        if(!std::isfinite(result[i])) return false;
    }
    value=result;
    return true;
}
inline bool encode_scene_vector(const SceneVectorCodec& codec,
                                const std::array<double,3>& value,
                                std::array<std::uint32_t,3>& wire) {
    if(!std::isfinite(codec.factor) || codec.factor<=0 || !std::isfinite(codec.bias) || codec.minimum>codec.maximum) return false;
    std::array<std::uint32_t,3> result{};
    for(std::size_t i=0;i<3;++i) {
        const double scaled=value[i]*codec.factor+codec.bias;
        if(!std::isfinite(scaled)) return false;
        const double rounded=std::round(scaled);
        // Accept only floating-point noise, not arbitrary quantization.
        if(std::fabs(scaled-rounded)>1e-4 || rounded<codec.minimum || rounded>codec.maximum) return false;
        result[i]=static_cast<std::uint32_t>(rounded);
    }
    wire=result;
    return true;
}
}
