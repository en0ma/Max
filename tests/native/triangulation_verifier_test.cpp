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

    SelectionVerifier selection;
    const std::vector<Face> input{{0,1,2,3},{4,5,6,7},{8,9,10,10}};
    assert(selection.prepare(input,{true,false,false}));
    std::vector<FaceMapping> complete;
    assert(selection.match({{2,3,0,0},{6,7,4,5},{1,2,0,0},{9,10,8,8}},complete));
    assert(complete.size()==4);
    assert(complete[0].face==0&&(complete[0].corners==std::array<unsigned,4>{2,3,0,0}));
    assert(complete[1].face==1&&(complete[1].corners==std::array<unsigned,4>{2,3,0,1}));
    assert(complete[2].face==0&&(complete[2].corners==std::array<unsigned,4>{1,2,0,0}));
    assert(complete[3].face==2&&(complete[3].corners==std::array<unsigned,4>{1,2,0,0}));
    assert(!selection.match({{0,1,2,2},{0,2,3,3},{4,7,6,5},{8,9,10,10}},complete)&&complete.empty());
    assert(selection.match({{2,3,0,0},{6,7,4,5},{1,2,0,0},{9,10,8,8}}));
    assert(selection.match({{0,1,3,3},{1,2,3,3},{4,5,6,7},{8,9,10,10}}));
    // Counts alone match, but a nonselected face, winding, or native
    // diagonal has changed in a way the declared operation cannot admit.
    assert(!selection.match({{0,1,3,3},{1,2,3,3},{4,7,6,5},{8,9,10,10}}));
    assert(!selection.match({{0,1,3,3},{1,2,3,3},{4,5,6,8},{8,9,10,10}}));
    assert(!selection.match({{0,1,3,3},{1,2,3,3},{4,5,6,7},{8,10,9,9}}));
    assert(!selection.match({{0,1,2,2},{0,1,3,3},{4,5,6,7},{8,9,10,10}}));
    assert(!selection.match({{0,1,2,3},{4,5,6,6},{4,6,7,7},{8,9,10,10}}));
    assert(selection.prepare({{0,1,2,3}},{false}));
    assert(selection.match({{3,0,1,2}}));
    assert(!selection.match({{0,3,2,1}}));
    assert(selection.prepare({{0,1,2,3}},{true}));
    assert(selection.match({{0,1,2,2},{0,2,3,3}}));
    assert(!selection.prepare(input,{true}));
    assert(!selection.match({{0,1,2,2},{0,2,3,3}}));
    assert(!selection.prepare({{0,1,2,3},{2,3,0,1}},{true,false}));
    // Face attribution has no request-buffer-size cap.
    std::vector<Face> large,triangulated;
    for(std::int32_t i=0;i<5000;++i){const auto p=4*i;large.push_back({p,p+1,p+2,p+3});
        triangulated.push_back({p,p+1,p+2,p+2});triangulated.push_back({p,p+2,p+3,p+3});}
    assert(selection.prepare(large,std::vector<bool>(large.size(),true)));
    assert(selection.match(triangulated,complete)&&complete.size()==10000);
}

