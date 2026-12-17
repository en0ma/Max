#pragma once
#include "omni_curve_observation.h"
#include "omni_typed_wire.h"
namespace omni::curve_observation {
inline bool numeric_snapshot(const CTrack* track,Track& snapshot){
    std::size_t budget=512;
    return track&&track->GetTrackCategory()==CTRACK_CATEGORY_VALUE&&collect(track,snapshot,budget);
}

inline bool page(const Track& track,Int32 offset,Int32 count,native_call::RealBuffer& out){
    if(track.category!=CTRACK_CATEGORY_VALUE||offset<0||static_cast<std::size_t>(offset)>track.keys.size()||
       count<1||count>256||track.keys.size()>512)return false;
    auto& data=out.values;
    data={static_cast<double>(track.keys.size()),static_cast<double>(offset),track.curve_present?1.:0.,
          static_cast<double>(track.before),static_cast<double>(track.after),static_cast<double>(track.evaluation)};
    auto append=[&](const BaseTime& time,double value){
        const native_call::TimeValue t{time.GetNumerator(),time.GetDenominator()};
        if(!native_call::valid_time(t)||!std::isfinite(value))return false;
        data.insert(data.end(),{t.numerator,t.denominator,value});
        return true;
    };
    for(std::size_t i=offset;i<track.keys.size()&&i<static_cast<std::size_t>(offset+count);++i){
        const auto& key=track.keys[i];
        if(key.data_key||!append(key.time,key.value))return false;
        switch(static_cast<CINTERPOLATION>(key.interpolation)){
            case CINTERPOLATION::SPLINE:data.push_back(0.);break;
            case CINTERPOLATION::LINEAR:data.push_back(1.);break;
            case CINTERPOLATION::STEP:data.push_back(2.);break;
            default:return false;
        }
        if(!append(key.left,key.left_value)||!append(key.right,key.right_value))return false;
    }
    return native_call::valid_buffer(out);
}

struct Insertion {
    BaseTime time,left,right;
    double value=0,left_value=0,right_value=0;
    CINTERPOLATION interpolation=CINTERPOLATION::SPLINE;
    bool explicit_mode=false,handles=false;
    bool parse(const typed_wire::Request& r,Int32 fps){
        using namespace native_call;
        const auto& args=r.arguments;
        if(fps<1||(r.count!=2&&r.count!=3&&r.count!=6)||!valid_arg<double>(args[1]))return false;
        value=std::get<double>(args[1]);
        if(std::abs(value)>1e9)return false;
        if(valid_arg<Int32>(args[0])){
            const auto frame=std::get<Int32>(args[0]);
            if(frame<0||frame>1000000)return false;
            time=BaseTime(frame,fps);
        }else if(valid_arg<TimeValue>(args[0])){
            const auto t=std::get<TimeValue>(args[0]);
            if(t.numerator<0||t.numerator*fps>1000000.*t.denominator)return false;
            time=BaseTime(t.numerator,t.denominator);
        }else return false;
        explicit_mode=r.count>=3;
        handles=r.count==6;
        if(!explicit_mode)return true;
        if(!valid_arg<TextValue>(args[2]))return false;
        const auto& name=std::get<TextValue>(args[2]).value;
        if(name=="SPLINE")interpolation=CINTERPOLATION::SPLINE;
        else if(name=="LINEAR")interpolation=CINTERPOLATION::LINEAR;
        else if(name=="STEP")interpolation=CINTERPOLATION::STEP;
        else return false;
        if(!handles)return true;
        if(interpolation!=CINTERPOLATION::SPLINE||!valid_arg<TimeValue>(args[3])||
           !valid_arg<TimeValue>(args[4])||!valid_arg<RealBuffer>(args[5]))return false;
        const auto l=std::get<TimeValue>(args[3]),h=std::get<TimeValue>(args[4]);
        const auto& v=std::get<RealBuffer>(args[5]).values;
        if(l.numerator>0||h.numerator<0||v.size()!=2||std::abs(v[0])>1e9||std::abs(v[1])>1e9)return false;
        left=BaseTime(l.numerator,l.denominator);
        right=BaseTime(h.numerator,h.denominator);
        left_value=v[0];right_value=v[1];
        return true;
    }
    bool verified(const Track& prior,const Track& live)const{
        if(prior.category!=live.category||prior.before!=live.before||prior.after!=live.after||
           prior.evaluation!=live.evaluation||!live.curve_present||live.keys.size()!=prior.keys.size()+1)return false;
        std::size_t i=0;
        bool found=false;
        for(const auto& key:live.keys){
            if(key.time==time){
                if(found||key.data_key)return false;
                auto expected=key;
                expected.value=value;
                if(explicit_mode)expected.interpolation=static_cast<Int32>(interpolation);
                if(handles){
                    expected.left=left;expected.right=right;
                    expected.left_value=left_value;expected.right_value=right_value;
                }
                if(!expected.equal(key))return false;
                found=true;
            }else if(i>=prior.keys.size()||!prior.keys[i++].equal(key))return false;
        }
        return found&&i==prior.keys.size();
    }
};
}
