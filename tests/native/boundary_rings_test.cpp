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
    faces[3].c=4;
    faces[3].d=4;
    assert(!BoundaryRings().trace(faces,4,{0,8}));
}
