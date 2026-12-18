#pragma once
#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace omni::external {
// Field layers are borrowed from a copied GeData for this call only.
// Traverse child and mask branches independently. No SDK pointer is exported.
template<class Layer,class First,class Visit>
bool walk_field_tree(Layer* root,First mask_first,Visit visit){
    std::vector<const Layer*> seen;
    auto walk=[&](auto&& self,Layer* layer,int parent,int branch,unsigned depth)->bool{
        if(depth>32)return false;
        int sibling=0;
        for(auto* p=layer;p;p=p->GetNext(),++sibling){
            if(seen.size()>=1024||std::find(seen.begin(),seen.end(),p)!=seen.end())return false;
            const int index=static_cast<int>(seen.size());seen.push_back(p);
            if(!visit(p,index,parent,branch,sibling))return false;
            if(auto* child=p->GetDown();child&&!self(self,child,index,1,depth+1))return false;
            if(auto* mask=mask_first(p);mask&&!self(self,mask,index,2,depth+1))return false;
        }
        return true;
    };
    return walk(walk,root,-1,0,0);
}
template<class List,class Layer,class First,class Doc,class Resolve>
bool field_tree(const List& list,First first,Doc* doc,Resolve resolve,std::vector<double>& out,bool strict_links=false,int nil_type=0){
    out={static_cast<double>(static_cast<std::int32_t>(list.GetFlags()))};
    auto* head=list.GetLayersRootConst();
    if(!head)return list.GetCount()==0;
    return walk_field_tree<Layer>(first(head),[&](Layer* p){return first(p->GetMaskHead());},
        [&](Layer* layer,int,int parent,int branch,int sibling){
            const auto link=layer->GetLinkedObject(doc);
            const auto target=link._object?resolve(link._object):0u;
            const auto secondary=link._secondaryData.GetType();
            const double strength=layer->GetStrength();
            if((link._object&&!target)||!std::isfinite(strength)||(strict_links&&secondary!=nil_type))return false;
            out.insert(out.end(),{double(parent),double(branch),double(sibling),double(layer->GetType()),
                double(layer->GetMaskHead()!=nullptr),double(static_cast<std::int32_t>(layer->GetLayerFlags())),double(static_cast<std::int32_t>(layer->GetChannelFlags())),
                strength,double(layer->GetBlendingMode()),double(target),double(secondary)});
            return true;
        });
}
// A write requires the complete projected tree, not a potentially stale page.
inline bool field_edit_prior(const std::vector<double>& tree,const std::vector<double>& prior,int index){
    return !tree.empty()&&(tree.size()-1)%11==0&&tree.size()<=1+128*11&&
        index>=0&&static_cast<std::size_t>(index)<(tree.size()-1)/11&&tree==prior;
}
inline bool field_patch(std::vector<double>& tree,int index,int column,double value){
    if(tree.empty()||(tree.size()-1)%11||index<0||static_cast<std::size_t>(index)>=(tree.size()-1)/11||
       (column!=6&&column!=7&&column!=8)||!std::isfinite(value))return false;
    auto& old=tree[1+11*index+column];
    if(old==value)return false;
    old=value;return true;
}
inline bool appended_folder(const std::vector<double>& prior,const std::vector<double>& after,int folder_type,int nil_type){
    if(prior.empty()||(prior.size()-1)%11||prior.size()>=1+128*11||after.size()!=prior.size()+11||
       !std::equal(prior.begin(),prior.end(),after.begin()))return false;
    int roots=0;
    for(size_t row=1;row<prior.size();row+=11)if(prior[row]==-1)++roots;
    const auto row=after.begin()+prior.size();
    return row[0]==-1&&row[1]==0&&row[2]==roots&&row[3]==folder_type&&row[9]==0&&row[10]==nil_type;
}
inline bool field_page(const std::vector<double>& tree,int offset,int count,std::vector<double>& result){
    if(tree.empty()||(tree.size()-1)%11||offset<0||count<1||count>128)return false;
    const int total=static_cast<int>((tree.size()-1)/11);
    if(offset>total||total>1024)return false;
    result={double(total),double(offset),tree[0]};
    result.insert(result.end(),tree.begin()+1+11*offset,tree.begin()+1+11*(offset+std::min(count,total-offset)));
    return true;
}
}
