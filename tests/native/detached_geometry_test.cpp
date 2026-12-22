// Exercise the production detached-mesh proof with SDK storage tags present.
// This stand-in verifies ownership policy, not licensed Cinema 4D behavior.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <string>
#include <vector>
using Int32=int;
namespace maxon {using String=std::string;}
using VectorValue=std::array<double,3>;
constexpr Int32 Opolygon=1,Ospline=2,Onull=3,Tpoint=10,Tpolygon=11,Tuvw=12,Tphong=13,Tvertexmap=14,Tnormal=15,Tsegment=16,Ttangent=17;
struct BaseDocument{};
struct VariableTag {
    Int32 type,count;
    VariableTag* next=nullptr;
    bool tracked=false;
    Int32 GetType()const{return type;}
    Int32 GetDataCount()const{return count;}
    std::string GetName()const{return "tag";}
    VariableTag* GetNext()const{return next;}
    const void* GetFirstCTrack()const{return tracked?this:nullptr;}
    const void* GetFirstShader()const{return nullptr;}
};
using BaseTag=VariableTag;
struct BaseObject {
    Int32 type=Opolygon;
    BaseObject *child=nullptr,*next=nullptr,*up=nullptr,*pred=nullptr;
    VariableTag* tag=nullptr;
    BaseDocument* doc=nullptr;
    double geometry=1.;
    Int32 GetType()const{return type;}
    std::string GetName()const{return "mesh";}
    BaseDocument* GetDocument()const{return doc;}
    BaseObject* GetDown()const{return child;}
    BaseObject* GetNext()const{return next;}
    BaseObject* GetUp()const{return up;}
    BaseObject* GetPred()const{return pred;}
    VariableTag* GetFirstTag()const{return tag;}
    const void* GetFirstCTrack()const{return nullptr;}
    const void* GetFirstShader()const{return nullptr;}
    VectorValue GetRelPos()const{return {};}
    VectorValue GetRelRot()const{return {};}
    VectorValue GetRelScale()const{return {1,1,1};}
    VectorValue GetFrozenPos()const{return {};}
    VectorValue GetFrozenRot()const{return {};}
    VectorValue GetFrozenScale()const{return {1,1,1};}
};
struct PolygonObject:BaseObject {
    Int32 GetPointCount()const{return 2052;}
    Int32 GetPolygonCount()const{return 684;}
};
struct SplineObject:BaseObject {
    SplineObject(){type=Ospline;}
    Int32 GetPointCount()const{return 4;}
    Int32 GetSegmentCount()const{return 1;}
    Int32 GetTangentCount()const{return 4;}
};
namespace omni::external {
inline VectorValue copied(VectorValue v){return v;}
inline bool near(double a,double b){return std::abs(a-b)<1e-10;}
inline bool equal_vector(VectorValue a,VectorValue b){return a==b;}
namespace mesh_topology {
constexpr std::size_t observation_limit=2097152;
inline bool observe(PolygonObject*,std::vector<double>& out,std::size_t&){out.push_back(0);return true;}
}
struct Observation {
    static bool observe_mesh(BaseObject* p,std::vector<double>& out,std::size_t&){out.push_back(p->geometry);return true;}
    static bool observe_mesh_tags(BaseObject*,std::vector<double>&,std::size_t&){return true;}
};
}
#include "omni_detached_geometry.h"
int main(){
    using omni::external::DetachedGeometry;
    PolygonObject mesh;
    VariableTag points{Tpoint,2052},polygons{Tpolygon,684};
    points.next=&polygons;mesh.tag=&points;
    DetachedGeometry proof;
    assert(proof.capture(&mesh)&&proof.size()==1&&proof.diagnostic()==nullptr);
    BaseDocument document;mesh.doc=&document;
    assert(proof.matches(&mesh)); // Native insertion changes document ownership.
    mesh.geometry+=1.;assert(!proof.matches(&mesh));mesh.geometry-=1.;
    for(int failure=0;failure<5;++failure){
        points.count=2052;polygons.type=Tpolygon;polygons.count=684;points.tracked=false;
        if(failure==0)points.count=2051;
        if(failure==1)polygons.count=683;
        if(failure==2){polygons.type=Tpoint;polygons.count=2052;}
        if(failure==3)polygons.type=999;
        if(failure==4)points.tracked=true;
        DetachedGeometry invalid;
        assert(!invalid.capture(&mesh)&&invalid.size()==0);
        assert(std::string(invalid.diagnostic())=="mesh_detached_tags");
    }
    SplineObject spline;VariableTag spline_points{Tpoint,4},segments{Tsegment,1},tangents{Ttangent,4};
    spline.tag=&spline_points;spline_points.next=&segments;segments.next=&tangents;
    DetachedGeometry spline_proof;assert(spline_proof.capture(&spline));
    tangents.count=3;assert(!spline_proof.matches(&spline));

    BaseObject root;root.type=Onull;PolygonObject first,last;
    root.child=&first;first.up=&root;first.next=&last;last.up=&root;last.pred=&first;
    DetachedGeometry hierarchy;assert(hierarchy.capture(&root)&&hierarchy.size()==3);
    root.doc=first.doc=last.doc=&document;assert(hierarchy.matches(&root));
    last.geometry+=1;assert(!hierarchy.matches(&root));last.geometry-=1;
    last.pred=nullptr;assert(!hierarchy.matches(&root));last.pred=&first;
    first.next=&first;assert(!hierarchy.matches(&root));first.next=&last;
    last.up=nullptr;assert(!hierarchy.matches(&root));last.up=&root;
    assert(hierarchy.matches(&root));

}
