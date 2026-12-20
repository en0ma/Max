#include <cassert>
namespace omni::external {
using Int32=int;
inline constexpr int Tpoint=1,Tpolygon=2,Tsegment=3,Ttangent=4;
struct BaseTag {
    int type;BaseTag* next=nullptr;bool animated=false,shader=false;
    int GetType()const{return type;}
    BaseTag* GetNext(){return next;}
    bool GetFirstCTrack()const{return animated;}
    bool GetFirstShader()const{return shader;}
};
struct VariableTag:BaseTag {int count;int GetDataCount()const{return count;}};
struct PolygonObject {
    BaseTag* first=nullptr;
    int GetPointCount(){return 16;}
    int GetPolygonCount(){return 9;}
    BaseTag* GetFirstTag(){return first;}
};
struct SplineObject:PolygonObject {
    int GetSegmentCount(){return 2;}
    int GetTangentCount(){return 16;}
};
}
#include "omni_geometry_storage.h"
int main(){
    using namespace omni::external;
    namespace storage=geometry_storage;
    VariableTag points{{Tpoint},16},faces{{Tpolygon},9};points.next=&faces;
    PolygonObject mesh{&points};
    assert(storage::only(&mesh));
    faces.count=8;assert(!storage::only(&mesh));faces.count=9;
    faces.next=&points;assert(!storage::only(&mesh));faces.next=nullptr;
    faces.animated=true;assert(!storage::only(&mesh));faces.animated=false;
    faces.shader=true;assert(!storage::only(&mesh));faces.shader=false;
    BaseTag other{42};faces.next=&other;assert(!storage::only(&mesh));faces.next=nullptr;
    mesh.first=nullptr;assert(storage::only(&mesh));
    unsigned seen=0;
    assert(storage::inspect(&other,16,9,seen)==storage::Kind::other&&seen==0);
    assert(storage::inspect(&points,16,9,seen)==storage::Kind::valid);
    assert(storage::inspect(&points,16,9,seen)==storage::Kind::invalid);
    VariableTag segments{{Tsegment},2},tangents{{Ttangent},16};
    points.next=&segments;segments.next=&tangents;
    SplineObject spline;spline.first=&points;assert(storage::only(&spline));
    tangents.count=15;assert(!storage::only(&spline));tangents.count=16;
    segments.next=&points;assert(!storage::only(&spline));segments.next=&tangents;
    tangents.type=Tpolygon;assert(!storage::only(&spline));

}
