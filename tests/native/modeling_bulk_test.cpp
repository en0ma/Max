// Compile the production paged upload + mesh writer against a small SDK
// stand-in. No Cinema 4D execution or creative algorithm is simulated here.
#include "omni_mesh_upload.h"
#include <cassert>
#include <cmath>
#include <algorithm>
using Int32=std::int32_t;
struct Vector {double x,y,z;Vector(double a=0,double b=0,double c=0):x(a),y(b),z(c){}};
struct CPolygon {Int32 a,b,c,d;CPolygon(Int32 w=0,Int32 x=0,Int32 y=0,Int32 z=0):a(w),b(x),c(y),d(z){}};
constexpr Int32 MSG_UPDATE=42;
struct PolygonObject {
    std::vector<Vector> points;
    std::vector<CPolygon> faces;
    Int32 ngons=0;
    bool message_result=false,corrupt_point=false,corrupt_face=false,missing_points=false,missing_faces=false;
    unsigned notified=0;
    PolygonObject(Int32 p,Int32 f):points(p),faces(f){}
    Int32 GetPointCount()const{return static_cast<Int32>(points.size());}
    Int32 GetPolygonCount()const{return static_cast<Int32>(faces.size());}
    Int32 GetNgonCount()const{return ngons;}
    Vector* GetPointW(){return missing_points?nullptr:points.data();}
    CPolygon* GetPolygonW(){return missing_faces?nullptr:faces.data();}
    const Vector* GetPointR()const{return missing_points?nullptr:points.data();}
    const CPolygon* GetPolygonR()const{return missing_faces?nullptr:faces.data();}
    bool Message(Int32 message){
        assert(message==MSG_UPDATE);++notified;
        if(corrupt_point)points.back().x+=.5;
        if(corrupt_face)faces.back().a=faces.back().b;
        return message_result;
    }
};
namespace omni::external::modeling {inline bool near(double a,double b){return std::abs(a-b)<1e-9;}}
#include "omni_modeling_bulk.h"
using namespace omni;
using namespace omni::external::modeling;

int main(){
    constexpr Int32 points=2052,faces=points/3;
    MeshUpload upload;MeshInput input;
    for(Int32 page=0;page<2;++page){
        typed_wire::Request request{};request.count=6;request.sequence=page+1;
        request.receiver=0x7fffffff;request.id[0]='a';
        const Int32 po=std::min(points,page*1365),fo=std::min(faces,page*1024);
        native_call::RealBuffer xyz;native_call::IndexBuffer indices;
        for(Int32 p=po;p<std::min(points,po+1365);++p)
            xyz.values.insert(xyz.values.end(),{p%3==1?1.:0.,3.*(p/3)+(p%3==2?1.:0.),0.});
        for(Int32 f=fo;f<std::min(faces,fo+1024);++f)
            indices.values.insert(indices.values.end(),{3*f,3*f+1,3*f+2,3*f+2});
        request.arguments[0]=points;request.arguments[1]=faces;
        request.arguments[2]=xyz;request.arguments[3]=indices;
        request.arguments[4]=po;request.arguments[5]=fo;
        const auto state=upload.accept(request,2097152,input);
        assert(state==(page?Upload::complete:Upload::pending));
    }
    assert(input.coordinates.size()==3ull*points&&input.indices.size()==4ull*faces);
    for(bool result:{false,true}){
        PolygonObject mesh(points,faces);mesh.message_result=result;
        assert(input.write(&mesh)&&mesh.notified==1&&input.matches(&mesh));
        assert(mesh.points.back().y==2050.&&mesh.faces.back().d==points-1);
    }
    for(int failure=0;failure<6;++failure){
        PolygonObject mesh(points,faces);
        if(failure==0)mesh.corrupt_point=true;
        if(failure==1)mesh.corrupt_face=true;
        if(failure==2)mesh.points.pop_back();
        if(failure==3)mesh.ngons=1;
        if(failure==4)mesh.missing_points=true;
        if(failure==5)mesh.missing_faces=true;
        const char* diagnostic=nullptr;
        assert(!input.write(&mesh,&diagnostic));
        assert(diagnostic!=nullptr);
        const std::string expected=failure<2?"mesh_geometry_readback":failure<4?"mesh_dimensions":"mesh_writable_arrays";
        assert(expected==diagnostic);
    }
}
