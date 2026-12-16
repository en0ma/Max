#pragma once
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
public:
    ComponentSelection(PolygonObject* op,Int32 m):mesh(op),mode(m){}
    ComponentSelection(const ComponentSelection&)=delete;
    ComponentSelection& operator=(const ComponentSelection&)=delete;
    ~ComponentSelection(){if(temporary)BaseSelect::Free(temporary);}
    bool prepare(const std::vector<std::int32_t>& indices){
        if(mode==0)return indices.empty();
        Int32 count=mode==1?mesh->GetPolygonCount():mesh->GetPointCount();
        if(mode==3){
            if(!neighbor.Init(mesh->GetPointCount(),mesh->GetPolygonR(),mesh->GetPolygonCount(),nullptr))return false;
            count=neighbor.GetEdgeCount();
            // Half-edge IDs are encoded as 4*face+side in the existing wire domain.
            if(count<1||mesh->GetPolygonCount()>16384||count>65536)return false;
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
        if(count<1||count>65536)return false;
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
        // Refuse hidden components: the native command operates on visible
        // selection and may otherwise produce a different complement.
        if(mode==1&&(!mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()))return false;
        if(mode==2&&(!mesh->GetPointH()||mesh->GetPointH()->GetCount()))return false;
        if(mode==3&&(!mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()))return false;
        return true;
    }
    bool selected(Int32 index)const{return index>=0&&static_cast<std::size_t>(index)<desired.size()&&desired[static_cast<std::size_t>(index)];}
    bool observe(bool inverse,native_call::IndexBuffer* output=nullptr)const{
        if(mode==0)return true;
        BaseSelect* edges=nullptr;
        if(mode==3)edges=mesh->GetSelectedEdges(&neighbor,EDGESELECTIONTYPE::SELECTION);
        struct Guard {BaseSelect*& ptr;~Guard(){if(ptr)BaseSelect::Free(ptr);}} guard{edges};
        const BaseSelect* actual=mode==1?mesh->GetPolygonS():mode==2?mesh->GetPointS():edges;
        if(!actual)return false;
        std::size_t expected=0;
        for(std::size_t i=0;i<desired.size();++i){
            const bool want=desired[i]!=inverse;
            if(actual->IsSelected(static_cast<Int32>(i))!=want)return false;
            if(want){
                ++expected;
                if(output)output->values.push_back(mode==3?representatives[i]:static_cast<Int32>(i));
            }
        }
        return actual->GetCount()==static_cast<Int32>(expected)&&(!output||native_call::valid_buffer(*output));
    }
    bool apply(){
        if(mode==0)return true;
        BaseSelect* target=mode==1?mesh->GetWritablePolygonS():mode==2?mesh->GetWritablePointS():temporary;
        if(!target)return false;
        target->DeselectAll();
        for(std::size_t i=0;i<desired.size();++i)
            if(desired[i]&&!target->Select(static_cast<Int32>(i)))return false;
        if(mode==3&&!mesh->SetSelectedEdges(&neighbor,target,EDGESELECTIONTYPE::SELECTION))return false;
        return observe(false);
    }
    bool read_path(native_call::IndexBuffer& out)const{
        if(mode!=3)return false;
        BaseSelect* edges=mesh->GetSelectedEdges(&neighbor,EDGESELECTIONTYPE::SELECTION);
        struct Guard {BaseSelect*& ptr;~Guard(){if(ptr)BaseSelect::Free(ptr);}} guard{edges};
        if(!edges||edges->GetCount()<1||edges->GetCount()>static_cast<Int32>(native_call::bulk_limit))return false;
        for(std::size_t i=0;i<desired.size();++i){
            const bool selected=edges->IsSelected(static_cast<Int32>(i));
            if(desired[i]&&!selected)return false;
            if(selected)out.values.push_back(representatives[i]);
        }
        return out.values.size()==static_cast<std::size_t>(edges->GetCount())&&native_call::valid_buffer(out);
    }
    bool can_return_inverse()const{
        return desired.size()-static_cast<std::size_t>(std::count(desired.begin(),desired.end(),true))<=native_call::bulk_limit;
    }
};
}
