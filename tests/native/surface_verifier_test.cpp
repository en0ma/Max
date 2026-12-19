#include "omni_surface_verifier.h"
#include <cassert>
using namespace omni::external::modeling;
int main(){
    const std::vector<double> quads={6,2, 0,0,0, 1,0,0, 2,0,0, 0,1,0, 1,1,0, 2,1,0, 0,1,4,3, 1,2,5,4};
    Surface weld,actual,wrong;
    assert(weld.read(quads,{0},true,1));
    assert(actual.read({5,2, 1,0,0,2,0,0,0,1,0,1,1,0,2,1,0, 0,1,4,3, 0,3,2,2}));
    assert(weld.exact(actual));
    assert(wrong.read(quads,{1},true,0)&&!wrong.exact(actual));
    Surface deleted,remaining;
    assert(deleted.read(quads,{0}));
    assert(remaining.read({6,1, 0,0,0,1,0,0,2,0,0,0,1,0,1,1,0,2,1,0, 2,5,4,1}));
    assert(deleted.exact(remaining));
    Surface mirror;
    assert(mirror.read({6,1, 0,0,0,-1,0,0,-2,0,0,0,1,0,-1,1,0,-2,1,0, 1,4,5,2}));
    assert(remaining.reflected(mirror,{0,0,0},{1,0,0},false));
    assert(!remaining.reflected(mirror,{1,0,0},{1,0,0},false));
    assert(!remaining.reflected(mirror,{0,0,0},{1,0,0},true));
    std::vector<omni::triangulation::Face> strip={{0,1,7,6},{1,2,8,7},{2,0,6,8},
                                                {6,7,4,3},{7,8,5,4},{8,6,3,5}};
    assert(bridge_strips({0,1,2},{3,4,5},strip,6,1));
    assert(!bridge_strips({0,1,2},{3,4,5},strip,6,0));
    strip.back()[2]=4;
    assert(!bridge_strips({0,1,2},{3,4,5},strip,6,1));
}
