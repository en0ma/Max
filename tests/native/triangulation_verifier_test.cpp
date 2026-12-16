#include "omni_triangulation_verifier.h"
#include <cassert>
using namespace omni::triangulation;
int main(){
    Verifier v;
    std::vector<Mapping> mapped;
    assert(v.prepare({{0,1,2,3},{4,5,6,6}}));
    assert(v.match({{2,0,1,1},{0,2,3,3},{5,6,4,4}},mapped));
    assert(mapped[0].face==0&&(mapped[0].corners==std::array<unsigned,3>{2,0,1}));
    assert(mapped[2].face==1&&(mapped[2].corners==std::array<unsigned,3>{1,2,0}));
    assert(v.match({{0,1,3,3},{1,2,3,3},{4,5,6,6}},mapped));
    assert(!v.match({{0,2,1,1},{0,2,3,3},{4,5,6,6}},mapped));
    assert(!v.match({{0,1,2,2},{0,1,3,3},{4,5,6,6}},mapped));
    assert(!v.match({{0,1,2,2},{0,1,2,2},{4,5,6,6}},mapped));
    assert(!v.prepare({{0,1,2,3},{0,1,2,2}}));
    assert(!v.prepare({{0,1,1,3}}));
}
