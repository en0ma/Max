#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <numeric>
#include <vector>

namespace omni::external::modeling {
// Connectivity witnesses for native output. No geometry or selection writes.
class Components {
    std::vector<std::int32_t> parent;
public:
    explicit Components(std::size_t size):parent(size){std::iota(parent.begin(),parent.end(),0);}
    std::int32_t root(std::int32_t id){
        while(parent[id]!=id){
            parent[id]=parent[parent[id]];
            id=parent[id];
        }
        return id;
    }
    void connect(std::int32_t a,std::int32_t b){
        a=root(a);b=root(b);
        if(a!=b)parent[std::max(a,b)]=std::min(a,b);
    }
};

// Neighbor requires valid point indices and at most two polygons per edge.
// The collapsed c/d slot of a triangle does not represent a fourth edge.
template<class Polygon>
bool valid_edge_source(const Polygon* faces,std::int32_t count,std::int32_t points){
    if(!faces||count<1||points<3)return false;
    std::vector<std::array<std::int32_t,2>> edges;
    edges.reserve(4ull*count);
    for(std::int32_t i=0;i<count;++i){
        const auto& p=faces[i];
        const std::int32_t v[]={p.a,p.b,p.c,p.d};
        const int n=p.c==p.d?3:4;
        for(int j=0;j<n;++j){
            const auto a=v[j],b=v[(j+1)%n];
            if(a<0||a>=points||std::find(v,v+j,a)!=v+j)return false;
            edges.push_back({std::min(a,b),std::max(a,b)});
        }
    }
    std::sort(edges.begin(),edges.end());
    for(std::size_t i=2;i<edges.size();++i)if(edges[i]==edges[i-2])return false;
    return true;
}

// Verify shared, oppositely directed edges within each observed native
// N-gon. Sorting the edge records avoids quadratic face-pair scans.
template<class Polygon>
bool connected_groups(const Polygon* faces,const std::vector<std::int32_t>& groups){
    if(!faces||groups.empty())return false;
    using Edge=std::array<std::int32_t,5>; // group, endpoints, direction, face
    std::vector<Edge> edges;
    Components components(groups.size());
    for(std::size_t i=0;i<groups.size();++i){
        const auto& p=faces[i];
        const std::int32_t v[]={p.a,p.b,p.c,p.d};
        const int n=p.c==p.d?3:4;
        if(groups[i]<0||static_cast<std::size_t>(groups[i])>=groups.size())return false;
        for(int j=0;j<n;++j){
            const auto a=v[j],b=v[(j+1)%n];
            if(a==b||a<0)return false;
            edges.push_back({groups[i],std::min(a,b),std::max(a,b),a<b?1:0,static_cast<std::int32_t>(i)});
        }
    }
    std::sort(edges.begin(),edges.end());
    for(std::size_t i=1;i<edges.size();++i){
        const auto& a=edges[i-1];const auto& b=edges[i];
        if(!std::equal(a.begin(),a.begin()+3,b.begin()))continue;
        if(a[3]==b[3])return false;
        components.connect(a[4],b[4]);
    }
    std::vector<std::int32_t> roots(groups.size(),-1);
    for(std::size_t i=0;i<groups.size();++i){
        auto& root=roots[groups[i]];
        const auto actual=components.root(static_cast<std::int32_t>(i));
        if(root!=-1&&root!=actual)return false;
        root=actual;
    }
    return true;
}
}
