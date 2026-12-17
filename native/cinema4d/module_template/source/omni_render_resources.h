#pragma once
#include <vector>
#include <algorithm>
namespace omni::external {
// Rewalk the active settings and video post chain before using any lease.
// Reopen compares owner position, type and name instead of saved pointers.
class RenderResources {
    struct Lease {
        BaseDocument* doc;
        RenderData* root;
        BaseList2D* node;
        int index,type;
        maxon::String name;
    };
    std::vector<Lease> leases;
    static bool locate(RenderData* root,int index,BaseList2D*& value){
        value=nullptr;
        if(!root||index<0||index>256)return false;
        if(!index){value=root;return true;}
        std::vector<BaseVideoPost*> seen;
        for(auto* p=root->GetFirstVideoPost();p;p=p->GetNext()){
            if(seen.size()>=256||std::find(seen.begin(),seen.end(),p)!=seen.end())return false;
            seen.push_back(p);
            if(static_cast<int>(seen.size())==index)value=p;
        }
        return true;
    }
public:
    static constexpr unsigned base=0x10000000u;
    BaseList2D* resolve(BaseDocument* doc,unsigned id,bool reopen=false)const{
        if(!doc||id<=base||id-base>leases.size())return nullptr;
        const auto& lease=leases[id-base-1];
        auto* root=doc->GetActiveRenderData();
        BaseList2D* value=nullptr;
        if(!locate(root,lease.index,value)||!value)return nullptr;
        if(doc==lease.doc){
            if(root!=lease.root||value!=lease.node)return nullptr;
        }else if(!reopen)return nullptr;
        return value->GetDocument()==doc&&value->GetType()==lease.type&&value->GetName()==lease.name?value:nullptr;
    }
    bool issue(BaseDocument* doc,unsigned previous,unsigned& id){
        id=0;
        if(!doc||(previous&&!resolve(doc,previous)))return false;
        const int index=previous?leases[previous-base-1].index+1:0;
        auto* root=doc->GetActiveRenderData();
        BaseList2D* value=nullptr;
        if(!locate(root,index,value))return false;
        if(!value)return true;
        if(value->GetDocument()!=doc)return false;
        for(unsigned i=0;i<leases.size();++i){
            if(leases[i].index==index&&resolve(doc,base+i+1)==value){id=base+i+1;return true;}
        }
        if(leases.size()>=512)return false;
        leases.push_back({doc,root,value,index,value->GetType(),value->GetName()});
        id=base+static_cast<unsigned>(leases.size());
        return true;
    }
    bool settings(unsigned id)const{return id>base&&id-base<=leases.size()&&!leases[id-base-1].index;}
};
}
