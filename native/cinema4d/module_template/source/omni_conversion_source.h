#pragma once
#include "omni_geometry_storage.h"
namespace omni::external::modeling {
inline bool convertible_tags(BaseObject* source,bool animation=false){
    std::size_t seen=0;
    unsigned storage=0;
    for(auto* tag=source->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>16||tag->GetFirstCTrack()||tag->GetFirstShader())return false;
        if(source->GetType()==Opolygon){
            auto* mesh=static_cast<PolygonObject*>(source);
            const auto kind=geometry_storage::inspect(tag,mesh->GetPointCount(),mesh->GetPolygonCount(),storage);
            if(kind==geometry_storage::Kind::invalid)return false;
            if(kind==geometry_storage::Kind::valid)continue;
        }
        if(tag->GetType()!=Tphong&&!(source->GetType()==Opolygon&&
           (tag->GetType()==Tuvw||tag->GetType()==Tnormal||tag->GetType()==Tvertexmap)))return false;
    }
    return (animation||!source->GetFirstCTrack())&&!source->GetFirstShader();
}
inline bool join_source(BaseObject* source,Int32& points,Int32& faces){
    points=0;faces=0;
    if(!source||source->GetType()!=Onull||source->GetFirstTag()||source->GetFirstCTrack()||source->GetFirstShader())return false;
    std::size_t count=0;
    for(auto* child=source->GetDown();child;child=child->GetNext()){
        if(++count>16||child->GetType()!=Opolygon||!convertible_tags(child)||child->GetDown())return false;
        auto* mesh=static_cast<PolygonObject*>(child);
        const auto p=mesh->GetPointCount();
        const auto f=mesh->GetPolygonCount();
        if(mesh->GetNgonCount()||p<3||f<1||!mesh_topology::fits(p,f)||!mesh_topology::fits(points+p,faces+f))return false;
        points+=p;faces+=f;
    }
    return count>=2;
}
}
