#pragma once
#include <algorithm>
#include <vector>
#include <utility>
namespace omni::external {
// Append passes, edit guarded Blend channels and remove session-created leaves in LIFO order.
// The complete path/kind/name tree is compared on publication and reopen.
struct PassOrder {
    using Path=std::vector<unsigned>;
    struct Item {
        int kind;
        maxon::String name;
        Path path;
        bool diffuse=false,shadow=false;
        bool operator==(const Item&)const=default;
    };
    std::vector<Item> saved;
    std::vector<MultipassObject*> created;
    std::vector<MultipassObject*> originals;
    bool edited=false;
    Path pending;
    static bool channels(MultipassObject* pass,Item& item){
        if(item.kind!=VPBUFFER_BLEND)return true;
        const auto& data=pass->GetDataInstanceRef();
        for(const int key:{MULTIPASSOBJECT_DIFFUSE,MULTIPASSOBJECT_SHADOW}){
            const auto* raw=data.GetDataPointer(key);
            if(raw&&(raw->GetType()!=DA_LONG||(raw->GetInt32()!=0&&raw->GetInt32()!=1)))return false;
        }
        item.diffuse=data.GetBool(MULTIPASSOBJECT_DIFFUSE,false);
        item.shadow=data.GetBool(MULTIPASSOBJECT_SHADOW,false);
        return true;
    }
    static bool collect_tree(RenderData* root,std::vector<Item>& items,std::vector<MultipassObject*>& nodes){
        if(!root||!root->GetDocument())return false;
        items.clear();nodes.clear();
        auto walk=[&](auto&& self,MultipassObject* first,Path path)->bool{
            unsigned index=0;
            for(auto* p=first;p;p=p->GetNext(),++index){
                if(path.size()>32||nodes.size()>=256||p->GetType()!=Zmultipass||
                   p->GetDocument()!=root->GetDocument()||std::find(nodes.begin(),nodes.end(),p)!=nodes.end())return false;
                auto here=path;here.push_back(index);
                nodes.push_back(p);
                items.push_back({p->GetDataInstanceRef().GetInt32(MULTIPASSOBJECT_TYPE),p->GetName(),here});
                if(!channels(p,items.back()))return false;
                auto* child=p->GetDown();
                if(child&&(child->GetType()!=Zmultipass||!self(self,static_cast<MultipassObject*>(child),here)))return false;
            }
            return true;
        };
        return walk(walk,root->GetFirstMultipass(),{});
    }
    static bool collect(RenderData* root,std::vector<Item>& items,MultipassObject*& tail){
        std::vector<MultipassObject*> nodes;
        if(!collect_tree(root,items,nodes))return false;
        tail=nullptr;
        for(std::size_t i=0;i<items.size();++i)if(items[i].path.size()==1)tail=nodes[i];
        return true;
    }
    bool verify(RenderData* root)const{
        if(!edited)return true;
        std::vector<Item> actual;std::vector<MultipassObject*> nodes;
        return collect_tree(root,actual,nodes)&&saved==actual;
    }
    bool blend(RenderData* root,MultipassObject* target,Item& current,bool write=false){
        std::vector<Item> actual;std::vector<MultipassObject*> nodes;
        if(!pending.empty()||!collect_tree(root,actual,nodes)||(edited&&(saved!=actual||originals!=nodes)))return false;
        const auto it=std::find(nodes.begin(),nodes.end(),target);
        if(it==nodes.end())return false;
        const auto& item=actual[it-nodes.begin()];
        if(item.kind!=VPBUFFER_BLEND||item.path.size()!=1||target->GetDown())return false;
        if(write){
            if(std::count_if(actual.begin(),actual.end(),[](const auto& row){
                return row.kind==VPBUFFER_BLEND&&row.path.size()==1;
            })!=1)return false;
            saved=actual;originals=nodes;
        }
        current=item;
        return true;
    }
    bool finish_blend(RenderData* root,MultipassObject* target,int key,bool desired){
        const auto it=std::find(originals.begin(),originals.end(),target);
        if(it==originals.end())return false;
        auto& item=saved[it-originals.begin()];
        if(key==MULTIPASSOBJECT_DIFFUSE)item.diffuse=desired;
        else if(key==MULTIPASSOBJECT_SHADOW)item.shadow=desired;
        else return false;
        edited=true;
        std::vector<Item> actual;std::vector<MultipassObject*> nodes;
        return collect_tree(root,actual,nodes)&&actual==saved&&nodes==originals;
    }
    bool prepare(RenderData* root,MultipassObject*& tail,bool add,int kind,MultipassObject* parent=nullptr){
        pending.clear();tail=nullptr;
        std::vector<Item> actual;std::vector<MultipassObject*> nodes;
        if(!collect_tree(root,actual,nodes)||(edited&&(saved!=actual||originals!=nodes)))return false;
        Path prefix;
        if(add&&parent){
            auto it=std::find(nodes.begin(),nodes.end(),parent);
            if(it==nodes.end())return false;
            prefix=actual[it-nodes.begin()].path;
            if(prefix.size()>=32)return false;
        }
        if(!add){
            if(created.empty())return false;
            auto it=std::find(nodes.begin(),nodes.end(),created.back());
            if(it==nodes.end()||(*it)->GetDown())return false;
            prefix=actual[it-nodes.begin()].path;prefix.pop_back();
        }
        unsigned count=0;
        for(std::size_t i=0;i<actual.size();++i){
            const auto& path=actual[i].path;
            if(path.size()!=prefix.size()+1||!std::equal(prefix.begin(),prefix.end(),path.begin()))continue;
            if(add&&actual[i].kind==kind)return false;
            tail=nodes[i];++count;
        }
        if(add?actual.size()>=256:(!tail||tail!=created.back()))return false;
        pending=prefix;pending.push_back(add?count:count-1);
        saved=std::move(actual);originals=std::move(nodes);
        return true;
    }
    bool finish(RenderData* root,MultipassObject* added,int kind){
        if(pending.empty())return false;
        const auto it=std::lower_bound(saved.begin(),saved.end(),pending,[](const Item& item,const Path& path){return item.path<path;});
        const auto index=it-saved.begin();
        if(added){
            if(it!=saved.end()&&it->path==pending)return false;
            saved.insert(it,{kind,added->GetName(),pending,kind==VPBUFFER_BLEND,false});
            originals.insert(originals.begin()+index,added);
            created.push_back(added);
        }else{
            if(created.empty()||it==saved.end()||it->path!=pending||originals[index]!=created.back())return false;
            saved.erase(it);originals.erase(originals.begin()+index);created.pop_back();
        }
        pending.clear();edited=true;
        std::vector<Item> actual;std::vector<MultipassObject*> nodes;
        return collect_tree(root,actual,nodes)&&actual==saved&&nodes==originals;
    }
};
}
