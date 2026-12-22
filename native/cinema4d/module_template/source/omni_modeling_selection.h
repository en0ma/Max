#pragma once
#include "omni_mesh_connectivity.h"
namespace omni::external::modeling {
// Edge IDs on the wire are current face-corner indices (4*face+side).
// Cinema's Neighbor maps both sides of a shared edge to one native ID.
// Return a deterministic representative for each selected unique edge.
class ComponentSelection {
    PolygonObject* mesh;
    Int32 mode;
    Neighbor neighbor;
    std::vector<Int32> representatives;
    std::vector<bool> desired;
    BaseSelect* temporary=nullptr;
    // On unchanged geometry every selected island must be complete and
    // contain a seed. A superset alone could include unrelated objects.
    bool connected(const BaseSelect* actual)const{
        const auto* faces=mesh->GetPolygonR();
        const auto points=mesh->GetPointCount();
        if(!faces||points<1)return false;
        Components components(static_cast<std::size_t>(points));
        for(Int32 i=0;i<mesh->GetPolygonCount();++i){
            const auto& face=faces[i];
            for(auto id:{face.a,face.b,face.c,face.d})if(id<0||id>=points)return false;
            for(auto id:{face.b,face.c,face.d})components.connect(face.a,id);
        }
        auto island=[&](Int32 i){
            if(mode==2)return components.root(i);
            return components.root(faces[mode==3?representatives[i]/4:i].a);
        };
        std::vector<bool> seeded(static_cast<std::size_t>(points),false);
        for(Int32 i=0;i<static_cast<Int32>(desired.size());++i)if(desired[i])seeded[island(i)]=true;
        for(Int32 i=0;i<static_cast<Int32>(desired.size());++i)
            if(actual->IsSelected(i)!=seeded[island(i)])return false;
        return true;
    }
public:
    ComponentSelection(PolygonObject* op,Int32 m):mesh(op),mode(m){}
    ComponentSelection(const ComponentSelection&)=delete;
    ComponentSelection& operator=(const ComponentSelection&)=delete;
    ~ComponentSelection(){if(temporary)BaseSelect::Free(temporary);}
    bool prepare(const std::vector<std::int32_t>& indices,bool visibility=false){
        if(!mesh||mode<0||mode>3||!mesh_topology::fits(mesh->GetPointCount(),mesh->GetPolygonCount()))return false;
        if(mode==0)return indices.empty();
        Int32 count=mode==1?mesh->GetPolygonCount():mesh->GetPointCount();
        if(mode==3){
            if(!valid_edge_source(mesh->GetPolygonR(),mesh->GetPolygonCount(),mesh->GetPointCount()))return false;
            if(!neighbor.Init(mesh->GetPointCount(),mesh->GetPolygonR(),mesh->GetPolygonCount(),nullptr))return false;
            count=neighbor.GetEdgeCount();
            // Half-edge IDs are encoded as 4*face+side in the existing wire domain.
            if(count<1||count>4*mesh->GetPolygonCount())return false;
            representatives.assign(static_cast<std::size_t>(count),-1);
            const auto* polys=mesh->GetPolygonR();
            for(Int32 i=0;i<mesh->GetPolygonCount();++i){
                const auto* info=neighbor.GetPolyInfo(i);
                if(!info)return false;
                for(Int32 side=0;side<4;++side){
                    if(side==2&&polys[i].c==polys[i].d)continue;
                    const auto edge=info->edge[side];
                    if(edge<0||edge>=count)return false;
                    auto& representative=representatives[static_cast<std::size_t>(edge)];
                    if(representative<0)representative=4*i+side;
                }
            }
            for(auto v:representatives)if(v<0)return false;
            temporary=BaseSelect::Alloc();
            if(!temporary)return false;
        }
        if(count<1)return false;
        desired.assign(static_cast<std::size_t>(count),false);
        for(auto index:indices){
            Int32 item=index;
            if(mode==3){
                if(index<0||index/4>=mesh->GetPolygonCount())return false;
                const auto* polys=mesh->GetPolygonR();
                if(index%4==2&&polys[index/4].c==polys[index/4].d)return false;
                const auto* info=neighbor.GetPolyInfo(index/4);
                if(!info)return false;
                item=info->edge[index%4];
            }
            if(item<0||item>=count||desired[static_cast<std::size_t>(item)])return false;
            desired[static_cast<std::size_t>(item)]=true;
        }
        if(visibility)return mode==1||mode==2;
        // Refuse hidden components: the native command operates on visible
        // selection and may otherwise produce a different complement.
        if(mode==1&&(!mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()))return false;
        if(mode==2&&(!mesh->GetPointH()||mesh->GetPointH()->GetCount()))return false;
        if(mode==3&&(!mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()))return false;
        return true;
    }
    bool selected(Int32 index)const{return index>=0&&static_cast<std::size_t>(index)<desired.size()&&desired[static_cast<std::size_t>(index)];}
    enum class Check { read, full, empty, exact, inverse, subset, superset, connected };
    // Read every selected component even when the wire can only carry a
    // page. Compare in SDK index space before projecting unique edge IDs.
    bool observe(Check check,std::vector<std::int32_t>* output=nullptr)const{
        if(mode==0)return check==Check::exact;
        BaseSelect* edges=nullptr;
        if(mode==3)edges=mesh->GetSelectedEdges(&neighbor,EDGESELECTIONTYPE::SELECTION);
        struct Guard {BaseSelect*& ptr;~Guard(){if(ptr)BaseSelect::Free(ptr);}} guard{edges};
        const BaseSelect* actual=mode==1?mesh->GetPolygonS():mode==2?mesh->GetPointS():edges;
        if(!actual||(check==Check::connected&&!connected(actual)))return false;
        Int32 count=0;
        if(output)output->clear();
        for(std::size_t i=0;i<desired.size();++i){
            const bool active=actual->IsSelected(static_cast<Int32>(i));
            if((check==Check::full&&!active)||(check==Check::empty&&active)||
               (check==Check::exact&&active!=desired[i])||
               (check==Check::inverse&&active==desired[i])||
               (check==Check::subset&&active&&!desired[i])||
               (check==Check::superset&&!active&&desired[i]))return false;
            if(active){
                ++count;
                if(output)output->push_back(mode==3?representatives[i]:static_cast<Int32>(i));
            }
        }
        return actual->GetCount()==count;
    }
    // Decode raw half-edges independently of the SDK selection projection.
    // Require agreement across both sides, including when clearing a break.
    enum class Phong { read, set, clear };
    bool phong(Phong action,std::vector<Int32>& out)const{
        if(mode!=3||representatives.empty())return false;
        const auto* mask=mesh->GetPhongBreak();
        const auto* faces=mesh->GetPolygonR();
        if(!mask||!faces)return false;
        std::vector<int> state(desired.size(),-1);
        Int32 seen=0;
        for(Int32 i=0;i<mesh->GetPolygonCount();++i){
            const auto* info=neighbor.GetPolyInfo(i);
            if(!info)return false;
            for(Int32 side=0;side<4;++side){
                if(side==2&&faces[i].c==faces[i].d)continue;
                const auto edge=info->edge[side];
                if(edge<0||static_cast<std::size_t>(edge)>=state.size())return false;
                const bool active=mask->IsSelected(4*i+side);
                if(state[edge]>=0&&state[edge]!=int(active))return false;
                state[edge]=int(active);
                seen+=active;
            }
        }
        if(seen!=mask->GetCount())return false;
        out.clear();
        for(std::size_t i=0;i<state.size();++i){
            if(state[i]<0)return false;
            if((action!=Phong::read&&desired[i])?action==Phong::set:state[i]!=0)
                out.push_back(representatives[i]);
        }
        return true;
    }
    bool apply(){
        if(mode==0)return true;
        BaseSelect* target=mode==1?mesh->GetWritablePolygonS():mode==2?mesh->GetWritablePointS():temporary;
        if(!target)return false;
        target->DeselectAll();
        for(std::size_t i=0;i<desired.size();++i)
            if(desired[i]&&!target->Select(static_cast<Int32>(i)))return false;
        if(mode==3&&!mesh->SetSelectedEdges(&neighbor,target,EDGESELECTIONTYPE::SELECTION))return false;
        return observe(Check::exact);
    }
};

// A partial polygon selection is never silently rounded up to an N-gon.
inline bool project_groups(const std::vector<Int32>& groups,std::vector<std::int32_t>& indices){
    std::vector<bool> chosen(groups.size(),false);
    for(auto i:indices){
        if(i<0||static_cast<std::size_t>(i)>=groups.size()||chosen[i])return false;
        chosen[i]=true;
    }
    std::vector<int> state;
    for(std::size_t i=0;i<groups.size();++i){
        const auto id=groups[i];
        if(id<0||static_cast<std::size_t>(id)>state.size())return false;
        if(static_cast<std::size_t>(id)==state.size())state.push_back(chosen[i]?1:0);
        else if(state[id]!=chosen[i])return false;
    }
    indices.clear();
    for(std::size_t i=0;i<state.size();++i)if(state[i])indices.push_back(static_cast<std::int32_t>(i));
    return true;
}
inline bool hidden_indices(PolygonObject* mesh,Int32 mode,std::vector<std::int32_t>& out){
    const auto* hidden=mode==1?mesh->GetPolygonH():mesh->GetPointH();
    const auto limit=mode==1?mesh->GetPolygonCount():mesh->GetPointCount();
    if(!hidden||(mode!=1&&mode!=2)||limit<0||static_cast<std::size_t>(limit)>mesh_topology::observation_limit)return false;
    out.clear();
    for(Int32 i=0;i<limit;++i)if(hidden->IsSelected(i))out.push_back(i);
    return hidden->GetCount()==static_cast<Int32>(out.size());
}

inline bool current_indices(PolygonObject* mesh,Int32 mode,std::vector<std::int32_t>& out,bool visibility=false){
    if(mode==7){
        ComponentSelection edges(mesh,3);
        return edges.prepare({})&&edges.phong(ComponentSelection::Phong::read,out);
    }
    if(mode==5||mode==6)return hidden_indices(mesh,mode-4,out);
    if(mode<1||mode>4)return false;
    ComponentSelection live(mesh,mode==4?1:mode);
    if(!live.prepare({},visibility)||!live.observe(ComponentSelection::Check::read,&out))return false;
    if(mode!=4)return true;
    std::vector<Int32> groups;
    return mesh_topology::groups(mesh,groups)&&project_groups(groups,out);
}
inline bool selection_page(const std::vector<std::int32_t>& selected,Int32 offset,Int32 limit,
                           native_call::IndexBuffer& page){
    if(offset<0||static_cast<std::size_t>(offset)>selected.size()||limit<1||
       static_cast<std::size_t>(limit)>=native_call::bulk_limit||selected.size()>mesh_topology::observation_limit)return false;
    const auto size=std::min(static_cast<std::size_t>(limit),selected.size()-offset);
    page.values={static_cast<std::int32_t>(selected.size())};
    page.values.insert(page.values.end(),selected.begin()+offset,selected.begin()+offset+size);
    return true;
}
}
