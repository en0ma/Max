#pragma once
#include "omni_native_call.h"
namespace omni::curve_observation {
inline bool matches_container(const native_call::Result& observed,const native_call::Scalar& supplied){
    const auto* current=std::get_if<native_call::RealBuffer>(&observed);
    const auto* expected=std::get_if<native_call::RealBuffer>(&supplied);
    return current&&expected&&current->values.size()>=3&&current->values.front()==-10&&current->values==expected->values;
}
// Ordered entries keep duplicate IDs. Children are length-delimited and
// retain the same type codes as scalar keys, without time or wire padding.
template<class Resolve>
bool key_data(const GeData& value,const BaseDocument* doc,Resolve resolve,std::vector<double>& payload,unsigned depth=0){
    switch(value.GetType()){
        case DA_CONTAINER:{
            const auto* container=value.GetContainer();
            if(!container||depth>=3)return false;
            payload={-10.,0.,double(container->GetId())};
            for(Int32 i=0;i<=256;++i){
                const auto id=container->GetIndexId(i);
                if(id==NOTOK){payload[1]=double(payload.size()-2);return true;}
                const auto* child=container->GetIndexData(i);
                std::vector<double> nested;
                if(i==256||!child||!key_data(*child,doc,resolve,nested,depth+1)||
                   payload.size()+2+nested.size()>2046)return false;
                payload.push_back(id);
                payload.push_back(double(nested.size()));
                payload.insert(payload.end(),nested.begin(),nested.end());
            }
            return false;
        }
        case DA_ALIASLINK:{
            if(!doc)return false;
            const auto id=resolve(value.GetLink(doc));
            if(!id||id>9999)return false;
            payload={-8.,double(id),0.,0.};break;
        }
        case DA_LONG:payload={-1.,double(value.GetInt32()),0.,0.};break;
        case DA_LLONG:{
            const auto n=static_cast<std::uint64_t>(value.GetInt64());
            payload={-5.,double(n>>32),double(n&0xffffffffu),0.};break;
        }
        case DA_MATRIX:{
            const auto& m=value.GetMatrix();
            payload={-6.};
            for(const auto& v:{m.off,m.sqmat.v1,m.sqmat.v2,m.sqmat.v3})
                payload.insert(payload.end(),{v.x,v.y,v.z});
            break;
        }
        case DA_FILENAME:
        case DA_STRING:{
            const bool file=value.GetType()==DA_FILENAME;
            const auto text=omni::convert_text(file?value.GetFilename().GetString():value.GetString());
            if(text.kind!=omni::ValueKind::text||
               !native_call::valid_utf8({std::string(text.text.data(),text.text_size)}))return false;
            payload={file?-11.:-7.,double(text.text_size)};
            for(std::size_t i=0;i<text.text_size;++i)payload.push_back(static_cast<unsigned char>(text.text[i]));
            break;
        }
        case DA_REAL:payload={-2.,value.GetFloat(),0.,0.};break;
        case DA_VECTOR:{
            const auto v=value.GetVector();
            payload={-3.,v.x,v.y,v.z};break;
        }
        case DA_TIME:{
            const auto t=value.GetTime();
            if(!native_call::valid_time({t.GetNumerator(),t.GetDenominator()}))return false;
            payload={-4.,t.GetNumerator(),t.GetDenominator(),0.};break;
        }
        default:return false;
    }
    return std::all_of(payload.begin(),payload.end(),[](double x){return std::isfinite(x);});
}
}
