#include "omni_field_tree.h"
#include "omni_constraint_targets.h"
#include "omni_snapshot_pages.h"
#include <cassert>
using namespace omni::external;
struct Layer {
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
int main(){
    Layer root,child,mask,peer;unsigned target=4;int doc=0;
    root.down=&child;root.mask=&mask;root.next=&peer;child.target=&target;
    List list{&root};std::vector<double> tree,result;
    auto collect=[&](bool strict=false){return field_tree<List,Layer>(list,[](auto* p){return p;},&doc,[](auto* p){return *p;},tree,strict);};
    assert(collect()&&tree.size()==45&&tree[0]==2);
    assert(tree[1]==-1&&tree[12]==0&&tree[13]==1&&tree[21]==4&&tree[23]==0&&tree[24]==2&&tree[34]==-1);
    assert(field_page(tree,1,2,result)&&result.size()==25&&result[0]==4&&result[1]==1);
    assert(!field_page(tree,5,1,result)&&!field_page(tree,0,129,result));
    auto edited=tree;
    assert(field_edit_prior(tree,edited,2));
    assert(field_patch(edited,2,7,.25)&&edited[30]==.25);
    assert(!field_edit_prior(tree,edited,2)&&!field_patch(edited,2,7,.25));
    assert(field_patch(edited,1,6,0)&&edited[18]==0);
    assert(!field_edit_prior(tree,tree,4)&&!field_patch(edited,-1,6,0));
    auto blended=tree;
    assert(field_patch(blended,2,8,4));
    for(size_t i=0;i<tree.size();++i)assert(blended[i]==(i==31?4:tree[i]));
    assert(!field_edit_prior(blended,tree,2));
    auto appended=tree;
    appended.insert(appended.end(),{-1,0,2,101,0,0,3,1,0,0,0});
    assert(appended_folder(tree,appended,101,0));
    appended[31]=7;assert(!appended_folder(tree,appended,101,0));
    appended[31]=tree[31];appended[tree.size()+2]=1;assert(!appended_folder(tree,appended,101,0));
    assert(appended_folder({2},{2,-1,0,0,101,0,0,3,1,0,0,0},101,0));
    const auto original=tree;
    Layer folder,grandchild;
    mask.down=&grandchild;
    assert(collect());
    const auto masked=tree;
    child.next=&folder;
    assert(collect()&&appended_folder(masked,tree,100,0,0));
    auto corrupt=tree;corrupt[1+11*4]=2;
    assert(!appended_folder(masked,corrupt,100,0,0));
    assert(!appended_folder(masked,tree,101,0,0));
    const auto nested=tree;
    folder.strength=.75;
    assert(collect());
    const auto distinct=tree;
    std::vector<double> moved;
    assert(field_move_projection(distinct,2,1,false,moved));
    root.down=&folder;folder.next=&child;child.next=nullptr;
    assert(collect()&&tree==moved);
    assert(field_move_projection(tree,1,2,true,moved)&&moved==distinct);
    assert(!field_move_projection(nested,1,3,true,moved)); // child to mask
    assert(!field_move_projection(distinct,1,2,false,moved)); // already adjacent
    root.down=&child;folder.next=nullptr;child.next=nullptr;mask.down=nullptr;
    assert(collect()&&tree==original);
    assert(field_move_projection(original,0,3,true,moved));
    root.next=nullptr;peer.next=&root;list.first=&peer;
    assert(collect()&&tree==moved);
    assert(field_move_projection(tree,1,0,false,moved)&&moved==original);
    list.first=&root;root.next=&peer;peer.next=nullptr;
    Layer second_mask;
    second_mask.strength=.5;mask.next=&second_mask;mask.down=&grandchild;
    assert(collect()&&field_move_projection(tree,2,4,true,moved));
    root.mask=&second_mask;second_mask.next=&mask;mask.next=nullptr;
    assert(collect()&&tree==moved);
    root.mask=&mask;mask.down=nullptr;second_mask.next=nullptr;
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
    child.next=&source;assert(!cache_tree<Layer>(&root,&source,4,24,0,2,observe,page));
}
