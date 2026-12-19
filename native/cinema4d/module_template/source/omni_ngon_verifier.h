#pragma once
#include "omni_triangulation_verifier.h"
#include <map>
#include <set>

namespace omni::external::modeling {
// The SDK chooses the tessellation. Compare oriented boundaries, group
// membership and triangle equivalents without assuming a particular diagonal.
class NewNgon {
    using Id=std::int32_t;
    using Edge=std::array<Id,2>;
    using Face=triangulation::Face;
    std::map<Face,Id> existing;
    std::set<Id> vertices;
    std::set<Edge> boundary;
    template<class Polygon>
    static Face key(const Polygon& f){
        if(f.c!=f.d)return triangulation::oriented_quad({f.a,f.b,f.c,f.d});
        const auto t=triangulation::oriented({f.a,f.b,f.c});
        return {t[0],t[1],t[2],t[2]};
    }
    static unsigned size(const Face& f){return f[2]==f[3]?3:4;}
public:
    template<class Polygon>
    bool prepare(const Polygon* polys,const std::vector<Id>& groups,Id points,const std::vector<Id>& loop){
        if(!polys||groups.empty()||loop.size()<3||loop.size()>4096)return false;
        for(std::size_t i=0;i<loop.size();++i){
            if(loop[i]<0||loop[i]>=points||!vertices.insert(loop[i]).second)return false;
            boundary.insert({loop[i],loop[(i+1)%loop.size()]});
        }
        for(std::size_t i=0;i<groups.size();++i){
            const auto f=key(polys[i]);
            if(!existing.emplace(f,groups[i]).second)return false;
            for(unsigned j=0;j<size(f);++j)
                if(boundary.count({f[j],f[(j+1)%size(f)]}))return false;
        }
        return true;
    }
    template<class Polygon>
    bool verify(const Polygon* polys,const std::vector<Id>& groups)const{
        if(!polys||groups.size()<=existing.size())return false;
        auto remaining=existing;
        std::map<Id,Id> forward,reverse;
        Id created=-1;
        std::set<Edge> edges;
        std::size_t triangles=0;
        for(std::size_t i=0;i<groups.size();++i){
            const auto f=key(polys[i]);
            const auto found=remaining.find(f);
            if(found!=remaining.end()){
                const auto old=found->second;
                if(forward.emplace(old,groups[i]).first->second!=groups[i]||
                   reverse.emplace(groups[i],old).first->second!=old)return false;
                remaining.erase(found);
                continue;
            }
            if(created<0)created=groups[i];
            if(created!=groups[i])return false;
            triangles+=size(f)-2;
            for(unsigned j=0;j<size(f);++j){
                const Id a=f[j],b=f[(j+1)%size(f)];
                if(!vertices.count(a)||a==b||!edges.insert({a,b}).second)return false;
            }
        }
        if(!remaining.empty()||reverse.count(created)||triangles+2!=vertices.size())return false;
        std::set<Edge> outside;
        for(auto e:edges)if(!edges.count({e[1],e[0]}))outside.insert(e);
        return outside==boundary;
    }
};
}
