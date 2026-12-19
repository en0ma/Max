#pragma once
#include "omni_typed_wire.h"
#include <algorithm>
namespace omni::external {
// Staging stores copied numbers only. A discontinuity discards every partial page.
struct PlaUpload {
    enum class State { rejected,pending,complete };
    native_call::RealBuffer staged;
    std::uint32_t receiver=0,next=0;
    int total=0;
    bool moving=false;
    native_call::TimeValue destination{};
    bool pending()const{return !staged.values.empty();}
    void reset(){*this=PlaUpload{};}
    State accept(const typed_wire::Request& r,bool move,native_call::RealBuffer& out){
        using namespace native_call;
        auto reject=[&]{reset();return State::rejected;};
        const unsigned base=move?2:1;
        if(!r.receiver||!r.sequence||r.count!=base+2||!valid_arg<RealBuffer>(r.arguments[0])||
           (move&&!valid_arg<TimeValue>(r.arguments[1]))||!valid_arg<std::int32_t>(r.arguments[base])||
           !valid_arg<std::int32_t>(r.arguments[base+1]))return reject();
        const auto& page=std::get<RealBuffer>(r.arguments[0]).values;
        const auto target=move?std::get<TimeValue>(r.arguments[1]):TimeValue{};
        const auto size=std::get<std::int32_t>(r.arguments[base]);
        const auto start=std::get<std::int32_t>(r.arguments[base+1]);
        if(size<=4090||size>1048578||start<0||start>=size||static_cast<std::size_t>(start)!=staged.values.size()||
           page.size()!=std::min<std::size_t>(bulk_limit,size-start))return reject();
        if(!start){
            if(page[3]!=-9||!valid_time({page[0],page[1]})||page[2]<1||page[2]>349524||
               std::floor(page[2])!=page[2]||(page[4]!=0&&page[4]!=page[2])||5+3*page[2]+6*page[4]!=size)return reject();
            total=size;moving=move;receiver=r.receiver;destination=target;
        }else if(size!=total||r.sequence!=next||receiver!=r.receiver||moving!=move||
                 target.numerator!=destination.numerator||target.denominator!=destination.denominator)return reject();
        staged.values.insert(staged.values.end(),page.begin(),page.end());
        next=r.sequence+1;
        if(staged.values.size()<static_cast<std::size_t>(size))return State::pending;
        out=std::move(staged);reset();return State::complete;
    }
};
}
