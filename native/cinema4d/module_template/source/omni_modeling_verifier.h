#pragma once
#include "omni_triangulation_verifier.h"
#include <map>

namespace omni::external::modeling {
// These commands keep polygon slots. Observe the SDK's corner indices and
// the point coordinates already validated by Observation::observe_mesh.
class FaceEdit {
    using Face=triangulation::Face;
    using Key=std::pair<std::int32_t,std::size_t>;
    std::vector<Face> source;
    std::vector<bool> selected;
    bool disconnect=false;
    bool preserve=false;
    // Unselected faces share their original points. Selected faces either
    // share a partition, or each occupies its own partition.
    std::map<Key,std::int32_t> partitions;
    Key key(std::size_t face,std::int32_t point)const{
        return {point,!selected[face]?0:preserve?1:face+1};
    }
    static unsigned width(const Face& face){return face[2]==face[3]?3:4;}
public:
    template<class Polygon,class Selected>
    bool prepare(const Polygon* faces,std::int32_t count,std::int32_t points,Selected active,
                 bool separate,bool keep_groups){
        if(!faces||count<1||points<3)return false;
        source.clear();selected.clear();partitions.clear();
        disconnect=separate;preserve=keep_groups;
        std::vector<bool> used(static_cast<std::size_t>(points),false);
        for(std::int32_t i=0;i<count;++i){
            const auto& f=faces[i];
            source.push_back({f.a,f.b,f.c,f.d});
            selected.push_back(active(i));
            const auto& face=source.back();
            for(unsigned j=0;j<width(face);++j){
                const auto id=face[j];
                if(id<0||id>=points||std::find(face.begin(),face.begin()+j,id)!=face.begin()+j)return false;
                used[id]=true;
                if(disconnect)partitions.emplace(key(i,id),-1);
            }
        }
        if(std::find(selected.begin(),selected.end(),true)==selected.end())return false;
        // An already disjoint region has no seam to open. Loose points
        // lack an attributable corner, so exclude them before mutation.
        return !disconnect||(partitions.size()>used.size()&&
            std::find(used.begin(),used.end(),false)==used.end());
    }
    template<class Polygon>
    bool verify(const Polygon* faces,std::int32_t count,const std::vector<double>& before,
                const std::vector<double>& after)const{
        if(!faces||count<1||source.size()!=static_cast<std::size_t>(count)||
           before.size()<2||after.size()<2||before[1]!=count||after[1]!=count)return false;
        if(!disconnect){
            if(before[0]!=after[0]||before.size()!=after.size()||before.size()<2+4ull*count||
               !std::equal(before.begin()+2,before.end()-4ull*count,after.begin()+2))return false;
            for(std::size_t i=0;i<source.size();++i){
                const auto& f=faces[i];
                const Face live{f.a,f.b,f.c,f.d};
                const auto n=width(source[i]);
                if(width(live)!=n)return false;
                const auto start=std::find(source[i].begin(),source[i].begin()+n,live[0])-source[i].begin();
                if(start==n)return false;
                for(unsigned j=1;j<n;++j){
                    const auto corner=(start+(selected[i]?n-j:j))%n;
                    if(live[j]!=source[i][corner])return false;
                }
            }
            return true;
        }
        if(after[0]!=partitions.size()||after.size()!=2+3*partitions.size()+4*source.size())return false;
        auto assigned=partitions;
        std::vector<bool> used(partitions.size(),false);
        for(std::size_t i=0;i<source.size();++i){
            const auto& f=faces[i];
            const Face live{f.a,f.b,f.c,f.d};
            if(width(live)!=width(source[i]))return false;
            for(unsigned j=0;j<width(live);++j){
                const auto old=source[i][j],id=live[j];
                if(id<0||static_cast<std::size_t>(id)>=used.size())return false;
                auto& match=assigned.at(key(i,old));
                if(match<0){
                    if(used[id])return false;
                    used[id]=true;match=id;
                }
                if(id!=match)return false;
                const auto from=2+3ull*old,to=2+3ull*id;
                if(from+3>before.size()||!std::equal(before.begin()+from,before.begin()+from+3,after.begin()+to))return false;
            }
        }
        return std::find(used.begin(),used.end(),false)==used.end();
    }
};
}
