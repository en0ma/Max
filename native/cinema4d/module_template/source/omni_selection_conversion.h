#pragma once
#include <vector>
#include <algorithm>
#include <cstdint>
namespace omni::external::modeling {
// A polygon contributes all its vertices. A point selection contributes
// only faces whose entire vertex set is present.
template<class Face>
bool converted_selection(const Face* faces,int count,int points,bool to_points,
                         const std::vector<std::int32_t>& source,std::vector<std::int32_t>& expected){
    if(!faces||count<=0||points<=0||source.empty())return false;
    std::vector<bool> selected(to_points?count:points),result(to_points?points:count);
    for(auto i:source){
        if(i<0||static_cast<std::size_t>(i)>=selected.size()||selected[i])return false;
        selected[i]=true;
    }
    for(int i=0;i<count;++i){
        const auto& face=faces[i];
        bool complete=true;
        for(auto p:{face.a,face.b,face.c,face.d}){
            if(p<0||p>=points)return false;
            if(to_points){if(selected[i])result[p]=true;}
            else if(!selected[p])complete=false;
        }
        if(!to_points)result[i]=complete;
    }
    expected.clear();
    for(std::size_t i=0;i<result.size();++i)if(result[i])expected.push_back(static_cast<std::int32_t>(i));
    return true;
}
}
