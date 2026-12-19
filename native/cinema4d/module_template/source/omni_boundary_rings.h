#pragma once
#include <map>
#include "omni_mesh_connectivity.h"
#include "omni_triangulation_verifier.h"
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
    bool trace(const Polygon* faces,Id count,const std::vector<Id>& seeds,bool patch=false){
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
        return walk(seeds[0],first)&&walk(seeds[1],second)&&(patch||first.size()==second.size());
    }

    // A connected oriented manifold with these two exact boundaries and
    // Euler characteristic zero is an annulus. Check vertex fans too, so
    // two sheets touching at one vertex cannot masquerade as a bridge.
    bool annulus(const std::vector<triangulation::Face>& sides,Id oldCount,Id newCount)const{
        if(sides.empty()||first.size()<3||second.size()<3||newCount<oldCount)return false;
        std::set<Pair> rim;
        std::set<Id> boundary;
        for(const auto* ring:{&first,&second}){
            for(std::size_t i=0;i<ring->size();++i){
                boundary.insert((*ring)[i]);
                rim.insert({(*ring)[(i+1)%ring->size()],(*ring)[i]});
            }
        }
        std::map<Pair,Id> directed;
        std::map<Id,std::map<Id,Id>> fans;
        Components components(sides.size());
        for(std::size_t i=0;i<sides.size();++i){
            const auto& f=sides[i];
            const int n=f[2]==f[3]?3:4;
            for(int j=0;j<n;++j){
                const Id a=f[j],b=f[(j+1)%n];
                if(a<0||a>=newCount||(a<oldCount&&!boundary.count(a))||
                   std::find(f.begin(),f.begin()+j,a)!=f.begin()+j||
                   !directed.emplace(Pair{a,b},static_cast<Id>(i)).second||
                   !fans[a].emplace(f[(j+n-1)%n],b).second)return false;
            }
        }
        if(fans.size()!=boundary.size()+static_cast<std::size_t>(newCount-oldCount)||
           2*(fans.size()+sides.size())!=directed.size()+rim.size())return false;
        for(const auto& item:directed){
            const auto& edge=item.first;
            auto other=directed.find({edge[1],edge[0]});
            if(other!=directed.end())components.connect(item.second,other->second);
            else if(!rim.erase(edge))return false;
        }
        if(!rim.empty())return false;
        for(std::size_t i=1;i<sides.size();++i)
            if(components.root(static_cast<Id>(i))!=components.root(0))return false;
        for(auto& entry:fans){
            auto& fan=entry.second;
            auto start=fan.begin()->first;
            if(boundary.count(entry.first)){
                std::set<Id> targets;
                for(const auto& step:fan)targets.insert(step.second);
                for(const auto& step:fan)if(!targets.count(step.first)){start=step.first;break;}
            }
            auto v=start;
            while(fan.count(v)){
                const auto next=fan.at(v);
                fan.erase(v);
                v=next;
            }
            if(!fan.empty()||((v==start)==(boundary.count(entry.first)!=0)))return false;
        }
        return true;
    }
};
}
