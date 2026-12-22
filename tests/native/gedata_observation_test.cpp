#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
#include <limits>
#include <utility>
#include "omni_parameter_value.h"
using Int32=std::int32_t;
constexpr Int32 NOTOK=-1;
enum Kind {DA_NIL,DA_LONG,DA_LLONG,DA_REAL,DA_VECTOR,DA_MATRIX,DA_TIME,DA_FILENAME,DA_STRING,DA_CONTAINER,DA_ALIASLINK,CUSTOMDATATYPE_INEXCLUDE_LIST};
namespace maxon {using String=std::string;}
struct Vector {double x=0,y=0,z=0;};
struct Matrix {Vector off;struct {Vector v1,v2,v3;} sqmat;};
struct BaseTime {double n=0,d=1;double GetNumerator()const{return n;}double GetDenominator()const{return d;}};
struct BaseList2D {};
struct BaseDocument {};
struct BaseContainer;
struct InExcludeData;
struct GeData {
    Int32 type=DA_NIL;
    std::int64_t integer=0;
    double real=0;
    Vector vec;
    Matrix matrix;
    BaseTime time;
    maxon::String text;
    const BaseContainer* bc=nullptr;
    const BaseList2D* link=nullptr;
    const InExcludeData* list=nullptr;
    Int32 GetType()const{return type;}
    Int32 GetInt32()const{return static_cast<Int32>(integer);}
    std::int64_t GetInt64()const{return integer;}
    double GetFloat()const{return real;}
    const Vector& GetVector()const{return vec;}
    const Matrix& GetMatrix()const{return matrix;}
    const BaseTime& GetTime()const{return time;}
    const GeData& GetFilename()const{return *this;}
    const maxon::String& GetString()const{return text;}
    const BaseContainer* GetContainer()const{return bc;}
    const BaseList2D* GetLink(const BaseDocument*)const{return link;}
    template<class T> const T* GetCustomDataType()const{return list;}
};
struct BaseContainer {
    Int32 id=0;
    std::vector<std::pair<Int32,GeData>> items;
    Int32 GetId()const{return id;}
    Int32 GetIndexId(Int32 i)const{return static_cast<std::size_t>(i)<items.size()?items[i].first:NOTOK;}
    const GeData* GetIndexData(Int32 i)const{return static_cast<std::size_t>(i)<items.size()?&items[i].second:nullptr;}
};
struct InExcludeData {
    const BaseList2D* node=nullptr;
    const BaseContainer* entry=nullptr;
    Int32 flags=7;
    Int32 GetObjectCount()const{return 1;}
    Int32 GetFlagCount()const{return 3;}
    Int32 GetDefaultFlag()const{return 1;}
    const BaseList2D* ObjectFromIndex(const BaseDocument*,Int32)const{return node;}
    Int32 GetFlags(Int32)const{return flags;}
    const BaseContainer* GetData(Int32)const{return entry;}
};
namespace omni {
inline Value convert_text(const maxon::String& s){return text_value(s.data(),s.size());}
}
#include "omni_gedata_observation.h"
#include "omni_key_data.h"
int main(){
    using namespace omni::gedata_observation;
    BaseDocument doc;
    BaseList2D node,other,foreign;
    auto resolve=[&](const BaseList2D* p)->std::uint32_t{return p==&node?4:p==&other?8:0;};
    GeData file;file.type=DA_FILENAME;file.text="a";
    std::vector<double> raw_file;
    assert(omni::curve_observation::key_data(file,&doc,resolve,raw_file));
    assert(raw_file==std::vector<double>({-11,1,97}));
    Snapshot path;
    assert(value(file,&doc,resolve,path,0));
    GeData number;number.type=DA_LLONG;number.integer=INT64_MAX;
    GeData text;text.type=DA_STRING;text.text="a";
    GeData link;link.type=DA_ALIASLINK;link.link=&other;
    BaseContainer sub;sub.id=99;sub.items={{1,number},{2,text},{3,link}};
    InExcludeData list;list.node=&node;list.entry=&sub;
    GeData value_data;value_data.type=CUSTOMDATATYPE_INEXCLUDE_LIST;value_data.list=&list;
    Snapshot a,b;
    assert(value(value_data,&doc,resolve,a));
    assert((a.references==std::vector<std::uint32_t>{4,8}));
    assert(value(value_data,&doc,resolve,b)&&a.tokens==b.tokens);
    sub.items[0].second.integer=INT64_MAX-1;
    b={};assert(value(value_data,&doc,resolve,b)&&a.tokens!=b.tokens);
    sub.items[0].second.integer=INT64_MAX;
    sub.items[1].second.text="b";
    b={};assert(value(value_data,&doc,resolve,b)&&a.tokens!=b.tokens);
    sub.items[2].second.link=&foreign;
    b={};assert(!value(value_data,&doc,resolve,b));
    sub.items[2].second.link=nullptr;
    b={};assert(!value(value_data,&doc,resolve,b));
    sub.items[2].second.link=&other;
    sub.items[0].second.type=999;
    b={};assert(!value(value_data,&doc,resolve,b));
    std::vector<double> encoded;
    BaseContainer record{17,{{2,text},{2,number},{9,link}}};
    GeData container_value;container_value.type=DA_CONTAINER;container_value.bc=&record;
    auto resource=[&](const BaseList2D* p){return p==&other?1u:0u;};
    assert(omni::curve_observation::key_data(container_value,&doc,resource,encoded));
    assert(encoded[0]==-10&&encoded[1]==encoded.size()-2&&encoded[2]==17&&encoded[3]==2);
    omni::native_call::RealBuffer prior{encoded};
    assert(omni::curve_observation::matches_container(prior,prior));
    prior.values.back()+=1;
    assert(!omni::curve_observation::matches_container(omni::native_call::RealBuffer{encoded},prior));
    record.items.push_back({11,container_value});
    assert(!omni::curve_observation::key_data(container_value,&doc,resource,encoded));
    GeData recursive;recursive.type=DA_CONTAINER;recursive.bc=&sub;
    sub.items={{1,recursive}};
    b={};assert(!value(value_data,&doc,resolve,b));
    sub.items.clear();
    for(Int32 i=0;i<257;++i)sub.items.push_back({i,number});
    b={};assert(!value(value_data,&doc,resolve,b));
    GeData real;real.type=DA_REAL;real.real=std::numeric_limits<double>::infinity();
    b={};assert(!value(real,&doc,resolve,b));
}
