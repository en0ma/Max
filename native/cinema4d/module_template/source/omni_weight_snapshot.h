#pragma once
#include <algorithm>
#include <vector>
#include <cmath>
namespace omni::external {
struct WeightSnapshot {
    int points=0;
    std::vector<unsigned> joints;
    std::vector<float> weights;
    bool operator==(const WeightSnapshot&)const=default;
    template<class Tag,class Doc,class Resolve>
    bool collect(Tag* tag,Doc* doc,int count,std::size_t& budget,Resolve resolve){
        const int n=tag->GetJointCount();
        if(n<0||n>1024||count<0||1ull+n*(1ull+count)>budget)return false;
        budget-=1ull+n*(1ull+count);
        points=count;joints.clear();weights.clear();
        for(int i=0;i<n;++i){
            auto* joint=tag->GetJoint(i,doc);
            if(!joint)return false;
            const auto id=resolve(joint);
            if(!id||std::find(joints.begin(),joints.end(),id)!=joints.end())return false;
            joints.push_back(id);
            for(int j=0;j<points;++j){
                const auto w=tag->GetWeight(i,j);
                if(!std::isfinite(w)||w<0||w>1)return false;
                weights.push_back(static_cast<float>(w));
            }
        }
        return true;
    }
    bool change_joint(unsigned id,bool add){
        const auto it=std::find(joints.begin(),joints.end(),id);
        if(!id||add!=(it==joints.end()))return false;
        if(add){
            if(joints.size()>=1024||1+(joints.size()+1)*(1ull+points)>2097152)return false;
            joints.push_back(id);weights.resize(weights.size()+points);return true;
        }
        const auto begin=weights.begin()+(it-joints.begin())*points;
        if(std::any_of(begin,begin+points,[](float w){return w!=0;}))return false;
        weights.erase(begin,begin+points);joints.erase(it);return true;
    }
    bool patch(int joint,int point,double prior,double value){
        if(joint<0||static_cast<std::size_t>(joint)>=joints.size()||point<0||point>=points||
           !std::isfinite(value)||value<0||value>1)return false;
        auto& w=weights[joint*points+point];
        if(w!=prior||w==static_cast<float>(value))return false;
        w=static_cast<float>(value);return true;
    }
};
}
