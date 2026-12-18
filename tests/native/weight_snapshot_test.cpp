#include "omni_weight_snapshot.h"
#include "omni_snapshot_pages.h"
#include <cassert>
using namespace omni::external;
struct Rig {
    struct V{double x=0,y=0,z=0;};
    struct M{V off;struct {V v1,v2,v3;} sqmat;};
    struct Rest{M m_bMg,m_bMi,m_oMg,m_oMi;double m_Len=1;};
    M geometry;
    Rest states[2];
    M GetGeomMg(){return geometry;}
    Rest GetJointRestState(int i){return states[i];}
    unsigned ids[2]={1,2};
    int GetJointCount(){return 2;}
    unsigned* GetJoint(int i,int*){return ids+i;}
    float GetWeight(int i,int p){return i==0&&p==1?0.5f:0.f;}
};
struct Colors {
    struct Color {double r,g,b;};
    int GetCount()const{return 1;}
    Color operator[](int)const{return {1,0,0};}
};
struct Node {
    Node *down=nullptr,*next=nullptr;
    const Node* GetDown()const{return down;}
    const Node* GetNext()const{return next;}
};
int main(){
    WeightSnapshot w;
    Rig rig;
    int doc=0;
    auto collect=[&](std::size_t n){return w.collect(&rig,&doc,2,n,[](auto* p){return *p;});};
    assert(!collect(116)&&collect(117));
    auto original=w;
    rig.states[1].m_Len=2;
    assert(collect(117)&&w!=original);
    rig.states[1].m_Len=1;rig.geometry.off.x=1;
    assert(collect(117)&&w!=original);
    rig.geometry.off.x=0;assert(collect(117)&&w==original);
    rig.states[0].m_bMi.sqmat.v1.x=std::nan("");
    assert(!collect(117));rig.states[0].m_bMi.sqmat.v1.x=0;
    assert(collect(117));
    assert(!w.change_joint(1,true)&&!w.change_joint(1,false));
    assert(!w.patch(0,1,0,1)&&!w.patch(0,1,.5,2)&&!w.patch(0,2,0,1));
    assert(w.patch(0,1,.5,0)&&w.change_joint(1,false)&&w.change_joint(3,true));
    assert(w.weights==std::vector<float>(4)&&w.joints[0]==2&&w.joints[1]==3);
    auto added=w;
    added.rest.back()[48]=12;
    assert(w.accept_added_rest(added,3)&&w==added);
    added.rest.front()[48]=8;
    assert(w.accept_added_rest(added,3)&&w!=added);
    rig.ids[1]=0;assert(!collect(117));
    rig.ids[1]=1;assert(!collect(117));
    Colors colors;
    std::vector<double> matrices(12),rgb;
    std::size_t budget=3;
    assert(!observe_colors(&colors,2,budget,rgb));
    assert(observe_colors(&colors,1,budget,rgb)&&budget==0);
    assert(!replace_instances(true,3,{0,0,1,1,0,0},matrices,rgb));
    assert(replace_instances(true,3,{1,0,0,0,0,1},matrices,rgb));
    assert(!replace_instances(false,12,std::vector<double>(36),matrices,rgb));
    assert(replace_instances(true,3,{0,0,1},matrices,rgb));
    assert(replace_instances(false,12,std::vector<double>(36),matrices,rgb));
    assert(matrices.size()==24&&!replace_instances(true,0,{1,0,1},matrices,rgb));
    Node source,root,a,b,c;
    root.down=&a;a.next=&b;b.down=&c;
    assert(cache_descendant(&root,&source,{{1,0}})==&c);
    assert(!cache_descendant(&root,&source,{{2}}));
    c.down=&b;assert(!cache_descendant(&root,&source,{{1,0,0}}));
    c.down=&source;assert(!cache_descendant(&root,&source,{{1,0,0}}));
}
