#pragma once
#include <cmath>
#include <vector>
namespace omni::curve_observation {
// Use the public key parameter and copy its variable tags while the GeData
// is alive. The SDK owns both tags. Never retain them in the track snapshot.
inline bool pla_payload(const CKey* key,const BaseList2D* owner,std::vector<double>& payload){
    if(!key||!owner||!owner->IsInstanceOf(Opoint))return false;
    GeData data;
    if(!key->GetParameter(ConstDescID(DescLevel(CK_PLA_DATA,CUSTOMDATATYPE_PLA,0)),data,DESCFLAGS_GET::NONE)||
       data.GetType()!=CUSTOMDATATYPE_PLA)return false;
    auto* pla=data.GetCustomDataTypeWritable<PLAData>();
    if(!pla)return false;
    PointTag* positions=nullptr;
    TangentTag* handles=nullptr;
    pla->GetVariableTags(positions,handles);
    const auto* points=static_cast<const PointObject*>(owner);
    const auto count=points->GetPointCount();
    if(!positions||count<1||count>349524||positions->GetDataCount()!=count)return false;
    const auto tangents=handles?handles->GetDataCount():0;
    if(tangents<0||(tangents&&tangents!=count)||3+3*count+6*tangents>1048576)return false;
    const auto* xyz=positions->GetDataAddressR();
    const auto* pairs=tangents?handles->GetDataAddressR():nullptr;
    if(!xyz||(tangents&&!pairs))return false;
    payload={-9.,double(count),double(tangents)};
    auto append=[&](const auto& v){
        for(double x:{v.x,v.y,v.z}){
            if(!std::isfinite(x))return false;
            payload.push_back(x);
        }
        return true;
    };
    for(int i=0;i<count;++i)if(!append(xyz[i]))return false;
    for(int i=0;i<tangents;++i)if(!append(pairs[i].vl)||!append(pairs[i].vr))return false;
    return true;
}
}
