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
// Rows are in depth-first order. A subtree ends at the next row whose
// parent precedes the subtree root (including a sibling of that root).
inline int field_subtree_end(const std::vector<double>& tree,int root){
    int end=root+1;
    const int count=static_cast<int>((tree.size()-1)/11);
    while(end<count&&tree[1+11*end]>=root)++end;
    return end;
}
inline bool appended_layer(const std::vector<double>& prior,const std::vector<double>& after,int layer_type,int nil_type,int parent=-1,unsigned target=0,int parent_type=0){
    if(prior.empty()||(prior.size()-1)%11||prior.size()>=1+128*11||after.size()!=prior.size()+11||prior[0]!=after[0])return false;
    const int count=static_cast<int>((prior.size()-1)/11);
    if(parent < -1||parent>=count||(parent>=0&&prior[1+11*parent+3]!=parent_type))return false;
    const int branch=parent<0?0:1;
    int position=parent+1,siblings=0;
    while(position<count&&prior[1+11*position]==parent&&prior[2+11*position]==branch){
        ++siblings;position=field_subtree_end(prior,position);
    }
    const auto row=after.begin()+1+11*position;
    if(row[0]!=parent||row[1]!=branch||row[2]!=siblings||row[3]!=layer_type||row[9]!=target||row[10]!=nil_type)return false;
    for(int i=0;i<count;++i){
        const auto old=prior.begin()+1+11*i;
        const auto live=after.begin()+1+11*(i+(i>=position));
        if(live[0]!=old[0]+(old[0]>=position)||!std::equal(old+1,old+11,live+1))return false;
    }
    return true;
}
inline bool appended_folder(const std::vector<double>& prior,const std::vector<double>& after,int folder_type,int nil_type,int parent=-1){
    return appended_layer(prior,after,folder_type,nil_type,parent,0,folder_type);
}
// Rebuild hierarchy ordinals from the retained row identities. All authored
// columns are copied; only parent, branch and sibling indices may change.
inline bool field_project_order(const std::vector<double>& prior,const std::vector<int>& order,
                                int moved,double parent,double branch,std::vector<double>& expected){
    const int count=static_cast<int>((prior.size()-1)/11);
    std::vector<int> new_index(count,-1);
    for(int i=0;i<static_cast<int>(order.size());++i){
        if(order[i]<0||order[i]>=count||new_index[order[i]]!=-1)return false;
        new_index[order[i]]=i;
    }
    std::vector<int> siblings(3*(count+1),0),depth(order.size(),0);
    std::vector<double> projected{prior[0]};
    for(int old:order){
        const auto row=prior.begin()+1+11*old;
        const double old_parent=old==moved?parent:row[0];
        const double old_branch=old==moved?branch:row[1];
        if(!std::isfinite(old_parent)||std::floor(old_parent)!=old_parent||old_parent < -1||old_parent>=count||
           (old_branch!=0&&old_branch!=1&&old_branch!=2)||(old_parent==-1)!=(old_branch==0))return false;
        const int new_parent=old_parent<0?-1:new_index[static_cast<int>(old_parent)];
        const int index=new_index[old];
        if((old_parent>=0&&new_parent<0)||new_parent>=index)return false;
        depth[index]=new_parent<0?0:depth[new_parent]+1;
        if(depth[index]>32)return false;
        projected.insert(projected.end(),{double(new_parent),old_branch,
            double(siblings[3*(new_parent+1)+static_cast<int>(old_branch)]++)});
        projected.insert(projected.end(),row+3,row+11);
    }
    if(projected==prior)return false;
    expected=std::move(projected);
    return true;
}
inline bool field_move_projection(const std::vector<double>& prior,int src,int dst,bool after,std::vector<double>& expected){
    if(prior.empty()||(prior.size()-1)%11||prior.size()>1+128*11)return false;
    const int count=static_cast<int>((prior.size()-1)/11);
    if(src<0||dst<0||src>=count||dst>=count||src==dst)return false;
    const int end=field_subtree_end(prior,src);
    // Moving relative to a descendant would put a layer inside its own tree.
    if(dst>=src&&dst<end)return false;
    const int insert=after?field_subtree_end(prior,dst):dst;
    std::vector<int> order;
    for(int i=0;i<=count;++i){
        if(i==insert)for(int j=src;j<end;++j)order.push_back(j);
        if(i<count&&(i<src||i>=end))order.push_back(i);
    }
    return field_project_order(prior,order,src,prior[1+11*dst],prior[2+11*dst],expected);
}
inline bool field_remove_projection(const std::vector<double>& prior,int src,std::vector<double>& expected){
    if(!field_edit_prior(prior,prior,src))return false;
    const int count=static_cast<int>((prior.size()-1)/11);
    const int end=field_subtree_end(prior,src);
    std::vector<int> order;
    for(int i=0;i<count;++i)if(i<src||i>=end)order.push_back(i);
    return field_project_order(prior,order,-1,-1,0,expected);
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
