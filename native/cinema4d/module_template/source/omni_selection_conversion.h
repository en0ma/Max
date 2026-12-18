#pragma once
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdint>
namespace omni::external::modeling {
template<class Face>
bool point_ring(const Face* faces,int count,int points,const std::vector<int>& source,std::vector<int>& expected){
    if(!faces||count<1||points<1||source.empty())return false;
    std::vector<bool> seeds(points),result(points);
    for(int i:source){
        if(i<0||i>=points||seeds[i])return false;
        seeds[i]=result[i]=true;
    }
    for(int i=0;i<count;++i){
        const auto& f=faces[i];
        const int corners[]={f.a,f.b,f.c,f.d,f.a};
        for(int j=0;j<4;++j){
            const int a=corners[j],b=corners[j+1];
            if(a<0||b<0||a>=points||b>=points)return false;
            if(seeds[a])result[b]=true;
            if(seeds[b])result[a]=true;
        }
    }
    expected.clear();
    for(int i=0;i<points;++i)if(result[i])expected.push_back(i);
    return expected.size()>source.size();
}
template<class Point>
bool reflected_points(const Point* points,int count,const std::vector<int>& source,int axis,double tolerance,
                      std::vector<int>& result){
    if(!points||count<1||axis<0||axis>2||source.empty()||!(tolerance>0&&tolerance<=100)||
       source.size()*static_cast<std::size_t>(count)>16777216)return false;
    result.clear();
    for(int i:source){
        if(i<0||i>=count)return false;
        const auto& p=points[i];
        int found=-1;
        for(int j=0;j<count;++j){
            const auto& q=points[j];
            const double x=q.x-(axis==0?-p.x:p.x),y=q.y-(axis==1?-p.y:p.y),z=q.z-(axis==2?-p.z:p.z);
            if(x*x+y*y+z*z<=tolerance*tolerance){
                if(found!=-1)return false;
                found=j;
            }
        }
        if(found<0)return false;
        result.push_back(found);
    }
    std::sort(result.begin(),result.end());
    return std::adjacent_find(result.begin(),result.end())==result.end();
}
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
