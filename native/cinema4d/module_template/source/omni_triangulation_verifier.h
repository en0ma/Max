#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>
#include <utility>
namespace omni::triangulation {
// Pure observation helper. Never produces or modifies native geometry.
// A source quad admits either diagonal; orientation is preserved.
using Face=std::array<std::int32_t,4>;
struct Mapping {std::size_t face=0;std::array<unsigned,3> corners{};};
struct Candidate {std::array<std::int32_t,3> key{};Mapping map;unsigned mask=0;};
inline std::array<std::int32_t,3> oriented(std::array<std::int32_t,3> ids){
    if(ids[1]<ids[0]&&ids[1]<ids[2])return {ids[1],ids[2],ids[0]};
    if(ids[2]<ids[0]&&ids[2]<ids[1])return {ids[2],ids[0],ids[1]};
    return ids;
}
class Verifier {
    std::vector<Candidate> candidates;
    std::vector<bool> quads;
public:
    bool prepare(const std::vector<Face>& before){
        candidates.clear();quads.clear();
        if(before.empty()||before.size()>4096)return false;
        for(std::size_t i=0;i<before.size();++i){
            const auto& face=before[i];
            const bool quad=face[2]!=face[3];
            quads.push_back(quad);
            const unsigned size=quad?4:3;
            for(unsigned a=0;a<size;++a){
                if(face[a]<0)return false;
                for(unsigned b=0;b<a;++b)if(face[a]==face[b])return false;
            }
            auto add=[&](unsigned a,unsigned b,unsigned d){
                std::array<unsigned,3> corners{a,b,d};
                std::array<std::int32_t,3> ids{face[a],face[b],face[d]};
                // Rotate corner map and key together, never reverse winding.
                while(ids[0]!=*std::min_element(ids.begin(),ids.end())){
                    std::rotate(ids.begin(),ids.begin()+1,ids.end());
                    std::rotate(corners.begin(),corners.begin()+1,corners.end());
                }
                candidates.push_back({ids,{i,corners},(1u<<a)|(1u<<b)|(1u<<d)});
            };
            add(0,1,2);
            if(quad){add(0,2,3);add(0,1,3);add(1,2,3);}
        }
        std::sort(candidates.begin(),candidates.end(),[](const Candidate& a,const Candidate& b){return a.key<b.key;});
        // Coincident or duplicate input faces can make attribution ambiguous.
        for(std::size_t i=1;i<candidates.size();++i)if(candidates[i-1].key==candidates[i].key)return false;
        return true;
    }
    bool match(const std::vector<Face>& after,std::vector<Mapping>& mapping)const{
        mapping.clear();
        if(quads.empty()||after.size()!=quads.size()+static_cast<std::size_t>(std::count(quads.begin(),quads.end(),true)))return false;
        std::vector<unsigned> masks(quads.size(),0);
        std::vector<unsigned> counts(quads.size(),0);
        for(const auto& face:after){
            if(face[2]!=face[3]||face[0]==face[1]||face[0]==face[2]||face[1]==face[2])return false;
            const auto key=oriented({face[0],face[1],face[2]});
            const auto it=std::lower_bound(candidates.begin(),candidates.end(),key,[](const Candidate& a,const auto& b){return a.key<b;});
            if(it==candidates.end()||it->key!=key)return false;
            const auto index=it->map.face;
            if(counts[index]==0)masks[index]=it->mask;
            else{
                const auto common=masks[index]&it->mask;
                if(!quads[index]||counts[index]!=1||(masks[index]|it->mask)!=15||(common!=5&&common!=10))return false;
            }
            ++counts[index];
            auto result=it->map;
            // Output UV corner order follows the actual native triangle.
            for(unsigned i=0;i<3&&key[i]!=face[0];++i){
                // Rotating once for each key position before face[0].
                std::rotate(result.corners.begin(),result.corners.begin()+1,result.corners.end());
            }
            mapping.push_back(result);
        }
        for(std::size_t i=0;i<counts.size();++i)if(counts[i]!=(quads[i]?2u:1u))return false;
        return true;
    }
};

// Selection-aware observation. Reuse the same triangle attribution for all
// existing triangles and selected quads, while independently checking the
// exact oriented quads which the native command must leave unmodified.
// A quad is normalized only by cyclic rotation, never by reversing winding.
inline Face oriented_quad(Face face){
    std::rotate(face.begin(),std::min_element(face.begin(),face.end()),face.end());
    return face;
}
struct FaceMapping {std::size_t face=0;std::array<unsigned,4> corners{};};
class SelectionVerifier {
    Verifier triangles;
    std::vector<std::size_t> triangle_sources;
    std::vector<Face> originals;
    std::vector<std::pair<Face,std::size_t>> unchanged;
    std::size_t triangle_count=0;
    bool ready=false;
public:
    bool prepare(const std::vector<Face>& before,const std::vector<bool>& selected){
        ready=false;unchanged.clear();triangle_sources.clear();originals.clear();triangle_count=0;
        if(before.empty()||before.size()>4096||selected.size()!=before.size())return false;
        originals=before;
        std::vector<Face> triangulated;
        std::vector<Face> original_quads;
        for(std::size_t i=0;i<before.size();++i){
            const auto& face=before[i];
            const bool quad=face[2]!=face[3];
            const unsigned size=quad?4:3;
            for(unsigned a=0;a<size;++a){
                if(face[a]<0)return false;
                for(unsigned b=0;b<a;++b)if(face[a]==face[b])return false;
            }
            if(quad)original_quads.push_back(oriented_quad(face));
            if(quad&&!selected[i])unchanged.push_back({oriented_quad(face),i});
            else{
                triangle_sources.push_back(i);
                triangulated.push_back(face);
                triangle_count+=quad?2:1;
            }
        }
        std::sort(original_quads.begin(),original_quads.end());
        if(std::adjacent_find(original_quads.begin(),original_quads.end())!=original_quads.end())return false;
        std::sort(unchanged.begin(),unchanged.end());
        if(!triangulated.empty()&&!triangles.prepare(triangulated))return false;
        ready=true;return true;
    }
    bool match(const std::vector<Face>& after,std::vector<FaceMapping>& result)const{
        result.clear();
        if(!ready||after.size()!=triangle_count+unchanged.size())return false;
        std::vector<Face> actual_triangles;
        std::vector<std::size_t> triangle_positions;
        std::vector<std::pair<Face,std::size_t>> actual_quads;
        for(std::size_t i=0;i<after.size();++i){
            const auto& face=after[i];
            if(face[2]==face[3]){actual_triangles.push_back(face);triangle_positions.push_back(i);}
            else actual_quads.push_back({oriented_quad(face),i});
        }
        std::sort(actual_quads.begin(),actual_quads.end());
        if(actual_quads.size()!=unchanged.size()||actual_triangles.size()!=triangle_count)return false;
        std::vector<FaceMapping> observed(after.size());
        for(std::size_t i=0;i<actual_quads.size();++i){
            if(actual_quads[i].first!=unchanged[i].first)return false;
            const auto source=unchanged[i].second;
            const auto target=actual_quads[i].second;
            FaceMapping m;m.face=source;
            for(unsigned j=0;j<4;++j){
                const auto corner=std::find(originals[source].begin(),originals[source].end(),after[target][j]);
                if(corner==originals[source].end())return false;
                m.corners[j]=static_cast<unsigned>(corner-originals[source].begin());
            }
            observed[target]=m;
        }
        std::vector<Mapping> mapped;
        if(!actual_triangles.empty()&&!triangles.match(actual_triangles,mapped))return false;
        for(std::size_t i=0;i<mapped.size();++i){
            const auto& m=mapped[i];
            observed[triangle_positions[i]]={triangle_sources[m.face],{m.corners[0],m.corners[1],m.corners[2],m.corners[2]}};
        }
        result=std::move(observed);return true;
    }
    bool match(const std::vector<Face>& after)const{
        std::vector<FaceMapping> ignored;
        return match(after,ignored);
    }
};
}
