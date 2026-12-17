#pragma once
#include <algorithm>
#include <vector>
namespace omni::external {
// Preorder starts at the main take. No pointer survives a request.
struct TakeCameras {
    struct Edit {int index;unsigned camera;};
    std::vector<Edit> edits;
    static bool walk(BaseTake* first,std::vector<BaseTake*>& order,unsigned depth=0){
        for(auto* t=first;t;t=t->GetNext()){
            if(depth>=64||order.size()>=1024||std::find(order.begin(),order.end(),t)!=order.end())return false;
            order.push_back(t);
            if(!walk(t->GetDown(),order,depth+1))return false;
        }
        return true;
    }
    static BaseTake* find(TakeData* data,int index){
        std::vector<BaseTake*> order;
        return index>=0&&data&&walk(data->GetMainTake(),order)&&static_cast<unsigned>(index)<order.size()?order[index]:nullptr;
    }
    static constexpr unsigned editor=0x1fffffffu;
    static bool identify(BaseDocument* doc,const Scope& scope,BaseObject* object,unsigned& id){
        id=scope.identity(object);
        if(!object)return true;
        if(id)return object->GetDocument()==doc&&object->GetType()==Ocamera;
        auto* draw=doc->GetRenderBaseDraw();
        if(!draw||object!=draw->GetEditorCamera())return false;
        id=editor;return true;
    }
    static bool effective(BaseDocument* doc,const Scope& scope,int index,int& source,unsigned& id){
        auto* data=doc->GetTakeData();
        std::vector<BaseTake*> order;
        if(!data||index<0||!walk(data->GetMainTake(),order)||static_cast<unsigned>(index)>=order.size())return false;
        auto* take=order[index];
        BaseTake* origin=nullptr;
        auto* object=take->GetEffectiveCamera(data,origin);
        if(!origin||!object||!identify(doc,scope,object,id))return false;
        for(int depth=0;take&&depth<64;++depth){
            if(take==origin){
                const auto it=std::find(order.begin(),order.begin()+index+1,origin);
                if(it==order.begin()+index+1)return false;
                source=static_cast<int>(it-order.begin());
                return true;
            }
            take=take->GetUp();
        }
        return false;
    }
    static bool read(BaseDocument* doc,const Scope& scope,int index,unsigned& id){
        auto* data=doc->GetTakeData();
        auto* take=find(data,index);
        if(!take)return false;
        return identify(doc,scope,take->GetCamera(data),id);
    }
    bool verify(BaseDocument* doc,const Scope& scope)const{
        if(edits.empty())return true;
        auto* data=doc->GetTakeData();
        std::vector<BaseTake*> order;
        if(!data||!walk(data->GetMainTake(),order))return false;
        unsigned id=0;
        for(const auto& e:edits)if(static_cast<unsigned>(e.index)>=order.size()||
            !identify(doc,scope,order[e.index]->GetCamera(data),id)||id!=e.camera)return false;
        return true;
    }
    Status set(BaseDocument* doc,const Scope& scope,int index,unsigned id){
        auto* data=doc->GetTakeData();
        auto* take=find(data,index);
        const auto* entry=scope.get(id);
        auto* camera=entry?entry->object:nullptr;
        if(id==editor){
            auto* draw=doc->GetRenderBaseDraw();
            camera=draw?draw->GetEditorCamera():nullptr;
            if(!camera)return Status::invalid_arguments;
        }
        if(!take||(!id&&!index)||(id&&id!=editor&&(!camera||camera->GetDocument()!=doc||camera->GetType()!=Ocamera)))
            return Status::invalid_arguments;
        take->SetCamera(data,camera);
        Scope live;
        unsigned actual=0;
        if(!live.collect(doc,&scope)||!scope.same_members(live)||!read(doc,live,index,actual)||actual!=id)return Status::failed;
        for(auto& e:edits)if(e.index==index){e.camera=id;return Status::ok;}
        edits.push_back({index,id});
        return Status::ok;
    }
};
}
