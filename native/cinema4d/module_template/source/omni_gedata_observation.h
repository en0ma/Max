#pragma once
// Shared, bounded native value observation. Tokens are integers small enough
// that the managed snapshot's tolerance cannot conceal a one-token change.
// No native addresses, object memory dumps, or opaque plugin bytes.
#include "omni_native_call.h"
// The embedding supplies the Cinema SDK declarations and convert_text.
#include <bit>
#include <vector>
#include <cmath>
#include <cstdint>
namespace omni::gedata_observation {
struct Snapshot {
    std::vector<double> tokens;
    std::vector<std::uint32_t> references;
    bool reference(std::uint32_t id){
        if(!id||references.size()>=1024||!add(id))return false;
        references.push_back(id);return true;
    }
    bool add(double v){
        if(!std::isfinite(v)||tokens.size()>=4096)return false;
        tokens.push_back(v);return true;
    }
    bool bits(std::uint64_t n){
        return add(static_cast<double>(n>>32))&&add(static_cast<double>(n&0xffffffffu));
    }
    bool real(double v){return std::isfinite(v)&&bits(std::bit_cast<std::uint64_t>(v==0?0.0:v));}
    bool vector(const Vector& v){return real(v.x)&&real(v.y)&&real(v.z);}
    bool text(const maxon::String& str){
        const auto value=omni::convert_text(str);
        if(value.kind!=omni::ValueKind::text||!add(static_cast<double>(value.text_size)))return false;
        for(std::size_t i=0;i<value.text_size;++i)
            if(!add(static_cast<unsigned char>(value.text[i])))return false;
        return true;
    }
};
template<class Resolve>
bool value(const GeData& data,const BaseDocument* doc,Resolve resolve,Snapshot& out,unsigned depth=0);
template<class Resolve>
bool container(const BaseContainer* bc,const BaseDocument* doc,Resolve resolve,Snapshot& out,unsigned depth=0){
    if(depth>=8||!out.add(bc?1:0))return false;
    if(!bc)return true;
    if(!out.add(bc->GetId()))return false;
    for(Int32 i=0;i<=256;++i){
        const auto id=bc->GetIndexId(i);
        if(id==NOTOK)return out.add(0);
        if(i==256||!out.add(1)||!out.add(id))return false;
        const auto* entry=bc->GetIndexData(i);
        if(!entry||!value(*entry,doc,resolve,out,depth+1))return false;
    }
    return false;
}
template<class Resolve>
bool value(const GeData& data,const BaseDocument* doc,Resolve resolve,Snapshot& out,unsigned depth){
    if(depth>=8||!out.add(data.GetType()))return false;
    switch(data.GetType()){
        case DA_NIL:return true;
        case DA_LONG:return out.add(data.GetInt32());
        case DA_LLONG:return out.bits(static_cast<std::uint64_t>(data.GetInt64()));
        case DA_REAL:return out.real(data.GetFloat());
        case DA_VECTOR:return out.vector(data.GetVector());
        case DA_MATRIX:{
            const auto& m=data.GetMatrix();
            return out.vector(m.off)&&out.vector(m.sqmat.v1)&&out.vector(m.sqmat.v2)&&out.vector(m.sqmat.v3);
        }
        case DA_TIME:{
            const auto& t=data.GetTime();
            return native_call::valid_time({t.GetNumerator(),t.GetDenominator()})&&out.real(t.GetNumerator())&&out.real(t.GetDenominator());
        }
        case DA_FILENAME:return out.text(data.GetFilename().GetString());
        case DA_STRING:return out.text(data.GetString());
        case DA_CONTAINER:return container(data.GetContainer(),doc,resolve,out,depth+1);
        case DA_ALIASLINK:{
            // A null resolution can also mean a broken/foreign link. Do not
            // equate those cases with an intentionally empty link.
            if(!doc)return false;
            const auto* target=data.GetLink(doc);
            const auto id=target?resolve(target):0;
            return out.reference(id);
        }
        case CUSTOMDATATYPE_INEXCLUDE_LIST:{
            if(!doc)return false;
            const auto* list=data.GetCustomDataType<InExcludeData>();
            if(!list)return false;
            const auto count=list->GetObjectCount();
            if(count<0||count>8||!out.add(count)||!out.add(list->GetFlagCount())||!out.add(list->GetDefaultFlag()))return false;
            for(Int32 i=0;i<count;++i){
                const auto* target=list->ObjectFromIndex(doc,i);
                const auto id=target?resolve(target):0;
                if(!out.reference(id)||!out.add(list->GetFlags(i))||
                   !container(list->GetData(i),doc,resolve,out,depth+1))return false;
            }
            return true;
        }
        default:return false;
    }
}
}
