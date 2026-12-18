#pragma once
#include <vector>
namespace omni::external {
// Only a flat active list can be extended. Removal is limited to the last
// pass appended by this owner. Existing outputs are never detached.
struct PassOrder {
    struct Item {
        int kind;
        maxon::String name;
        bool operator==(const Item&)const=default;
    };
    std::vector<Item> saved;
    std::vector<MultipassObject*> created;
    bool edited=false;
    static bool collect(RenderData* root,std::vector<Item>& items,MultipassObject*& tail){
        if(!root||!root->GetDocument())return false;
        items.clear();tail=nullptr;
        for(auto* p=root->GetFirstMultipass();p;p=p->GetNext()){
            if(items.size()>=256||p->GetType()!=Zmultipass||p->GetDown()||p->GetDocument()!=root->GetDocument())return false;
            items.push_back({p->GetDataInstanceRef().GetInt32(MULTIPASSOBJECT_TYPE),p->GetName()});
            tail=p;
        }
        return true;
    }
    bool verify(RenderData* root)const{
        if(!edited)return true;
        std::vector<Item> actual;
        MultipassObject* tail=nullptr;
        return collect(root,actual,tail)&&saved==actual;
    }
    bool prepare(RenderData* root,MultipassObject*& tail,bool add,int kind){
        if(!verify(root)||!collect(root,saved,tail))return false;
        if(!add)return tail&&!created.empty()&&created.back()==tail;
        for(const auto& item:saved)if(item.kind==kind)return false;
        return saved.size()<256;
    }
    bool finish(RenderData* root,MultipassObject* added,int kind){
        if(added){
            saved.push_back({kind,added->GetName()});
            created.push_back(added);
        }else{
            if(created.empty()||saved.empty())return false;
            saved.pop_back();created.pop_back();
        }
        edited=true;
        MultipassObject* tail=nullptr;
        std::vector<Item> actual;
        return collect(root,actual,tail)&&actual==saved&&(created.empty()||tail==created.back());
    }
};
}
