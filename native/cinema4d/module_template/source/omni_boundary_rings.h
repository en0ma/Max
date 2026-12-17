#pragma once
#include <map>
#include <array>
#include <vector>
#include <set>
#include <cstdint>
namespace omni::external::modeling {
// Trace only singly incident edges. A branch or inconsistent winding makes
// the seed ambiguous, even when one possible walk happens to close.
struct BoundaryRings {
    using Id=std::int32_t;
    using Pair=std::array<Id,2>;
    std::vector<Id> first,second,selection;
    template<class Polygon>
    bool trace(const Polygon* faces,Id count,const std::vector<Id>& seeds){
        if(!faces||count<=0||seeds.size()!=2)return false;
        std::map<Pair,int> incidence;
        auto edge=[&](Id id){
            const auto& p=faces[id/4];
            const Id v[]={p.a,p.b,p.c,p.d};
            return Pair{v[id%4],v[(id+1)%4]};
        };
        auto key=[](Pair e){if(e[1]<e[0])std::swap(e[0],e[1]);return e;};
        for(Id i=0;i<4*count;++i){
            const auto e=edge(i);
            if(e[0]!=e[1]&&++incidence[key(e)]>2)return false;
        }
        std::map<Id,std::vector<Id>> exits;
        std::map<Id,int> incoming;
        for(Id i=0;i<4*count;++i){
            const auto e=edge(i);
            if(e[0]!=e[1]&&incidence.at(key(e))==1){
                exits[e[0]].push_back(i);++incoming[e[1]];
            }
        }
        std::set<Id> visited;
        auto walk=[&](Id seed,std::vector<Id>& ring){
            if(seed<0||seed/4>=count)return false;
            auto id=seed;
            do{
                const auto e=edge(id);
                if(!visited.insert(e[0]).second||incoming[e[0]]!=1||
                   exits[e[0]].size()!=1||exits[e[0]][0]!=id||exits[e[1]].size()!=1)return false;
                ring.push_back(e[0]);selection.push_back(id);
                id=exits[e[1]][0];
            }while(id!=seed);
            return ring.size()>=3;
        };
        return walk(seeds[0],first)&&walk(seeds[1],second)&&first.size()==second.size();
    }
};
}
