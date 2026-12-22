#include "omni_snapshot_pages.h"
#include "omni_field_tree.h"
#include "omni_constraint_targets.h"
#include <cassert>
#include <limits>
namespace maxon {constexpr int FAILED=-1;}
#include "omni_graph_scalar.h"
struct Node {
    int state;
    template<class T> struct Result {
        T value;
        bool failed;
        bool operator==(int)const{return failed;}
        T GetValue()const{return value;}
    };
    template<class T> Result<T> GetDefaultValue(T fallback)const{
        return {state==0?fallback:T(0),state<0};
    }
};
struct Vec {double x=1,y=2,z=3;};
struct Mat {Vec off;struct {Vec v1,v2,v3;} sqmat;};
struct Arrays {
    Mat m;
    int GetCount()const{return 2;}
    const Mat& operator[](int i)const{assert(i>=0&&i<2);return m;}
    int GetPointCount()const{return 1;}
    const Vec* GetPointR()const{return &m.off;}
};
struct Layer {
    Mat local;
    const Mat& GetMl()const{return local;}
    Layer *next=nullptr,*down=nullptr,*mask=nullptr;
    unsigned* target=nullptr;
    int secondary=0;
    double strength=1;
    Layer* GetNext()const{return next;}
    Layer* GetDown()const{return down;}
    Layer* GetMaskHead()const{return mask;}
    int GetType()const{return 100;}
    int GetLayerFlags()const{return 1;}
    int GetChannelFlags()const{return 3;}
    double GetStrength()const{return strength;}
    int GetBlendingMode()const{return 0;}
    struct Data{int type;int GetType()const{return type;}};
    struct Link{unsigned* _object;Data _secondaryData;};
    Link GetLinkedObject(const int*)const{return {target,{secondary}};}
};
struct List {
    Layer* first;
    int GetCount()const{return first?1:0;}
    Layer* GetLayersRootConst()const{return first;}
    int GetFlags()const{return 2;}
};
void field_tree_test(){
    using namespace omni::external;
    Layer root,child,mask,peer;unsigned target=4;int doc=0;
    root.down=&child;root.mask=&mask;root.next=&peer;child.target=&target;
    List list{&root};std::vector<double> tree,result;
    auto collect=[&](bool strict=false){return field_tree<List,Layer>(list,[](auto* p){return p;},&doc,[](auto* p){return *p;},tree,strict);};
    assert(collect()&&tree.size()==45&&tree[0]==2);
    assert(tree[1]==-1&&tree[12]==0&&tree[13]==1&&tree[21]==4&&tree[23]==0&&tree[24]==2&&tree[34]==-1);
    assert(field_page(tree,1,2,result)&&result.size()==25&&result[0]==4&&result[1]==1);
    assert(!field_page(tree,5,1,result)&&!field_page(tree,0,129,result));
    child.target=nullptr;child.secondary=3;
    assert(collect()&&!collect(true));child.secondary=0;child.target=&target;
    target=0;assert(!collect());target=4;
    mask.next=&child;assert(!collect());mask.next=nullptr;
    child.strength=std::nan("");assert(!collect());child.strength=1;
    assert(collect());
    std::vector<std::pair<int,unsigned>> links={{101,2},{102,3}};
    assert(!patch_constraint_target(links,101,3u,4u));
    assert(patch_constraint_target(links,101,2u,4u)&&links[1].second==3);
    assert(!patch_constraint_target(links,101,4u,4u));
    links.emplace_back(101,4);assert(!patch_constraint_target(links,101,4u,0u));
    Layer source;
    omni::native_call::IndexBuffer page;
    auto observe=[](const Layer*,int& kind,int& points,int& faces){kind=1;points=3;faces=1;return true;};
    assert(cache_tree<Layer>(&root,&source,4,24,0,2,observe,page));
    assert((page.values==std::vector<std::int32_t>{4,24,2,0,-1,0,1,3,1,0,0,1,3,1}));
    omni::native_call::RealBuffer poses;
    child.local.off.x=42;
    assert(cache_transforms(&root,&source,4,24,1,240,observe,poses));
    assert(poses.values.size()==21&&poses.values[2]==2&&poses.values[4]==0&&poses.values[9]==42);
    assert(cache_transforms(&root,&source,4,24,2,1,observe,poses)&&poses.values.size()==4);
    assert(!cache_transforms(&root,&source,4,24,0,241,observe,poses));
    child.local.off.x=std::nan("");
    assert(!cache_transforms(&root,&source,4,24,0,2,observe,poses)&&poses.values.size()==4);
    child.local.off.x=42;child.next=&source;
    assert(!cache_transforms(&root,&source,4,24,0,1,observe,poses));
    child.next=&source;assert(!cache_tree<Layer>(&root,&source,4,24,0,2,observe,page));
}

int main(){
    field_tree_test();
    using namespace omni::external;
    struct Entry {unsigned id,parent,target;};
    std::vector<Entry> nodes={{1,0,0},{2,1,0},{3,0,2},{4,0,2},{5,0,3}};
    auto ref=[](const Entry& entry){return entry.target;};
    assert(safe_reference(nodes,4,3,ref));
    assert(!safe_reference(nodes,2,1,ref));
    assert(!safe_reference(nodes,2,5,ref));
    assert(!safe_reference(nodes,2,99,ref));
    assert(safe_reference(nodes,2,0,ref));
    auto links=[](const Entry& e,auto push){
        if(e.id==5)return push(4)&&push(3);
        return !e.target||push(e.target);
    };
    assert(!safe_dependencies(nodes,4,5,links));
    assert(!safe_dependencies(nodes,2,5,links));
    assert(safe_dependencies(nodes,1,5,links));
    assert(!safe_dependencies(nodes,1,5,[](const Entry&,auto push){return push(0);}));
    double v=1;
    assert(graph_scalar(Node{1},false,true,v)&&v==0);
    assert(!graph_scalar(Node{0},0,1,v));
    assert(!graph_scalar(Node{-1},false,true,v));
    struct Colors {
        struct Color {double r,g,b;};
        Color operator[](int i)const{return {double(i),0,1};}
        int GetCount()const{return 2;}
    } colors;
    omni::native_call::MatrixValue a{},b{};
    b[0]=5.;
    std::vector<double> matrices(24);
    assert(patch_matrix(matrices,1,a,b)&&matrices[0]==0&&matrices[12]==5);
    assert(!patch_matrix(matrices,1,a,b)&&!patch_matrix(matrices,2,a,b));
    assert(!patch_matrix(matrices,1,b,b));
    struct Mesh {
        struct Face {int a,b,c,d;} face{0,1,2,2};
        int GetPointCount()const{return 3;}
        int GetPolygonCount()const{return 1;}
        const Face* GetPolygonR()const{return &face;}
    } mesh;
    omni::native_call::IndexBuffer faces;
    assert(cache_faces(&mesh,1,30,0,454,faces)&&faces.values.size()==9);
    mesh.face.d=3;
    assert(!cache_faces(&mesh,1,30,0,454,faces));
    Arrays arrays;
    omni::native_call::RealBuffer out;
    assert(color_page(&colors,1,1,out)&&out.values==std::vector<double>({1.,0.,1.}));
    assert(!color_page(&colors,1,2,out));
    assert(matrix_page(&arrays,1,1,out)&&out.values.size()==12);
    assert(!matrix_page(&arrays,1,2,out));
    assert(cache_page(&arrays,0,24,0,454,out)&&out.values.size()==8);
    assert(!cache_page(&arrays,241,24,0,1,out));
    assert(!cache_page(&arrays,0,24,2,1,out));
    std::vector<double> snapshot;
    std::size_t budget=24;
    assert(!observe_matrices(&arrays,1,budget,snapshot));
    assert(observe_matrices(&arrays,2,budget,snapshot)&&snapshot.size()==24&&budget==0);
    assert(!observe_matrices(&arrays,2,budget,snapshot));
    arrays.m.off.x=std::numeric_limits<double>::infinity();
    assert(!cache_page(&arrays,1,24,0,1,out)&&!matrix_page(&arrays,0,1,out));
    std::vector<double> data{-9,2000,2000};
    data.resize(18003,0.);
    data[3+3*1999]=9;data.back()=7;
    assert(pla_page(data,2,24,1999,454,out)&&out.values.size()==14&&out.values[5]==9&&out.values.back()==7);
    assert(pla_page(data,2,24,0,454,out)&&out.values.size()==4091);
    assert(!pla_page(data,2,24,0,455,out));
    data={-9,87380,0};
    data.resize(262143,1.);
    assert(pla_page(data,2,24,87379,454,out)&&out.values.size()==8);
    data.pop_back();
    assert(!pla_page(data,2,24,0,1,out));
}
