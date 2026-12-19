#include "omni_boundary_rings.h"
#include <cassert>
struct Poly {int a,b,c,d;};
using omni::external::modeling::BoundaryRings;
int main(){
    Poly faces[]={{0,1,2,3},{0,3,4,4},{5,6,7,8},{5,8,9,9}};
    BoundaryRings rings;
    assert(rings.trace(faces,4,{0,8}));
    assert(rings.selection.size()==10&&rings.first.size()==5&&rings.second.size()==5);
    assert(!BoundaryRings().trace(faces,4,{0,1}));
    assert(!BoundaryRings().trace(faces,4,{3,8}));
    assert(!BoundaryRings().trace(faces,3,{0,8}));
    assert(!BoundaryRings().trace(faces,4,{6,8}));
    Poly mixed[]={{0,1,2,2},{6,5,4,3}};
    BoundaryRings patch;
    assert(patch.trace(mixed,2,{0,4},true));
    std::vector<omni::triangulation::Face> sides={{1,0,3,4},{2,1,4,5},{0,2,5,6},{0,6,3,3}};
    assert(patch.annulus(sides,7,7));
    assert(!patch.annulus(sides,7,8));
    sides.back()={6,0,3,3};
    assert(!patch.annulus(sides,7,7));
    sides.pop_back();
    assert(!patch.annulus(sides,7,7));
    faces[3].c=4;
    faces[3].d=4;
    assert(!BoundaryRings().trace(faces,4,{0,8}));
}
