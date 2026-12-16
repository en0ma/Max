#pragma once
// Bounded copies of public native topology/selection data. Never export the
// native arrays and never infer N-gons from geometric coplanarity.
namespace omni::external::mesh_topology {
template<class T> struct ArrayOwner {
    T* data=nullptr;
    ArrayOwner()=default;
    ArrayOwner(const ArrayOwner&)=delete;
    ArrayOwner& operator=(const ArrayOwner&)=delete;
    ~ArrayOwner(){if(data)DeleteMem(data);}
};
inline bool selection(const BaseSelect* source,Int32 limit,std::vector<double>& out,std::size_t& budget){
    if(!source||limit<0||limit>262144)return false;
    const auto count=source->GetCount();
    if(count<0||count>limit||1+static_cast<std::size_t>(count)>budget)return false;
    budget-=1+static_cast<std::size_t>(count);
    out.push_back(count);
    Int32 observed=0;
    for(Int32 i=0;i<limit;++i)if(source->IsSelected(i)){
        out.push_back(i);
        if(++observed>count)return false;
    }
    return observed==count;
}
inline bool groups(PolygonObject* mesh,std::vector<Int32>& out){
    const auto faces=mesh->GetPolygonCount();
    if(faces<0||faces>65536)return false;
    out.clear();
    if(!faces)return mesh->GetNgonCount()==0;
    if(mesh->GetNgonCount()==0){
        for(Int32 i=0;i<faces;++i)out.push_back(i);
        return true;
    }
    Int32 count=0;
    ArrayOwner<Int32> map;
    if(!mesh->GetPolygonTranslationMap(count,map.data)||!map.data||count<1||count>faces)return false;
    // Group numbers are SDK-local; canonicalize by first polygon occurrence.
    std::vector<Int32> normalized(static_cast<std::size_t>(count),-1);
    Int32 next=0;
    for(Int32 i=0;i<faces;++i){
        const auto id=map.data[i];
        if(id<0||id>=count)return false;
        auto& canonical=normalized[static_cast<std::size_t>(id)];
        if(canonical<0)canonical=next++;
        out.push_back(canonical);
    }
    return next==count;
}
inline bool observe(PolygonObject* mesh,std::vector<double>& out,std::size_t& budget,bool omit_edge_selection=false){
    const auto points=mesh->GetPointCount();
    const auto faces=mesh->GetPolygonCount();
    const auto ngons=mesh->GetNgonCount();
    if(points<0||points>65536||faces<0||faces>65536||ngons<0||ngons>faces)return false;
    std::vector<Int32> map;
    if(!groups(mesh,map)||2+2ull*faces>budget)return false;
    budget-=2+2ull*faces;
    out.push_back(ngons);out.push_back(faces);
    for(auto id:map)out.push_back(id);
    ArrayOwner<UChar> hidden;
    if(ngons){mesh->GetNgonEdgesCompact(hidden.data);if(!hidden.data)return false;}
    for(Int32 i=0;i<faces;++i)out.push_back(hidden.data?hidden.data[i]:0);
    return selection(mesh->GetPointS(),points,out,budget)&&
           selection(mesh->GetPointH(),points,out,budget)&&
           selection(mesh->GetPolygonS(),faces,out,budget)&&
           selection(mesh->GetPolygonH(),faces,out,budget)&&
           (omit_edge_selection||selection(mesh->GetEdgeS(),4*faces,out,budget))&&
           selection(mesh->GetEdgeH(),4*faces,out,budget)&&
           selection(mesh->GetPhongBreak(),4*faces,out,budget);
}
}
