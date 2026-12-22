// Compile the production conversion-source checks with minimal SDK stand-ins.
#include <cassert>
#include <cstddef>
namespace omni::external {
using Int32=int;
inline constexpr Int32 Tpoint=1,Tpolygon=2,Tphong=3,Tuvw=4,Tnormal=5,Tvertexmap=6,Tsegment=7,Ttangent=8;
inline constexpr Int32 Onull=10,Opolygon=11;
struct BaseTag {
    int type;BaseTag* next=nullptr;bool tracked=false;
    int GetType()const{return type;}
    BaseTag* GetNext()const{return next;}
    bool GetFirstCTrack()const{return tracked;}
    bool GetFirstShader()const{return false;}
};
struct VariableTag:BaseTag {int count;int GetDataCount()const{return count;}};
struct BaseObject {
    int type=Onull;BaseTag* tag=nullptr;BaseObject* child=nullptr;BaseObject* next=nullptr;bool tracked=false;
    int GetType()const{return type;}
    BaseTag* GetFirstTag()const{return tag;}
    bool GetFirstCTrack()const{return tracked;}
    bool GetFirstShader()const{return false;}
    BaseObject* GetDown()const{return child;}
    BaseObject* GetNext()const{return next;}
};
struct PolygonObject:BaseObject {
    int points=16,polygons=9,ngons=0;
    PolygonObject(){type=Opolygon;}
    int GetPointCount()const{return points;}
    int GetPolygonCount()const{return polygons;}
    int GetNgonCount()const{return ngons;}
};
struct SplineObject:BaseObject {
    int GetPointCount()const{return 4;}
    int GetSegmentCount()const{return 1;}
    int GetTangentCount()const{return 4;}
};
namespace mesh_topology {inline bool fits(int p,int f){return p>=0&&f>=0&&2+3ull*p+4ull*f<=2097152;}}
}
#include "omni_conversion_source.h"
int main(){
    using namespace omni::external;
    PolygonObject a,b;BaseObject group;group.child=&a;a.next=&b;
    VariableTag points{{Tpoint},16},polygons{{Tpolygon},9};points.next=&polygons;a.tag=&points;
    int pc=0,fc=0;
    assert(modeling::join_source(&group,pc,fc)&&pc==32&&fc==18);
    points.count=15;assert(!modeling::join_source(&group,pc,fc));points.count=16;
    polygons.next=&points;assert(!modeling::convertible_tags(&a));polygons.next=nullptr;
    BaseTag phong{Tphong};polygons.next=&phong;assert(modeling::convertible_tags(&a));
    phong.type=999;assert(!modeling::convertible_tags(&a));phong.type=Tphong;
    phong.tracked=true;assert(!modeling::convertible_tags(&a));phong.tracked=false;
    a.tracked=true;assert(!modeling::convertible_tags(&a));assert(modeling::convertible_tags(&a,true));a.tracked=false;
    b.ngons=1;assert(!modeling::join_source(&group,pc,fc));b.ngons=0;
    b.child=&group;assert(!modeling::join_source(&group,pc,fc));b.child=nullptr;
    b.next=&a;assert(!modeling::join_source(&group,pc,fc));b.next=nullptr;
    a.next=nullptr;assert(!modeling::join_source(&group,pc,fc));a.next=&b;
    group.tracked=true;assert(!modeling::join_source(&group,pc,fc));group.tracked=false;
    b.points=2097152;assert(!modeling::join_source(&group,pc,fc));
}
