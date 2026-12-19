#include "omni_modeling_verifier.h"
#include <cassert>
using omni::external::modeling::FaceEdit;
struct Poly { int a,b,c,d; };
int main(){
    const Poly quads[]={{0,1,4,3},{1,2,5,4}};
    const std::vector<double> before={6,2, 0,0,0, 1,0,0, 2,0,0, 0,1,0, 1,1,0, 2,1,0, 0,1,4,3, 1,2,5,4};
    auto first=[](int i){return i==0;};
    auto both=[](int){return true;};
    FaceEdit check;
    assert(check.prepare(quads,2,6,first,false,false));
    Poly reversed[]={{4,1,0,3},{5,4,1,2}};
    assert(check.verify(reversed,2,before,before));
    assert(!check.verify(quads,2,before,before));
    reversed[1]={1,4,5,2};
    assert(!check.verify(reversed,2,before,before));
    auto moved=before;
    moved[3]=1;
    reversed[1]=quads[1];
    assert(!check.verify(reversed,2,before,moved));
    const Poly tri[]={{0,1,2,2}};
    const Poly flipped[]={{1,0,2,2}};
    const std::vector<double> three={3,1, 0,0,0, 1,0,0, 1,1,0, 0,1,2,2};
    assert(check.prepare(tri,1,3,both,false,false));
    assert(check.verify(flipped,1,three,three));
    const Poly bad[]={{0,0,2,2}};
    assert(!check.prepare(bad,1,3,both,false,false));

    assert(!check.prepare(quads,2,6,both,true,true)); // no seam
    assert(!check.prepare(quads,2,7,first,true,true)); // loose point
    assert(check.prepare(quads,2,6,first,true,true));
    const Poly separate[]={{0,6,7,3},{1,2,5,4}};
    std::vector<double> result={8,2, 0,0,0, 1,0,0, 2,0,0, 0,1,0, 1,1,0, 2,1,0, 1,0,0, 1,1,0,
                                0,6,7,3, 1,2,5,4};
    assert(check.verify(separate,2,before,result));
    assert(!check.verify(quads,2,before,result)); // unused duplicates
    const Poly partial[]={{0,6,4,3},{1,2,5,4}};
    assert(!check.verify(partial,2,before,result));
    const Poly swapped[]={{0,7,6,3},{1,2,5,4}};
    assert(!check.verify(swapped,2,before,result));
    assert(check.prepare(quads,2,6,both,true,false));
    assert(check.verify(separate,2,before,result));
    result[20]=2;
    assert(!check.verify(separate,2,before,result));
}
