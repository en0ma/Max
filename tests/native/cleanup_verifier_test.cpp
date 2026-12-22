#include "omni_cleanup_verifier.h"
#include <cassert>
using namespace omni::external::modeling;
int main(){
    const std::vector<double> a={5,2,0,0,0,1,0,0,1,1,0,0,1,0,8,9,7, 0,1,2,2,0,2,3,3};
    auto reversed=a;
    reversed[21]=3;reversed[23]=0;reversed[24]=0;
    assert(aligned_faces(reversed,a));
    assert(!aligned_faces(a,reversed));
    auto compact=a;
    compact.erase(compact.begin()+14,compact.begin()+17);
    compact[0]=4;
    assert(compacted_points(a,compact));
    assert(!compacted_points(a,a));
    compact[3]=2;
    assert(!compacted_points(a,compact));
}
