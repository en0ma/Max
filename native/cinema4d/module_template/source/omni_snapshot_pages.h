#pragma once
#include "omni_native_call.h"
#include <algorithm>
namespace omni::external {
template<class Node>
const Node* cache_descendant(const Node* node,const Node* source,const native_call::IndexBuffer& path){
    if(!node||node==source||path.values.empty()||path.values.size()>32)return nullptr;
    std::vector<const Node*> seen{source,node};
    for(auto index:path.values){
        if(index<0||index>255)return nullptr;
        node=node->GetDown();
        for(int i=0;i<=index;++i){
            if(!node||seen.size()>=1024||std::find(seen.begin(),seen.end(),node)!=seen.end())return nullptr;
            seen.push_back(node);
            if(i!=index)node=node->GetNext();
        }
    }
    return node;
}
// Cache hierarchy discovery mirrors cache_descendant's child ordinals.
// Only the returned root and its descendants, not unrelated root siblings.
template<class Node,class Observe>
bool cache_tree(const Node* root,const Node* source,int frame,int fps,int offset,int count,Observe observe,native_call::IndexBuffer& out){
    if(!root||root==source||frame<0||frame>240||fps<1||fps>240||offset<0||count<1||count>454)return false;
    std::vector<const Node*> seen{source};
    std::vector<std::int32_t> rows;
    auto walk=[&](auto&& self,const Node* node,int parent,int sibling,unsigned depth)->bool{
        if(!node||depth>32||sibling>255||seen.size()>1024||
           std::find(seen.begin(),seen.end(),node)!=seen.end())return false;
        const int index=static_cast<int>(seen.size())-1;
        seen.push_back(node);
        int type=0,points=-1,faces=-1;
        if(!observe(node,type,points,faces)||type<=0||points< -1||faces< -1||(faces>=0&&points<0))return false;
        rows.insert(rows.end(),{parent,sibling,type,points,faces});
        int child=0;
        for(auto* p=node->GetDown();p;p=p->GetNext(),++child)if(!self(self,p,index,child,depth+1))return false;
        return true;
    };
    if(!walk(walk,root,-1,0,0))return false;
    const int total=static_cast<int>(seen.size())-1;
    if(offset>total)return false;
    out.values={frame,fps,total,offset};
    out.values.insert(out.values.end(),rows.begin()+5*offset,rows.begin()+5*(offset+std::min(count,total-offset)));
    return true;
}
// Use the same traversal for geometry and transforms. Cache objects can be
// detached from the document, so copy GetMl() and keep the parent ordinal.
template<class Node,class Observe>
bool cache_transforms(const Node* root,const Node* source,int frame,int fps,int offset,int count,Observe observe,native_call::RealBuffer& out){
    if(count<1||count>240||offset<0||offset>1024)return false;
    native_call::IndexBuffer hierarchy;
    std::vector<double> matrices;
    int ordinal=0;
    const auto capture=[&](const Node* node,int& type,int& points,int& faces){
        if(!observe(node,type,points,faces))return false;
        const int index=ordinal++;
        if(index>=offset&&index-offset<count){
            const auto& matrix=node->GetMl();
            for(const auto& v:{matrix.off,matrix.sqmat.v1,matrix.sqmat.v2,matrix.sqmat.v3})
                for(double x:{v.x,v.y,v.z}){
                    if(!std::isfinite(x)||std::abs(x)>1e12)return false;
                    matrices.push_back(x);
                }
        }
        return true;
    };
    if(!cache_tree(root,source,frame,fps,offset,count,capture,hierarchy))return false;
    native_call::RealBuffer page;
    page.values.assign(hierarchy.values.begin(),hierarchy.values.end());
    page.values.insert(page.values.end(),matrices.begin(),matrices.end());
    if(!native_call::valid_buffer(page))return false;
    out=std::move(page);return true;
}
// A parent depends on its children. An instance also depends on its source.
// Shared targets are legal. A dependency back to the instance is not.
template<class Entries,class Target>
bool safe_dependencies(const Entries& entries,unsigned owner,unsigned target,Target references){
    if(!target)return true;
    std::vector<unsigned> pending{target},seen;
    while(!pending.empty()){
        const auto id=pending.back();pending.pop_back();
        if(id==owner)return false;
        if(std::find(seen.begin(),seen.end(),id)!=seen.end())continue;
        seen.push_back(id);
        bool found=false;
        for(const auto& entry:entries){
            if(entry.parent==id)pending.push_back(entry.id);
            if(entry.id==id){
                found=true;
                auto push=[&](unsigned link){
                    if(!link||pending.size()>=65536)return false;
                    pending.push_back(link);return true;
                };
                if(!references(entry,push))return false;
            }
        }
        if(!found)return false;
    }
    return true;
}
template<class Entries,class Target>
bool safe_reference(const Entries& entries,unsigned owner,unsigned target,Target reference){
    return safe_dependencies(entries,owner,target,[&](const auto& entry,auto push){
        const auto link=reference(entry);
        return !link||push(link);
    });
}
template<class Array>
bool color_page(const Array* array,int offset,int size,native_call::RealBuffer& out){
    if(!array||offset<0||size<1||size>1365||offset>array->GetCount()||size>array->GetCount()-offset)return false;
    out.values.clear();
    for(int i=0;i<size;++i){
        const auto& c=(*array)[offset+i];
        for(double x:{c.r,c.g,c.b})out.values.push_back(x);
    }
    return native_call::valid_buffer(out);
}
template<class Array>
bool observe_colors(const Array* colors,std::size_t count,std::size_t& budget,std::vector<double>& out){
    out.clear();
    if(!colors||!colors->GetCount())return true;
    if(count>budget/3||static_cast<std::size_t>(colors->GetCount())!=count)return false;
    native_call::RealBuffer page;
    for(std::size_t i=0;i<count;i+=1365){
        if(!color_page(colors,static_cast<int>(i),static_cast<int>(std::min<std::size_t>(1365,count-i)),page))return false;
        out.insert(out.end(),page.values.begin(),page.values.end());
    }
    budget-=out.size();
    return true;
}
inline bool replace_instances(bool colors,int split,const std::vector<double>& values,
                              std::vector<double>& matrices,std::vector<double>& rgb){
    const int width=colors?3:12;
    auto& current=colors?rgb:matrices;
    if(split<0||static_cast<std::size_t>(split)!=current.size()||split%width||values.size()%width||
       values.size()<current.size()||values.size()>4096||!std::equal(current.begin(),current.end(),values.begin()))return false;
    const auto size=values.size()-current.size();
    if(size/width>(colors?682u:170u)||current.size()/width>(colors?682u:170u))return false;
    if(colors?(size&&size!=matrices.size()/4):(!rgb.empty()&&size!=matrices.size()))return false;
    std::vector<double> next(values.begin()+split,values.end());
    for(double v:next)if(!std::isfinite(v)||(colors?(v<0||v>1):std::abs(v)>1e12))return false;
    if(next==current)return false;
    current=std::move(next);return true;
}
inline bool patch_matrix(std::vector<double>& values,int index,const native_call::MatrixValue& prior,
                         const native_call::MatrixValue& replacement){
    if(values.size()%12||index<0||static_cast<std::size_t>(index)>=values.size()/12||prior==replacement)return false;
    auto begin=values.begin()+12*index;
    if(!std::equal(prior.begin(),prior.end(),begin))return false;
    for(double v:replacement)if(!std::isfinite(v)||std::abs(v)>1e12)return false;
    std::copy(replacement.begin(),replacement.end(),begin);
    return true;
}
template<class Array>
bool matrix_page(const Array* array,int offset,int size,native_call::RealBuffer& out){
    if(!array||offset<0||size<1||size>341||offset>array->GetCount()||size>array->GetCount()-offset)return false;
    out.values.clear();
    for(int i=0;i<size;++i){
        const auto& m=(*array)[offset+i];
        for(const auto& v:{m.off,m.sqmat.v1,m.sqmat.v2,m.sqmat.v3})
            for(double x:{v.x,v.y,v.z})out.values.push_back(x);
    }
    return native_call::valid_buffer(out);
}
template<class Array>
bool observe_matrices(const Array* array,std::size_t count,std::size_t& budget,std::vector<double>& values){
    if(count>budget/12||(!array&&count)||(array&&static_cast<std::size_t>(array->GetCount())!=count))return false;
    values.clear();
    native_call::RealBuffer page;
    for(std::size_t start=0;start<count;start+=341){
        const auto size=std::min<std::size_t>(341,count-start);
        if(!matrix_page(array,static_cast<int>(start),static_cast<int>(size),page))return false;
        values.insert(values.end(),page.values.begin(),page.values.end());
    }
    budget-=values.size();
    return true;
}
inline bool pla_page(const std::vector<double>& data,double n,double d,int start,int size,native_call::RealBuffer& out){
    if(data.size()<6||data[0]!=-9||!native_call::valid_time({n,d})||start<0||size<1||size>454||
       !(data[1]>=1&&data[1]<=349524)||data[1]!=static_cast<int>(data[1])||(data[2]!=0&&data[2]!=data[1]))return false;
    const int total=static_cast<int>(data[1]);
    const bool handles=data[2]!=0;
    if(start>total||data.size()!=3u+total*(handles?9u:3u))return false;
    const int count=std::min(size,total-start);
    out.values={n,d,data[1],double(start),handles?1.:0.};
    const auto points=data.begin()+3;
    out.values.insert(out.values.end(),points+3*start,points+3*(start+count));
    if(handles){
        const auto pairs=points+3*total;
        out.values.insert(out.values.end(),pairs+6*start,pairs+6*(start+count));
    }
    return native_call::valid_buffer(out);
}
template<class Mesh>
bool cache_faces(const Mesh* mesh,int frame,int fps,int start,int size,native_call::IndexBuffer& out){
    if(!mesh||frame<0||frame>240||fps<1||fps>240||start<0||size<1||size>454)return false;
    const auto total=mesh->GetPolygonCount(),points=mesh->GetPointCount();
    const auto* faces=mesh->GetPolygonR();
    if(start>total||points<0||(total&&!faces))return false;
    out.values={frame,fps,total,start,points};
    for(int i=0;i<std::min(size,total-start);++i){
        const auto& face=faces[start+i];
        for(auto index:{face.a,face.b,face.c,face.d}){
            if(index<0||index>=points)return false;
            out.values.push_back(index);
        }
    }
    return true;
}
template<class Points>
bool cache_page(const Points* points,int frame,int fps,int start,int size,native_call::RealBuffer& out){
    if(!points||frame<0||frame>240||fps<1||fps>240||start<0||size<1||size>454)return false;
    const auto total=points->GetPointCount();
    if(start>total)return false;
    const auto* xyz=points->GetPointR();
    if(total&&!xyz)return false;
    out.values={double(frame),double(fps),double(total),double(start),0.};
    for(int i=0;i<std::min(size,total-start);++i){
        const auto& v=xyz[start+i];
        for(double x:{v.x,v.y,v.z})out.values.push_back(x);
    }
    return native_call::valid_buffer(out);
}
}
