#include "omni_spline_patch.h"
#include <cassert>
using omni::external::modeling::SplinePatch;
int main(){
    using namespace omni::external::modeling;
    std::vector<double> knots={3,1,3,0,0, 0,0,0, 1,0,0, 2,0,0, 3,0,
        -1,0,0,1,0,0, -2,0,0,2,0,0, -3,0,0,3,0,0};
    assert(check_handles(knots,knots,TangentRule::direction));
    assert(check_handles(knots,knots,TangentRule::length));
    auto changed=knots;
    changed[25]=5;
    assert(!check_handles(knots,changed,TangentRule::length));
    assert(check_handles(knots,changed,TangentRule::direction));
    changed[26]=1;
    assert(!check_handles(knots,changed,TangentRule::direction));
    assert(!check_handles(knots,changed,TangentRule::soft));
    changed=knots;changed[5]=7;
    assert(!check_handles(knots,changed,TangentRule::length));
    auto rotated=knots;
    assert(remap_knots(rotated,KnotOrder::up,2)&&rotated[5]==2&&rotated[16]==-3);
    std::vector<double> line={4,0,0,0,0, 0,0,0, 2,0,0, 4,0,0, 6,0,0};
    auto inserted=line;
    assert(segment_edit(inserted,0,false,.5)&&inserted[0]==5&&inserted[11]==3);
    assert(!segment_edit(line,3,false,0));
    assert(segment_edit(line,1,false,0)&&line[0]==5&&line[1]==2&&line[11]==2);
    assert(!segment_edit(line,3,true,0)&&segment_edit(line,2,true,0)&&line[1]==0);
    auto original=knots;
    assert(remap_knots(knots,KnotOrder::reverse)&&knots[5]==2&&knots[16]==3&&knots[19]==-3);
    assert(remap_knots(knots,KnotOrder::reverse)&&knots==original);
    assert(remap_knots(knots,KnotOrder::up)&&knots[5]==1&&knots[16]==-2);
    assert(remap_knots(knots,KnotOrder::down)&&knots==original);
    assert(remap_knots(knots,KnotOrder::hard)&&knots[19]==0&&knots.back()==0);
    knots[1]=2;
    assert(!remap_knots(knots,KnotOrder::reverse));
    std::vector<double> before={6,2,6,0,0};
    before.resize(23);
    before.insert(before.end(),{3,1,3,0});
    before.resize(63);
    auto after=before;
    assert(SplinePatch::prepare(after,true,0,std::vector<int>{2,0,4,1}));
    assert(after[23]==2&&after[25]==4&&after[27]==0);
    assert(!SplinePatch::prepare(after,true,1,std::vector<int>{3,0}));
    assert(!SplinePatch::prepare(after,true,0,std::vector<int>{2,1,4,1}));
    after=before;
    assert(SplinePatch::prepare(after,false,5,std::vector<double>{-1,0,0,1,0,0}));
    assert(after[57]==-1&&after[60]==1&&after[56]==0);
    assert(!SplinePatch::prepare(after,false,6,std::vector<double>(6)));
    assert(!SplinePatch::prepare(after,false,0,std::vector<double>(5)));
}
