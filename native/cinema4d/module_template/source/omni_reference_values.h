#pragma once
#include <cmath>
#include <vector>

namespace omni::external::reference {
struct Values {
    std::vector<double> hierarchy,geometry,topology,attributes;
    static bool match(const std::vector<double>& a,const std::vector<double>& b){
        if(a.size()!=b.size())return false;
        for(std::size_t i=0;i<a.size();++i)if(!(std::abs(a[i]-b[i])<=1e-7))return false;
        return true;
    }
    const char* difference(const Values& live)const{
        if(hierarchy.empty()||!match(hierarchy,live.hierarchy))return "hierarchy";
        if(!match(geometry,live.geometry))return "geometry";
        if(topology!=live.topology)return "topology";
        if(!match(attributes,live.attributes))return "attributes";
        return "matched";
    }
};
}
