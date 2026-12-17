#pragma once
#include "omni_surface_verifier.h"
#include <set>
namespace omni::external::modeling {
// Validated geometry snapshots. A consistent surface uses each shared edge
// once per direction. Every polygon must retain its cyclic corner set.
inline bool aligned_faces(const std::vector<double>& before,const std::vector<double>& after){
    if(before.size()<2||before.size()!=after.size()||before[0]<3||before[1]<1||
       before[0]>before.size()||before[1]>before.size())return false;
    const auto offset=2+3*static_cast<std::size_t>(before[0]);
    if(offset+4*static_cast<std::size_t>(before[1])!=before.size()||
       !std::equal(before.begin(),before.begin()+offset,after.begin()))return false;
    std::set<std::array<double,2>> directed;
    for(auto i=offset;i<after.size();i+=4){
        const auto n=after[i+2]==after[i+3]?3u:4u;
        if((before[i+2]==before[i+3])!=(n==3))return false;
        bool match=false;
        for(unsigned start=0;start<n;++start)for(unsigned delta:{1u,n-1}){
            bool equal=true;
            for(unsigned j=0;j<n;++j)if(after[i+j]!=before[i+(start+j*delta)%n])equal=false;
            if(equal)match=true;
        }
        if(!match)return false;
        for(unsigned j=0;j<n;++j){
            const auto a=after[i+j],b=after[i+(j+1)%n];
            if(a==b||!directed.insert({a,b}).second)return false;
        }
    }
    return true;
}
inline bool compacted_points(const std::vector<double>& before,const std::vector<double>& after){
    Surface source,live;
    if(!source.read(before)||!live.read(after)||source.faces!=live.faces)return false;
    std::set<std::size_t> used;
    for(auto i=2+3*source.points.size();i<before.size();++i)used.insert(static_cast<std::size_t>(before[i]));
    std::vector<Surface::Point> expected;
    for(auto id:used)expected.push_back({before[2+3*id],before[3+3*id],before[4+3*id]});
    std::sort(expected.begin(),expected.end());
    used.clear();
    for(auto i=2+3*live.points.size();i<after.size();++i)used.insert(static_cast<std::size_t>(after[i]));
    return expected==live.points&&used.size()==live.points.size();
}
}
