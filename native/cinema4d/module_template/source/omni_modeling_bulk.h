#pragma once
namespace omni::external::modeling {
// Complete mesh payload: the exact dimensions and typed flat native buffers.
// The owner never returns writable SDK pointers to the caller.
struct MeshInput {
    Int32 points=0;
    Int32 polygons=0;
    const native_call::RealBuffer* coordinates=nullptr;
    const native_call::IndexBuffer* indices=nullptr;
    bool parse(const typed_wire::Request& r){
        if(r.count!=4||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1])||
           !valid_arg<native_call::RealBuffer>(r.arguments[2])||!valid_arg<native_call::IndexBuffer>(r.arguments[3]))return false;
        points=std::get<std::int32_t>(r.arguments[0]);
        polygons=std::get<std::int32_t>(r.arguments[1]);
        coordinates=&std::get<native_call::RealBuffer>(r.arguments[2]);
        indices=&std::get<native_call::IndexBuffer>(r.arguments[3]);
        if(points<3||points>1365||polygons<1||polygons>1024||
           coordinates->values.size()!=3*static_cast<std::size_t>(points)||
           indices->values.size()!=4*static_cast<std::size_t>(polygons))return false;
        for(auto v:coordinates->values)if(std::abs(v)>1e7)return false;
        for(Int32 i=0;i<polygons;++i){
            const auto offset=4*static_cast<std::size_t>(i);
            const auto a=indices->values[offset];
            const auto b=indices->values[offset+1];
            const auto c=indices->values[offset+2];
            const auto d=indices->values[offset+3];
            for(auto index:{a,b,c,d})if(index<0||index>=points)return false;
            if(a==b||a==c||b==c||d==a||d==b)return false;
        }
        return true;
    }
    bool write(PolygonObject* mesh)const{
        if(!mesh||mesh->GetPointCount()!=points||mesh->GetPolygonCount()!=polygons||mesh->GetNgonCount()!=0)return false;
        auto* p=mesh->GetPointW();
        auto* f=mesh->GetPolygonW();
        if(!p||!f)return false;
        for(Int32 i=0;i<points;++i){
            const auto o=3*static_cast<std::size_t>(i);
            p[i]=Vector(coordinates->values[o],coordinates->values[o+1],coordinates->values[o+2]);
        }
        for(Int32 i=0;i<polygons;++i){
            const auto o=4*static_cast<std::size_t>(i);
            f[i]=CPolygon(indices->values[o],indices->values[o+1],indices->values[o+2],indices->values[o+3]);
        }
        if(!mesh->Message(MSG_UPDATE))return false;
        return matches(mesh);
    }
    bool matches(const PolygonObject* mesh)const{
        if(!mesh||mesh->GetPointCount()!=points||mesh->GetPolygonCount()!=polygons||mesh->GetNgonCount()!=0)return false;
        const auto* p=mesh->GetPointR();
        const auto* f=mesh->GetPolygonR();
        if(!p||!f)return false;
        for(Int32 i=0;i<points;++i){
            const auto o=3*static_cast<std::size_t>(i);
            if(!near(p[i].x,coordinates->values[o])||!near(p[i].y,coordinates->values[o+1])||!near(p[i].z,coordinates->values[o+2]))return false;
        }
        for(Int32 i=0;i<polygons;++i){
            const auto o=4*static_cast<std::size_t>(i);
            if(f[i].a!=indices->values[o]||f[i].b!=indices->values[o+1]||f[i].c!=indices->values[o+2]||f[i].d!=indices->values[o+3])return false;
        }
        return true;
    }
};
}
