#pragma once
#include "omni_curve_observation.h"
#include "omni_typed_wire.h"
namespace omni::curve_observation {
inline bool numeric_snapshot(const CTrack* track,Track& snapshot){
    std::size_t budget=4096;
    return track&&track->GetTrackCategory()==CTRACK_CATEGORY_VALUE&&collect(track,snapshot,budget);
}

inline bool page(const Track& track,Int32 offset,Int32 count,native_call::RealBuffer& out){
    if((track.category!=CTRACK_CATEGORY_VALUE&&track.category!=CTRACK_CATEGORY_DATA)||offset<0||static_cast<std::size_t>(offset)>track.keys.size()||
       count<1||count>256||track.keys.size()>4096)return false;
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
        if(key.data_key){
            if(track.category!=CTRACK_CATEGORY_DATA||key.data.size()<2||!append(key.time,key.data[1]))return false;
            const auto kind=key.data[0];
            data.push_back(kind);
            data.insert(data.end(),key.data.begin()+2,key.data.end());
            if(kind==-10){
                if(key.data.size()<3||key.data.size()>2046||key.data[1]!=static_cast<double>(key.data.size()-2))return false;
            }else if(kind==-9){
                if(!track.plugin||key.data.size()<6||key.data.size()>native_call::bulk_limit-8||
                   key.data[1]<1||(key.data[2]!=0&&key.data[2]!=key.data[1])||
                   3+3*key.data[1]+6*key.data[2]!=key.data.size())return false;
            }else if(kind==-7||kind==-11){
                if(key.data.size()>96||key.data[1]!=static_cast<double>(key.data.size()-2))return false;
            }else if(kind==-6){
                if(key.data.size()!=13)return false;
            }else{
                if(key.data.size()!=4)return false;
                data.insert(data.end(),4,0.);
            }
            continue;
        }
        if(track.category!=CTRACK_CATEGORY_VALUE||!append(key.time,key.value))return false;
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

namespace omni::curve_observation {
// Compare the exact observed key, including handles, before touching a curve.
struct Replacement {
    std::size_t index=0;
    Key desired;
    native_call::RealBuffer requested;
    static bool decode(const native_call::RealBuffer& buffer,Key& key){
        const auto& v=buffer.values;
        if(v.size()!=10||!native_call::valid_buffer(buffer)||std::abs(v[2])>1e9||
           std::abs(v[6])>1e9||std::abs(v[9])>1e9||v[4]>0||v[7]<0)return false;
        if(!native_call::valid_time({v[0],v[1]})||!native_call::valid_time({v[4],v[5]})||
           !native_call::valid_time({v[7],v[8]}))return false;
        if(v[3]!=0&&v[3]!=1&&v[3]!=2)return false;
        key.interpolation=static_cast<Int32>(v[3]==0?CINTERPOLATION::SPLINE:
            v[3]==1?CINTERPOLATION::LINEAR:CINTERPOLATION::STEP);
        key.time=BaseTime(v[0],v[1]);key.value=v[2];
        key.left=BaseTime(v[4],v[5]);key.left_value=v[6];
        key.right=BaseTime(v[7],v[8]);key.right_value=v[9];
        return true;
    }
    bool prepare(const Track& prior,const native_call::RealBuffer& expected,const native_call::RealBuffer& change){
        Key original;
        if(!decode(expected,original)||!decode(change,desired)||expected.values==change.values||
           expected.values[0]!=change.values[0]||expected.values[1]!=change.values[1])return false;
        requested=change;
        return locate(prior,expected);
    }
    bool locate(const Track& prior,const native_call::RealBuffer& expected){
        Key original;
        if(prior.category==CTRACK_CATEGORY_DATA){
            const auto& v=expected.values;
            if(v.size()<4||v.size()>(prior.plugin?1048578u:2048u)||!native_call::valid_time({v[0],v[1]}))return false;
            original.time=BaseTime(v[0],v[1]);
        }else if(!decode(expected,original))return false;
        index=prior.keys.size();
        for(std::size_t i=0;i<prior.keys.size();++i)if(prior.keys[i].time==original.time){
            if(index!=prior.keys.size())return false;
            index=i;
        }
        if(prior.plugin&&expected.values.size()>native_call::bulk_limit-6){
            if(index>=prior.keys.size())return false;
            const auto& key=prior.keys[index];
            const auto& v=expected.values;
            return key.data_key&&key.data.size()+2==v.size()&&v[3]==-9&&key.data[0]==-9&&key.data[1]==v[2]&&
                   v[0]==key.time.GetNumerator()&&v[1]==key.time.GetDenominator()&&
                   std::equal(key.data.begin()+2,key.data.end(),v.begin()+4);
        }
        native_call::RealBuffer current;
        return index<prior.keys.size()&&page(prior,static_cast<Int32>(index),1,current)&&
            current.values.size()==expected.values.size()+6&&std::equal(expected.values.begin(),expected.values.end(),current.values.begin()+6);
    }
    bool timeline(const Track& prior,const native_call::TimeValue* destination,Int32 fps,
                  Track& expected,Int32& position)const{
        if(index>=prior.keys.size()||fps<=0)return false;
        expected=prior;
        auto key=prior.keys[index];
        expected.keys.erase(expected.keys.begin()+index);
        position=-1;
        if(!destination)return true;
        if(!native_call::valid_time(*destination)||
           std::abs(destination->numerator)*fps>1000000.*destination->denominator)return false;
        key.time=BaseTime(destination->numerator,destination->denominator);
        for(const auto& item:prior.keys)if(item.time==key.time)return false;
        position=0;
        for(const auto& item:expected.keys)if(item.time<key.time)++position;
        expected.keys.insert(expected.keys.begin()+position,key);
        return true;
    }
    bool verify(const Track& prior,const Track& live,native_call::RealBuffer& receipt)const{
        if(index>=prior.keys.size())return false;
        Track expected=prior;
        expected.keys[index]=desired;
        if(!expected.equal(live))return false;
        native_call::RealBuffer before,after;
        if(!page(prior,static_cast<Int32>(index),1,before)||!page(live,static_cast<Int32>(index),1,after)||
           before.values==after.values)return false;
        for(std::size_t i=0;i<10;++i){
            const auto actual=after.values[6+i];
            if(i==2||i==6||i==9){
                if(std::abs(actual)>1e9||std::abs(requested.values[i]-actual)>std::max(1e-7,1e-12*std::abs(actual)))return false;
            }else if(requested.values[i]!=actual)return false;
        }
        receipt.values.assign(before.values.begin()+6,before.values.end());
        receipt.values.insert(receipt.values.end(),after.values.begin()+6,after.values.end());
        return true;
    }
};
}
