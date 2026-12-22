#pragma once
#include <cstdint>

namespace omni::external {
// Resolve the document's render view on each call. No BaseDraw or camera
// pointer is retained across a document change or a save/reopen boundary.
struct SceneCamera {
    bool edited=false;
    std::uint32_t selected=0;
    static bool read(BaseDocument* doc,const Scope& scope,std::uint32_t& id){
        auto* draw=doc->GetRenderBaseDraw();
        if(!draw)return false;
        auto* camera=draw->GetSceneCamera(doc);
        id=scope.identity(camera);
        return !camera||(id&&camera->GetDocument()==doc&&camera->GetType()==Ocamera);
    }
    bool verify(BaseDocument* doc,const Scope& scope)const{
        std::uint32_t current=0;
        return !edited||(read(doc,scope,current)&&current==selected);
    }
    Status set(BaseDocument* doc,const Scope& scope,std::uint32_t id){
        const auto* entry=scope.get(id);
        auto* camera=entry?entry->object:nullptr;
        if(id&&(!camera||camera->GetDocument()!=doc||camera->GetType()!=Ocamera))return Status::invalid_arguments;
        auto* draw=doc->GetRenderBaseDraw();
        std::uint32_t prior=0;
        if(!draw||!read(doc,scope,prior))return Status::failed;
        if(prior!=id)draw->SetSceneCamera(camera);
        std::uint32_t current=0;
        if(!read(doc,scope,current)||current!=id)return Status::failed;
        selected=id;edited=true;
        return Status::ok;
    }
};
}
