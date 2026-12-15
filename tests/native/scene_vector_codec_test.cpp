#include "omni_scene_vector_codec.h"
#include <cassert>
#include <limits>
using namespace omni;
int main() {
    const SceneVectorCodec rot{0,2000,1000,1000},scale{100,10000,0,1000},pos{0,20000,10000,1};
    std::array<double,3> values{};
    std::array<std::uint32_t,3> encoded{};
    const std::array<std::uint32_t,3> angle{1200,700,1100},size{1200,1500,800},location{10000,20000,0};
    for(const auto& c: {rot,scale,pos}) {
        const auto input=c.bias==1000?angle:c.factor==1000?size:location;
        assert(decode_scene_vector(c,input,values));
        assert(encode_scene_vector(c,values,encoded));
        assert(encoded==input);
    }
    assert(!decode_scene_vector(rot,{2001,1000,1000},values));
    assert(!decode_scene_vector(scale,{0,1000,1000},values));
    assert(!encode_scene_vector(rot,{1.001,0,0},encoded));
    assert(!encode_scene_vector(pos,{0.5,0,0},encoded));
    assert(!encode_scene_vector(pos,{std::numeric_limits<double>::quiet_NaN(),0,0},encoded));
    assert(!encode_scene_vector(scale,{1,std::numeric_limits<double>::infinity(),1},encoded));
    assert(!decode_scene_vector({0,1,0,0},{0,0,0},values));
}
