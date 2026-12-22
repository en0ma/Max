#include "omni_ngon_verifier.h"
#include <cassert>
using omni::external::modeling::NewNgon;
struct Poly { int a,b,c,d; };
int main(){
    Poly source[]={{0,1,2,3},{3,2,4,4}};
    NewNgon verifier;
    assert(verifier.prepare(source,{0,0},8,{2,1,5,6,7}));
    Poly result[]={{1,5,6,6},{6,7,2,1},{2,3,0,1},{2,4,3,3}};
    assert(verifier.verify(result,{0,0,1,1}));
    assert(!verifier.verify(result,{0,1,2,2}));
    assert(!verifier.verify(result,{0,0,1,2}));
    assert(!verifier.verify(result,{0,0,0,0}));
    result[0]={6,5,1,1};
    assert(!verifier.verify(result,{0,0,1,1}));
    assert(!NewNgon().prepare(source,{0,0},8,{1,2,5,6,7}));
    assert(!NewNgon().prepare(source,{0,0},8,{2,1,7,6,7}));
    assert(!NewNgon().prepare(source,{0,0},8,{2,1,8}));
}
