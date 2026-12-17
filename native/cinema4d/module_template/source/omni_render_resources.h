#pragma once
#include <vector>
#include <algorithm>
namespace omni::external {
// Rewalk the active settings and video post or multipass chain before using any lease.
// Reopen compares owner position, type and name instead of saved pointers.
class RenderResources {
public:
    using Lookup=RenderData* (*)(BaseDocument*,int,bool,int&);
private:
    struct Lease {
        BaseDocument* doc;
        RenderData* root;
        BaseList2D* node;
        int index,type;
        Lookup lookup;
        int take,source;
        bool effective;
        maxon::String root_name;
        maxon::String name;
    };
    std::vector<Lease> leases;
    template<class T> static bool channel(T* first,int index,BaseList2D*& value){
        std::vector<T*> seen;
        for(auto* p=first;p;p=p->GetNext()){
            if(seen.size()>=256||std::find(seen.begin(),seen.end(),p)!=seen.end())return false;
            seen.push_back(p);
            if(static_cast<int>(seen.size())==index)value=p;
        }
        return true;
    }
    static bool locate(RenderData* root,int index,BaseList2D*& value){
        value=nullptr;
        if(!root||index<-256||index>256)return false;
        if(!index){value=root;return true;}
        return index<0?channel(root->GetFirstMultipass(),-index,value):channel(root->GetFirstVideoPost(),index,value);
    }
public:
    static constexpr unsigned base=0x10000000u;
    BaseList2D* resolve(BaseDocument* doc,unsigned id,bool reopen=false)const{
        if(!doc||id<=base||id-base>leases.size())return nullptr;
        const auto& lease=leases[id-base-1];
        int source=-1;
        auto* root=lease.lookup?lease.lookup(doc,lease.take,lease.effective,source):doc->GetActiveRenderData();
        BaseList2D* value=nullptr;
        if(!root||root->GetDocument()!=doc||root->GetName()!=lease.root_name||source!=lease.source||
           !locate(root,lease.index,value)||!value)return nullptr;
        if(doc==lease.doc){
            if(root!=lease.root||value!=lease.node)return nullptr;
        }else if(!reopen)return nullptr;
        return value->GetDocument()==doc&&value->GetType()==lease.type&&value->GetName()==lease.name?value:nullptr;
    }
    bool issue(BaseDocument* doc,unsigned previous,unsigned& id,bool multipass=false,Lookup lookup=nullptr,int take=-1,bool effective=false){
        id=0;
        if(!doc||(previous&&!resolve(doc,previous)))return false;
        const int prior=previous?leases[previous-base-1].index:0;
        if((prior!=0&&(prior<0)!=multipass)||(!previous&&multipass))return false;
        if(prior==256||prior==-256)return true;
        const int index=previous?prior+(multipass?-1:1):0;
        if(previous){
            const auto& parent=leases[previous-base-1];
            lookup=parent.lookup;take=parent.take;effective=parent.effective;
        }
        int source=-1;
        auto* root=lookup?lookup(doc,take,effective,source):doc->GetActiveRenderData();
        if(!root)return lookup&&!effective&&source==-2&&!previous;
        if(root->GetDocument()!=doc)return false;
        BaseList2D* value=nullptr;
        if(!locate(root,index,value))return false;
        if(!value)return true;
        if(value->GetDocument()!=doc)return false;
        for(unsigned i=0;i<leases.size();++i){
            if(leases[i].index==index&&leases[i].lookup==lookup&&leases[i].take==take&&leases[i].effective==effective&&resolve(doc,base+i+1)==value){id=base+i+1;return true;}
        }
        if(leases.size()>=512)return false;
        leases.push_back({doc,root,value,index,value->GetType(),lookup,take,source,effective,root->GetName(),value->GetName()});
        id=base+static_cast<unsigned>(leases.size());
        return true;
    }
    bool settings(unsigned id)const{return id>base&&id-base<=leases.size()&&!leases[id-base-1].index;}
};
}
