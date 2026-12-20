#pragma once
#include "omni_mesh_upload.h"
namespace omni::external::modeling {
struct MeshInput : MeshData {
    bool write(PolygonObject* mesh,const char** diagnostic=nullptr)const{
        const auto fail=[&](const char* stage){if(diagnostic)*diagnostic=stage;return false;};
        if(!mesh||mesh->GetPointCount()!=points||mesh->GetPolygonCount()!=polygons||mesh->GetNgonCount()!=0)return fail("mesh_dimensions");
        auto* p=mesh->GetPointW();
        auto* f=mesh->GetPolygonW();
        if(!p||!f)return fail("mesh_writable_arrays");
        for(Int32 i=0;i<points;++i){
            const auto o=3*static_cast<std::size_t>(i);
            p[i]=Vector(coordinates[o],coordinates[o+1],coordinates[o+2]);
        }
        for(Int32 i=0;i<polygons;++i){
            const auto o=4*static_cast<std::size_t>(i);
            f[i]=CPolygon(indices[o],indices[o+1],indices[o+2],indices[o+3]);
        }
        // MSG_UPDATE notifies geometry/bounds changes; Message() does not
        // define a universal success Boolean. Prove the write by readback.
        mesh->Message(MSG_UPDATE);
        return matches(mesh)||fail("mesh_geometry_readback");
    }
    bool matches(const PolygonObject* mesh)const{
        if(!mesh||mesh->GetPointCount()!=points||mesh->GetPolygonCount()!=polygons||mesh->GetNgonCount()!=0)return false;
        const auto* p=mesh->GetPointR();
        const auto* f=mesh->GetPolygonR();
        if(!p||!f)return false;
        for(Int32 i=0;i<points;++i){
            const auto o=3*static_cast<std::size_t>(i);
            if(!near(p[i].x,coordinates[o])||!near(p[i].y,coordinates[o+1])||!near(p[i].z,coordinates[o+2]))return false;
        }
        for(Int32 i=0;i<polygons;++i){
            const auto o=4*static_cast<std::size_t>(i);
            if(f[i].a!=indices[o]||f[i].b!=indices[o+1]||f[i].c!=indices[o+2]||f[i].d!=indices[o+3])return false;
        }
        return true;
    }
};
}
