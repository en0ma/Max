#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

namespace omni::external {
struct SplineProfile {
    const std::vector<std::int32_t>& layout;
    const std::vector<double>* handles;
    bool valid(std::size_t points,bool bezier)const{
        if(points<2||points>1365||layout.empty()||layout.size()%2||layout.size()>1364)return false;
        std::size_t total=0;
        for(std::size_t i=0;i<layout.size();i+=2){
            const auto closed=layout[i+1];
            if((closed!=0&&closed!=1)||layout[i]<2+closed||layout[i]>1365)return false;
            total+=static_cast<std::size_t>(layout[i]);
        }
        if(total!=points)return false;
        if(!handles)return true;
        if(!bezier||handles->size()!=6*points||handles->size()>4096)return false;
        for(auto v:*handles)if(!std::isfinite(v)||std::abs(v)>1e7)return false;
        return true;
    }
    template<class Spline> bool write(Spline* spline)const{
        const auto count=static_cast<std::int32_t>(layout.size()/2);
        if(count>1){
            if(!spline->ResizeObject(spline->GetPointCount(),count)||spline->GetSegmentCount()!=count)return false;
            auto* segments=spline->GetSegmentW();
            if(!segments)return false;
            for(std::int32_t i=0;i<count;++i){
                segments[i].cnt=layout[2*i];
                segments[i].closed=layout[2*i+1]!=0;
            }
        }
        if(!handles)return true;
        if(spline->GetTangentCount()!=spline->GetPointCount())return false;
        auto* tangents=spline->GetTangentW();
        if(!tangents)return false;
        for(std::size_t i=0;i<handles->size();i+=6){
            const auto* v=handles->data()+i;
            auto& left=tangents[i/6].vl;
            left.x=v[0];left.y=v[1];left.z=v[2];
            auto& right=tangents[i/6].vr;
            right.x=v[3];right.y=v[4];right.z=v[5];
        }
        return true;
    }
    template<class Spline> bool verify(const Spline* spline)const{
        if(layout.size()==2){
            if(spline->IsClosed()!=(layout[1]!=0))return false;
        }else{
            if(spline->GetSegmentCount()!=static_cast<std::int32_t>(layout.size()/2))return false;
            const auto* segments=spline->GetSegmentR();
            if(!segments)return false;
            for(std::size_t i=0;i<layout.size();i+=2)
                if(segments[i/2].cnt!=layout[i]||segments[i/2].closed!=(layout[i+1]!=0))return false;
        }
        if(!handles)return true;
        const auto* tangents=spline->GetTangentR();
        if(!tangents||spline->GetTangentCount()!=spline->GetPointCount())return false;
        std::size_t i=0;
        for(auto j=0;j<spline->GetPointCount();++j)
            for(const auto& v:{tangents[j].vl,tangents[j].vr})
                for(auto x:{v.x,v.y,v.z})if(!(std::abs(x-(*handles)[i++])<=1e-7))return false;
        return true;
    }
};
}
