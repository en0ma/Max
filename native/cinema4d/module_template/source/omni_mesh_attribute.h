#pragma once
#include <cmath>
#include <vector>
namespace omni::external::modeling {
// An object receiver is unambiguous only if there is a single matching tag.
// Recheck explicit tag membership even after the lease has resolved.
template<class Tag>
Tag* attribute_tag(Tag* first,int type,Tag* requested){
    Tag* found=nullptr;
    unsigned count=0;
    for(auto* tag=first;tag;tag=tag->GetNext()){
        if(++count>1024)return nullptr;
        if(tag->GetType()!=type||(requested&&requested!=tag))continue;
        if(found)return nullptr;
        found=tag;
    }
    return found;
}
inline bool normal_vectors(const std::vector<double>& values){
    if(values.empty()||values.size()%12)return false;
    for(std::size_t i=0;i<values.size();i+=3){
        const auto length=std::hypot(values[i],values[i+1],values[i+2]);
        if(!std::isfinite(length)||std::abs(length-1)>1e-4)return false;
    }
    return true;
}
}
