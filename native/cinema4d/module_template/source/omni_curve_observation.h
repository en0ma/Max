#pragma once
// Included by native_artifacts after the Cinema SDK declarations.
// Read-only observation, no curve creation and no animation execution.
namespace omni::curve_observation {
struct Key {
    BaseTime time;
    BaseTime left;
    BaseTime right;
    double value=0;
    double left_value=0;
    double right_value=0;
    Int32 interpolation=0;
    bool equal(const Key& other)const {
        const auto near=[](double a,double b){return std::isfinite(a)&&std::isfinite(b)&&std::abs(a-b)<=1e-7+1e-12*std::abs(a);};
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
    std::vector<Key> keys;
    bool equal(const Track& other)const {
        if(category!=other.category||before!=other.before||after!=other.after||
            evaluation!=other.evaluation||curve_present!=other.curve_present||keys.size()!=other.keys.size())return false;
        for(std::size_t i=0;i<keys.size();++i)if(!keys[i].equal(other.keys[i]))return false;
        return true;
    }
};
inline bool collect(const CTrack* track,Track& out,std::size_t& budget){
    if(!track)return false;
    out={};
    out.category=track->GetTrackCategory();
    out.before=static_cast<Int32>(track->GetBefore());
    out.after=static_cast<Int32>(track->GetAfter());
    out.evaluation=static_cast<Int32>(track->GetEvaluationMode());
    const auto* curve=track->GetCurve(CCURVE::CURVE);
    out.curve_present=curve!=nullptr;
    if(!curve)return true;
    const auto count=curve->GetKeyCount();
    if(count<0||count>512||static_cast<std::size_t>(count)>budget)return false;
    // Data/plugin key payloads need their own exact codec. Do not project
    // them as numeric values and pretend that state was independently seen.
    if(count&&out.category!=CTRACK_CATEGORY_VALUE)return false;
    budget-=static_cast<std::size_t>(count);
    for(Int32 i=0;i<count;++i){
        const auto* key=curve->GetKey(i);
        if(!key)return false;
        Key row;
        row.time=key->GetTime();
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
}
