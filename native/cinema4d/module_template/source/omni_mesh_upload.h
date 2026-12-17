#pragma once
#include "omni_typed_wire.h"

namespace omni::external::modeling {
// Host and owner reserve two counts, geometry, group/hidden rows and seven
// empty component sets. No SDK object is touched while frames are pending.
struct MeshData {
    std::int32_t points=0,polygons=0;
    std::vector<double> coordinates;
    std::vector<std::int32_t> indices;
};
enum class Upload { rejected, pending, complete };
class MeshUpload {
    MeshData data;
    std::uint32_t receiver=0,next=0;
    std::array<char,35> route{};
public:
    bool pending()const{return next!=0;}
    void reset(){data={};next=0;}
    Upload accept(const typed_wire::Request& r,std::size_t budget,MeshData& result){
        using namespace native_call;
        auto reject=[&]{reset();return Upload::rejected;};
        if(!r.sequence||(r.count!=4&&r.count!=6)||!valid_arg<std::int32_t>(r.arguments[0])||
           !valid_arg<std::int32_t>(r.arguments[1])||!valid_arg<RealBuffer>(r.arguments[2])||
           !valid_arg<IndexBuffer>(r.arguments[3]))return reject();
        const auto p=std::get<std::int32_t>(r.arguments[0]),f=std::get<std::int32_t>(r.arguments[1]);
        if(p<3||f<1||11+3ull*p+6ull*f>budget)return reject();
        const auto& xyz=std::get<RealBuffer>(r.arguments[2]).values;
        const auto& ids=std::get<IndexBuffer>(r.arguments[3]).values;
        const auto po=data.coordinates.size()/3,fo=data.indices.size()/4;
        if(pending()&&(r.sequence!=next||r.receiver!=receiver||r.id!=route||p!=data.points||f!=data.polygons))return reject();
        if(r.count==6){
            if(!valid_arg<std::int32_t>(r.arguments[4])||!valid_arg<std::int32_t>(r.arguments[5])||
               std::get<std::int32_t>(r.arguments[4])!=static_cast<std::int32_t>(po)||
               std::get<std::int32_t>(r.arguments[5])!=static_cast<std::int32_t>(fo))return reject();
        }else if(pending()||xyz.size()!=3ull*p||ids.size()!=4ull*f)return reject();
        if(xyz.size()!=3*std::min(bulk_limit/3,static_cast<std::size_t>(p)-po)||
           ids.size()!=4*std::min(bulk_limit/4,static_cast<std::size_t>(f)-fo))return reject();
        for(auto v:xyz)if(!std::isfinite(v)||std::abs(v)>1e7)return reject();
        for(auto id:ids)if(id<0||id>=p)return reject();
        for(std::size_t i=0;i<ids.size();i+=4){
            const auto a=ids[i],b=ids[i+1],c=ids[i+2],d=ids[i+3];
            if(a==b||a==c||b==c||d==a||d==b)return reject();
        }
        if(!pending()){
            route=r.id;receiver=r.receiver;data.points=p;data.polygons=f;
            data.coordinates.reserve(3ull*p);data.indices.reserve(4ull*f);
        }
        data.coordinates.insert(data.coordinates.end(),xyz.begin(),xyz.end());
        data.indices.insert(data.indices.end(),ids.begin(),ids.end());
        if(data.coordinates.size()==3ull*p&&data.indices.size()==4ull*f){
            result=std::move(data);reset();return Upload::complete;
        }
        if(r.sequence==UINT32_MAX)return reject();
        next=r.sequence+1;
        return Upload::pending;
    }
};
}
