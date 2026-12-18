// Exercise the native projection with synthetic description containers.
#include "omni_native_call.h"
#include <cassert>
#include <limits>
#include <map>
namespace native_call=omni::native_call;
using namespace omni::native_call;
using Int32=std::int32_t;
enum {DESC_UNIT,DESC_ANIMATE,DESC_EDITABLE,DESC_MINEX,DESC_MAXEX,DESC_MIN,DESC_MAX,DESC_STEP,DESC_MINSLIDER,DESC_MAXSLIDER,DESC_DEFAULT,DESC_CYCLE};
enum {DA_LONG,DA_REAL,DA_VECTOR,DA_CONTAINER};
enum class DESCFLAGS_GET {NONE};
enum class DESCFLAGS_ENABLE {NONE};
struct DescID {};
struct BaseContainer;
struct GeData {
    int type=DA_LONG;
    double value=0;
    BaseContainer* choices=nullptr;
    struct Vec {double x,y,z;};
    int GetType()const{return type;}
    int GetInt32()const{return static_cast<int>(value);}
    double GetFloat()const{return value;}
    Vec GetVector()const{return {value,2,3};}
    const BaseContainer* GetContainer()const{return choices;}
};
struct BaseContainer {
    std::map<int,GeData> entries;
    std::vector<int> ids;
    const GeData* GetDataPointer(int id)const{
        auto it=entries.find(id);
        return it==entries.end()?nullptr:&it->second;
    }
    const GeData* GetIndexData(int i)const{
        return static_cast<std::size_t>(i)<ids.size()?GetDataPointer(ids[i]):nullptr;
    }
    int GetIndexId(int i)const{return ids.at(i);}
};
struct BaseList2D {
    bool enabled=true;
    BaseContainer metadata;
    bool GetParameter(DescID,GeData&,DESCFLAGS_GET){return true;}
    bool GetEnabling(DescID,GeData,DESCFLAGS_ENABLE,BaseContainer*){return enabled;}
};
struct Fixture {
    enum class Lookup {found,absent,failed};
    static Lookup resolve(BaseList2D* node,const std::string& path,DescID&,BaseContainer& info,int& type){
        if(path=="hidden")return Lookup::absent;
        if(path=="conflict")return Lookup::failed;
        info=node->metadata;
        type=23;
        return Lookup::found;
    }
#include "omni_property_metadata.h"
};
int main(){
    BaseList2D node;
    Result result;
    auto read=[&](const char* path){return Fixture::property_metadata(&node,path,result);};
    assert(read("hidden")==Status::ok&&std::holds_alternative<VoidValue>(result));
    assert(read("conflict")==Status::failed);
    assert(read("plugin")==Status::ok);
    assert(std::get<RealBuffer>(result).values==std::vector<double>({2,23,1,0,0,0,0,0,0,0,0,0,0,0,-1}));
    node.enabled=false;
    BaseContainer cycle;
    cycle.ids={-3,7};
    for(auto id:cycle.ids)cycle.entries[id]={};
    auto& props=node.metadata.entries;
    props[DESC_UNIT]={DA_LONG,5};
    props[DESC_MIN]={DA_VECTOR,-1};
    props[DESC_STEP]={DA_REAL,0.25};
    props[DESC_MINSLIDER]={DA_REAL,-2};
    props[DESC_MAXSLIDER]={DA_REAL,8};
    props[DESC_DEFAULT]={DA_VECTOR,1};
    props[DESC_CYCLE]={DA_CONTAINER,0,&cycle};
    assert(read("plugin")==Status::ok);
    assert(std::get<RealBuffer>(result).values==std::vector<double>({2,23,0,1,5,0,0,0,0,3,-1,2,3,0,1,0.25,1,-2,1,8,3,1,2,3,2,-3,7}));
    props[DESC_STEP].value=std::numeric_limits<double>::infinity();
    assert(read("plugin")==Status::failed);
    props.erase(DESC_STEP);
    cycle.ids.resize(bulk_limit,7);
    assert(read("plugin")==Status::failed);
}
