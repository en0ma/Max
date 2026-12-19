// Minimal SDK stand-ins exercise the production selection and topology
// observers without executing or simulating any creative command.
#include "omni_native_call.h"
#include <algorithm>
#include <cassert>
using Int32=std::int32_t;
using UChar=unsigned char;
template<class T> void DeleteMem(T* data){delete[] data;}
struct BaseSelect {
    std::vector<bool> bits;
    static BaseSelect* Alloc(){return new BaseSelect;}
    static void Free(BaseSelect*& v){delete v;v=nullptr;}
    void DeselectAll(){bits.clear();}
    bool Select(Int32 i){
        if(bits.size()<=static_cast<std::size_t>(i))bits.resize(i+1);
        bits[i]=true;return true;
    }
    bool IsSelected(Int32 i)const{return static_cast<std::size_t>(i)<bits.size()&&bits[i];}
    Int32 GetCount()const{return std::count(bits.begin(),bits.end(),true);}
};
struct Poly {Int32 a,b,c,d;};
struct Neighbor {
    struct Info {Int32 edge[4];};
    Info info[2]={{{0,1,-1,2}},{{2,3,-1,4}}};
    bool Init(Int32,const Poly*,Int32 count,void*){return count==2;}
    Int32 GetEdgeCount()const{return 5;}
    const Info* GetPolyInfo(Int32 i)const{return &info[i];}
};
enum class EDGESELECTIONTYPE { SELECTION };
struct PolygonObject {
    Poly faces[2]={{0,1,2,2},{0,2,3,3}};
    Int32 points=4,count=2;
    BaseSelect p,f,e,hidden,breaks;
    Int32 GetPointCount()const{return points;}
    Int32 GetPolygonCount()const{return count;}
    const Poly* GetPolygonR()const{return faces;}
    Int32 GetNgonCount()const{return 0;}
    bool GetPolygonTranslationMap(Int32&,Int32*&){return false;}
    void GetNgonEdgesCompact(UChar*&){}
    BaseSelect* GetPolygonS(){return &f;}
    BaseSelect* GetPointS(){return &p;}
    BaseSelect* GetEdgeS(){return &e;}
    BaseSelect* GetPolygonH(){return &hidden;}
    BaseSelect* GetPointH(){return &hidden;}
    BaseSelect* GetEdgeH(){return &hidden;}
    BaseSelect* GetPhongBreak(){return &breaks;}
    BaseSelect* GetWritablePointS(){return &p;}
    BaseSelect* GetWritablePolygonS(){return &f;}
    BaseSelect* GetSelectedEdges(const Neighbor*,EDGESELECTIONTYPE){return new BaseSelect(e);}
    bool SetSelectedEdges(Neighbor*,BaseSelect* v,EDGESELECTIONTYPE){e=*v;return true;}
};
#include "omni_mesh_topology.h"
#include "omni_modeling_selection.h"
using namespace omni::external;
using namespace omni::external::modeling;
int main(){
    PolygonObject mesh;
    using Check=ComponentSelection::Check;
    std::vector<Int32> indices;
    const Poly three_sides[]={{0,1,2,2},{1,0,3,3},{0,1,4,4}};
    assert(valid_edge_source(three_sides,2,5));
    assert(!valid_edge_source(three_sides,3,5));
    mesh.faces[0].a=4;
    assert(!ComponentSelection(&mesh,3).prepare({0}));
    mesh.faces[0].a=0;
    mesh.faces[1]={0,2,0,3};
    assert(!ComponentSelection(&mesh,3).prepare({0}));
    mesh.faces[1]={0,2,3,3};
    ComponentSelection edges(&mesh,3);
    assert(edges.prepare({4})&&edges.apply()); // second side of shared edge
    using Phong=ComponentSelection::Phong;
    mesh.breaks.Select(0);
    assert(edges.phong(Phong::set,indices)&&(indices==std::vector<Int32>{0,3}));
    mesh.breaks.Select(3);
    assert(!current_indices(&mesh,7,indices)); // only one side marked
    mesh.breaks.Select(4);
    assert(current_indices(&mesh,7,indices)&&(indices==std::vector<Int32>{0,3}));
    assert(edges.phong(Phong::clear,indices)&&(indices==std::vector<Int32>{0}));
    mesh.breaks.Select(2);
    assert(!edges.phong(Phong::read,indices)); // collapsed triangle side
    mesh.breaks.DeselectAll();
    assert(current_indices(&mesh,3,indices)&&indices==std::vector<Int32>{3});
    assert(!ComponentSelection(&mesh,3).prepare({3,4}));
    assert(!ComponentSelection(&mesh,3).prepare({2})); // collapsed triangle edge
    assert(!ComponentSelection(&mesh,3).prepare({8}));
    assert(!ComponentSelection(&mesh,3).prepare({-1}));
    mesh.e.Select(1);
    assert(edges.observe(Check::superset,&indices)&&indices.size()==2);
    assert(!edges.observe(Check::subset));
    mesh.e.DeselectAll();
    assert(edges.observe(Check::subset));
    assert(!edges.observe(Check::superset));
    mesh.hidden.Select(0);
    assert(!current_indices(&mesh,1,indices));
    assert(current_indices(&mesh,5,indices)&&indices==std::vector<int>{0});
    assert(current_indices(&mesh,6,indices)&&indices==std::vector<int>{0});
    assert(ComponentSelection(&mesh,1).prepare({0},true));
    mesh.hidden.DeselectAll();
    indices={0,2,3};
    assert(project_groups({0,1,0,2},indices));
    assert((indices==std::vector<Int32>{0,2}));
    assert(!project_groups({0,1,0,2},indices={0}));
    assert(!project_groups({0,2},indices={1}));

    mesh.points=5; // a loose point must not leak into the selected island
    ComponentSelection island(&mesh,2);
    assert(island.prepare({0})&&island.apply());
    assert(!island.observe(Check::connected));
    for(auto id:{1,2,3})mesh.p.Select(id);
    assert(island.observe(Check::connected));
    mesh.p.Select(4);
    assert(!island.observe(Check::connected));
    assert(connected_groups(mesh.faces,{0,0}));
    const Poly separate[]={{0,1,2,2},{3,4,5,5}};
    assert(!connected_groups(separate,{0,0}));
    assert(connected_groups(separate,{0,1}));
    const Poly reversed[]={{0,1,2,2},{0,3,2,2}};
    assert(!connected_groups(reversed,{0,0}));
    std::vector<Poly> fan;
    for(Int32 i=1;i<=20000;++i)fan.push_back({0,i,i+1,i+1});
    assert(connected_groups(fan.data(),std::vector<Int32>(fan.size(),0)));

    mesh.points=70000;mesh.count=66000;
    ComponentSelection points(&mesh,2);
    assert(points.prepare({0,65536,69999})&&points.apply());
    assert(!ComponentSelection(&mesh,2).prepare({70000}));
    mesh.p.bits.flip();
    assert(points.observe(Check::inverse,&indices)&&indices.size()==69997);
    assert(indices.front()==1&&indices.back()==69998);
    omni::native_call::IndexBuffer page;
    std::vector<Int32> read;
    for(Int32 offset=0;offset<69997;offset+=4095){
        assert(selection_page(indices,offset,4095,page));
        assert(page.values.front()==69997&&omni::native_call::valid_buffer(page));
        read.insert(read.end(),page.values.begin()+1,page.values.end());
    }
    assert(read==indices);
    assert(!selection_page(indices,0,4096,page));
    assert(!selection_page(indices,-1,20,page));
    assert(!selection_page(indices,69998,20,page));
    assert(selection_page(indices,69997,20,page)&&page.values.size()==1);
    assert(current_indices(&mesh,2,indices)&&indices==read);
    std::size_t budget=mesh_topology::observation_limit;
    std::vector<double> topology;
    assert(mesh_topology::observe(&mesh,topology,budget));
    assert(!mesh_topology::fits(2147483647,2147483647));
    budget=100;
    assert(!mesh_topology::observe(&mesh,topology,budget));
}
