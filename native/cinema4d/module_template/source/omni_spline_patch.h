#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
namespace omni::external::modeling {
// Patch the same flattened layout used by Observation::observe_mesh.
// No allocation or topology resizing is permitted on an attached spline.
enum class TangentRule { none,length,direction,soft };
inline bool check_handles(const std::vector<double>& before,const std::vector<double>& after,TangentRule rule){
    if(rule==TangentRule::none||before.size()!=after.size()||before.size()<5||
       !(before[0]>=3&&before[0]<=before.size()&&before[0]==std::floor(before[0]))||
       before[0]!=before[2]||(before[1]!=0&&before[1]!=1))return false;
    const auto count=static_cast<std::size_t>(before[0]);
    const auto start=5+3*count+2*static_cast<std::size_t>(before[1]);
    if(start+6*count!=after.size()||!std::equal(before.begin(),before.begin()+start,after.begin()))return false;
    const bool closed=before[1]?before[start-1]!=0:before[4]!=0;
    for(std::size_t i=0;i<count;++i){
        auto left=after.data()+start+6*i;
        auto right=left+3;
        for(int j=0;j<6;++j)if(!std::isfinite(left[j])||std::abs(left[j])>1e12)return false;
        const auto a=std::hypot(left[0],left[1],left[2]),b=std::hypot(right[0],right[1],right[2]);
        if(rule==TangentRule::soft&&!closed&&(i==0||i+1==count)){
            if((i==0?b:a)==0)return false;
            continue;
        }
        if(a==0||b==0)return false;
        const auto dot=left[0]*right[0]+left[1]*right[1]+left[2]*right[2];
        if(rule==TangentRule::length){
            if(std::abs(a-b)>1e-7*std::max(a,b))return false;
        }else if(std::abs(dot/(a*b)+1.)>1e-7)return false;
    }
    return true;
}
enum class KnotOrder { reverse,up,down,hard };
inline bool remap_knots(std::vector<double>& values,KnotOrder order){
    if(values.size()<5||!(values[0]>=2&&values[0]<=values.size()&&std::floor(values[0])==values[0])||
       (values[1]!=0&&values[1]!=1)||(values[2]!=0&&values[2]!=values[0]))return false;
    const auto count=static_cast<std::size_t>(values[0]);
    const auto handles=5+3*count+2*static_cast<std::size_t>(values[1]);
    const bool bezier=values[2]!=0;
    if(values.size()!=handles+(bezier?6*count:0)||(values[1]&&values[handles-2]!=values[0]))return false;
    if(order==KnotOrder::hard){
        if(!bezier)return false;
        std::fill(values.begin()+handles,values.end(),0.);return true;
    }
    const auto before=values;
    for(std::size_t i=0;i<count;++i){
        const auto src=order==KnotOrder::reverse?count-1-i:order==KnotOrder::up?(i+1)%count:(i+count-1)%count;
        for(std::size_t j=0;j<3;++j)values[5+3*i+j]=before[5+3*src+j];
        if(bezier)for(std::size_t j=0;j<6;++j)
            values[handles+6*i+j]=before[handles+6*src+(order==KnotOrder::reverse?(j+3)%6:j)];
    }
    return true;
}
struct SplinePatch {
    template<class T>
    static bool prepare(std::vector<double>& expected,bool segments,int offset,const std::vector<T>& values){
        if(expected.size()<5||offset<0||values.empty())return false;
        for(int i=0;i<3;++i)if(!(expected[i]>=0&&expected[i]<=expected.size()&&std::floor(expected[i])==expected[i]))return false;
        const std::size_t points=expected[0],count=expected[1],handles=expected[2];
        if(expected.size()!=5+3*points+2*count+6*handles)return false;
        const auto width=segments?2u:6u;
        if(values.size()%width||offset+values.size()/width>(segments?count:handles))return false;
        const auto start=5+3*points+(segments?0:2*count)+static_cast<std::size_t>(offset)*width;
        for(auto x:values)if(!std::isfinite(double(x))||std::abs(double(x))>1e7)return false;
        std::copy(values.begin(),values.end(),expected.begin()+start);
        if(!segments)return handles==points;
        std::size_t total=0;
        for(std::size_t i=5+3*points;i<expected.size()-6*handles;i+=2){
            const auto n=expected[i],closed=expected[i+1];
            if((closed!=0&&closed!=1)||n<2+closed||n>points||std::floor(n)!=n)return false;
            total+=static_cast<std::size_t>(n);
        }
        return total==points;
    }
};
}
