#include "omni_spline_profile.h"
#include <cassert>
#include <limits>

struct MockSpline {
    struct Segment {int cnt;bool closed;};
    struct Vector {double x,y,z;};
    struct Tangent {Vector vl,vr;};
    Segment segments[2]{};
    Tangent handles[5]{};
    int GetPointCount()const{return 5;}
    int GetSegmentCount()const{return 2;}
    int GetTangentCount()const{return 5;}
    bool ResizeObject(int points,int count){return points==5&&count==2;}
    auto* GetSegmentW(){return segments;}
    auto* GetSegmentR()const{return segments;}
    auto* GetTangentW(){return handles;}
    auto* GetTangentR()const{return handles;}
    bool IsClosed()const{return true;}
};
int main(){
    using omni::external::SplineProfile;
    MockSpline spline;
    std::vector<std::int32_t> layout{3,1,2,0};
    std::vector<double> offsets(30);
    for(int i=0;i<30;++i)offsets[i]=i-15;
    SplineProfile profile{layout,&offsets};
    assert(profile.valid(5,true)&&!profile.valid(5,false)&&!profile.valid(4,true));
    assert(profile.write(&spline)&&profile.verify(&spline));
    assert(spline.handles[0].vl.x==-15&&spline.handles[4].vr.z==14);
    spline.handles[1].vl.y=99;
    assert(!profile.verify(&spline));
    assert(profile.write(&spline));
    spline.segments[1].closed=true;
    assert(!profile.verify(&spline));
    offsets[0]=std::numeric_limits<double>::infinity();
    assert(!profile.valid(5,true));
    profile.handles=nullptr;
    layout={5,1};
    assert(profile.valid(5,false)&&profile.verify(&spline));
    for(auto bad:std::vector<std::vector<std::int32_t>>{{},{5},{2,1,3,0},{5,2},{-1,0},{6,0}}){
        layout=bad;
        assert(!profile.valid(5,false));
    }
}
