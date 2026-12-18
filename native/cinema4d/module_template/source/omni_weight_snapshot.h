#pragma once
#include <algorithm>
#include <array>
#include <vector>
#include <cmath>
namespace omni::external {
struct WeightSnapshot {
    using MatrixValues=std::array<double,12>;
    using RestValues=std::array<double,49>;
    MatrixValues geometry{};
    std::vector<RestValues> rest;
    template<class Matrix>
    static MatrixValues matrix(const Matrix& m){
        return {m.off.x,m.off.y,m.off.z,m.sqmat.v1.x,m.sqmat.v1.y,m.sqmat.v1.z,
                m.sqmat.v2.x,m.sqmat.v2.y,m.sqmat.v2.z,m.sqmat.v3.x,m.sqmat.v3.y,m.sqmat.v3.z};
    }
    template<class Values>
    static bool finite(const Values& v){
        return std::all_of(v.begin(),v.end(),[](double x){return std::isfinite(x);});
    }
    template<class State>
    static bool rest_values(const State& s,RestValues& result){
        const std::array<MatrixValues,4> matrices={matrix(s.m_bMg),matrix(s.m_bMi),matrix(s.m_oMg),matrix(s.m_oMi)};
        for(std::size_t i=0;i<matrices.size();++i)
            std::copy(matrices[i].begin(),matrices[i].end(),result.begin()+12*i);
        result.back()=s.m_Len;
        return finite(result);
    }
    int points=0;
    std::vector<unsigned> joints;
    std::vector<float> weights;
    bool operator==(const WeightSnapshot&)const=default;
    template<class Tag,class Doc,class Resolve>
    bool collect(Tag* tag,Doc* doc,int count,std::size_t& budget,Resolve resolve){
        const int n=tag->GetJointCount();
        if(n<0||n>1024||count<0||13ull+n*(50ull+count)>budget)return false;
        budget-=13ull+n*(50ull+count);
        points=count;joints.clear();weights.clear();rest.clear();
        geometry=matrix(tag->GetGeomMg());
        if(!finite(geometry))return false;
        for(int i=0;i<n;++i){
            auto* joint=tag->GetJoint(i,doc);
            if(!joint)return false;
            const auto id=resolve(joint);
            if(!id||std::find(joints.begin(),joints.end(),id)!=joints.end())return false;
            joints.push_back(id);
            rest.emplace_back();
            if(!rest_values(tag->GetJointRestState(i),rest.back()))return false;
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
            if(joints.size()>=1024||13+(joints.size()+1)*(50ull+points)>2097152)return false;
            joints.push_back(id);rest.emplace_back();weights.resize(weights.size()+points);return true;
        }
        const auto begin=weights.begin()+(it-joints.begin())*points;
        if(std::any_of(begin,begin+points,[](float w){return w!=0;}))return false;
        weights.erase(begin,begin+points);rest.erase(rest.begin()+(it-joints.begin()));joints.erase(it);return true;
    }
    bool accept_added_rest(const WeightSnapshot& observed,unsigned id){
        if(joints.empty()||joints.back()!=id||observed.joints!=joints||
           rest.size()!=joints.size()||observed.rest.size()!=rest.size()||!finite(observed.rest.back()))return false;
        rest.back()=observed.rest.back();
        return true;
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
