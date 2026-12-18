#pragma once
// Included by native_artifacts after the Cinema SDK declarations.
// Read-only observation, no curve creation and no animation execution.
#include <cmath>
#include <cstdint>
#include <vector>
#include <utility>
namespace omni::curve_observation {
// Split integral rational components into exactly representable small limbs.
// The managed snapshot's numeric tolerance is less than one at limb scale.
template<class Sink>
bool append_time(const BaseTime& time,Sink& sink){
    const double n=time.GetNumerator();
    const double d=time.GetDenominator();
    constexpr double limit=9007199254740991.0;
    if(!std::isfinite(n)||!std::isfinite(d)||std::abs(n)>limit||d<1||d>limit||
       std::floor(n)!=n||std::floor(d)!=d)return false;
    constexpr std::int64_t radix=4294967296LL;
    const auto num=static_cast<std::int64_t>(n);
    const auto den=static_cast<std::int64_t>(d);
    return sink.add(static_cast<double>(num/radix))&&sink.add(static_cast<double>(num%radix))&&
           sink.add(static_cast<double>(den/radix))&&sink.add(static_cast<double>(den%radix));
}
struct Key {
    BaseTime time;
    BaseTime left;
    BaseTime right;
    double value=0;
    double left_value=0;
    double right_value=0;
    Int32 interpolation=0;
    bool data_key=false;
    std::vector<double> data;
    bool equal(const Key& other)const {
        const auto near=[](double a,double b){return std::isfinite(a)&&std::isfinite(b)&&std::abs(a-b)<=1e-7+1e-12*std::abs(a);};
        if(data_key!=other.data_key)return false;
        if(data_key)return time==other.time&&data==other.data;
        return time==other.time&&left==other.left&&right==other.right&&interpolation==other.interpolation&&
            near(value,other.value)&&near(left_value,other.left_value)&&near(right_value,other.right_value);
    }
};
struct Track {
    Int32 category=0;
    Int32 before=0;
    Int32 after=0;
    Int32 evaluation=0;
    bool curve_present=false;
    bool plugin=false;
    std::vector<Key> keys;
    bool equal(const Track& other)const {
        if(plugin!=other.plugin||category!=other.category||before!=other.before||after!=other.after||
            evaluation!=other.evaluation||curve_present!=other.curve_present||keys.size()!=other.keys.size())return false;
        for(std::size_t i=0;i<keys.size();++i)if(!keys[i].equal(other.keys[i]))return false;
        return true;
    }
};
template<class ObserveData>
inline bool collect(const CTrack* track,Track& out,std::size_t& budget,ObserveData observe_data,bool plugin_payload=false){
    if(!track)return false;
    out={};
    out.category=track->GetTrackCategory();
    if(plugin_payload){
        if(out.category!=CTRACK_CATEGORY_PLUGIN)return false;
        out.plugin=true;
        out.category=CTRACK_CATEGORY_DATA;
    }
    out.before=static_cast<Int32>(track->GetBefore());
    out.after=static_cast<Int32>(track->GetAfter());
    out.evaluation=static_cast<Int32>(track->GetEvaluationMode());
    const auto* curve=track->GetCurve(CCURVE::CURVE);
    out.curve_present=curve!=nullptr;
    if(!curve)return true;
    const auto count=curve->GetKeyCount();
    if(count<0||count>4096||static_cast<std::size_t>(count)>budget)return false;
    // Data/plugin key payloads need their own exact codec. Do not project
    // them as numeric values and pretend that state was independently seen.
    if(count&&out.category!=CTRACK_CATEGORY_VALUE&&out.category!=CTRACK_CATEGORY_DATA)return false;
    budget-=static_cast<std::size_t>(count);
    for(Int32 i=0;i<count;++i){
        const auto* key=curve->GetKey(i);
        if(!key)return false;
        Key row;
        row.time=key->GetTime();
        if(!std::isfinite(row.time.Get()))return false;
        if(out.category==CTRACK_CATEGORY_DATA){
            row.data_key=true;
            if(!observe_data(key,row.data)||row.data.empty()||row.data.size()>(plugin_payload?1048576u:4096u))return false;
            out.keys.push_back(std::move(row));
            continue;
        }
        row.left=key->GetTimeLeft();
        row.right=key->GetTimeRight();
        row.value=key->GetValue();
        row.left_value=key->GetValueLeft();
        row.right_value=key->GetValueRight();
        row.interpolation=static_cast<Int32>(key->GetInterpolation());
        if(!std::isfinite(row.time.Get())||!std::isfinite(row.left.Get())||!std::isfinite(row.right.Get())||!row.equal(row))return false;
        out.keys.push_back(std::move(row));
    }
    return true;
}
inline bool collect(const CTrack* track,Track& out,std::size_t& budget){
    return collect(track,out,budget,[](const CKey*,std::vector<double>&){return false;});
}
}
