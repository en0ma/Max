#include <cassert>
#include "omni_mesh_attribute.h"
struct Tag {
    int type;
    Tag* next=nullptr;
    Tag* GetNext(){return next;}
    int GetType(){return type;}
};
constexpr int Opoint=1,CK_PLA_DATA=2,CUSTOMDATATYPE_PLA=3;
enum class DESCFLAGS_GET {NONE};
struct DescLevel {DescLevel(int,int,int){}};
using ConstDescID=DescLevel;
struct BaseList2D {bool IsInstanceOf(int type)const{return type==Opoint;}};
struct PointObject:BaseList2D {int count=2;int GetPointCount()const{return count;}};
struct Vector {double x=0,y=0,z=0;};
struct Tangent {Vector vl,vr;};
template<class T>struct Array {
    T values[1362]{};
    int count=2;
    int GetDataCount(){return count;}
    const T* GetDataAddressR(){return values;}
};
using PointTag=Array<Vector>;
using TangentTag=Array<Tangent>;
struct PLAData {
    PointTag* points;TangentTag* tangents;
    void GetVariableTags(PointTag*& p,TangentTag*& h){p=points;h=tangents;}
};
struct GeData {
    PLAData* pla=nullptr;
    int GetType()const{return CUSTOMDATATYPE_PLA;}
    template<class T>T* GetCustomDataTypeWritable(){return pla;}
};
struct CKey {
    PLAData* pla;
    bool GetParameter(DescLevel,GeData& data,DESCFLAGS_GET)const{data.pla=pla;return true;}
};
#include "omni_pla_keys.h"
int main(){
    using namespace omni::external::modeling;
    Tag a{1},b{1},other{2};
    a.next=&b;
    assert(!attribute_tag<Tag>(&a,1,nullptr));
    assert(attribute_tag(&a,1,&b)==&b);
    assert(!attribute_tag(&a,2,&other));
    b.next=&a;
    assert(!attribute_tag(&a,1,&b));
    assert(normal_vectors({1,0,0,0,-1,0,0,0,1,1,0,0}));
    assert(!normal_vectors(std::vector<double>(12)));
    PointObject owner;
    PointTag points;
    TangentTag tangents;
    points.values[1].x=10;
    tangents.values[1].vr.z=-2;
    PLAData pla{&points,&tangents};
    CKey key{&pla};
    std::vector<double> values;
    using omni::curve_observation::pla_payload;
    assert(pla_payload(&key,&owner,values)&&values.size()==21&&values.back()==-2);
    tangents.count=1;
    assert(!pla_payload(&key,&owner,values));
    pla.tangents=nullptr;
    assert(pla_payload(&key,&owner,values)&&values.size()==9&&values[6]==10);
    owner.count=points.count=1361;
    assert(pla_payload(&key,&owner,values)&&values.size()==4086);
    owner.count=points.count=1362;
    assert(!pla_payload(&key,&owner,values));
    pla.tangents=&tangents;
    owner.count=points.count=tangents.count=453;
    assert(pla_payload(&key,&owner,values)&&values.size()==4080);
    owner.count=points.count=tangents.count=454;
    assert(!pla_payload(&key,&owner,values));
    owner.count=2;pla.tangents=nullptr;
    points.count=1;
    assert(!pla_payload(&key,&owner,values));
}
