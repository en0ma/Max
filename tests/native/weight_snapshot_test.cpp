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
    struct Sparse {
        int count=2,first=3;
        double weight=.25;
        int GetWeightCount(int){return count;}
        double GetWeight(int,int point){return point==3?.25:.75;}
        void GetIndexWeight(int,int ordinal,int& point,double& w){
            point=ordinal?1:first;w=ordinal?.75:weight;
        }
    } sparse;
    std::vector<double> entries;
    assert(sparse_weights(&sparse,0,4,2,0,2046,entries)&&entries==std::vector<double>({2,0,4,3,.25,1,.75}));
    assert(sparse_weights(&sparse,0,4,2,1,2,entries)&&entries==std::vector<double>({2,1,4,1,.75}));
    assert(sparse_weights(&sparse,0,4,2,2,2,entries)&&entries.size()==3);
    assert(!sparse_weights(&sparse,0,4,2,3,1,entries)&&!sparse_weights(&sparse,0,4,2,0,2047,entries));
    sparse.count=1;assert(!sparse_weights(&sparse,0,4,2,0,2,entries));
    sparse.count=2;sparse.weight=.75;
    for(int point:{3,1,4,-1}){
        sparse.first=point;assert(!sparse_weights(&sparse,0,4,2,0,2,entries)&&entries.size()==3);
    }
    WeightSnapshot w;
    Rig rig;
    int doc=0;
    auto collect=[&](std::size_t n){return w.collect(&rig,&doc,2,n,[](auto* p){return *p;});};
    assert(!collect(116)&&collect(117));
    std::vector<double> initial,changed;
    w.watch_values(initial);
    assert(initial.size()==117);
    auto original=w;
    for(int fault=0;fault<4;++fault){
        auto altered=w;
        if(fault==0)altered.geometry[0]=3;
        if(fault==1)altered.joints[0]=4;
        if(fault==2)altered.rest[1][48]=1.5;
        if(fault==3)altered.weights[0]=.25f;
        altered.watch_values(changed);assert(initial!=changed);
    }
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
    std::vector<double> page;
    assert(WeightSnapshot::map_page(std::vector<float>{.5f,0.f,.75f},1,4094,page));
    assert(page==std::vector<double>({3.,1.,0.,.75}));
    assert(WeightSnapshot::map_page(std::vector<float>{.5f},1,1,page)&&page==std::vector<double>({1.,1.}));
    assert(!WeightSnapshot::map_page(std::vector<float>{.5f},-1,1,page));
    assert(!WeightSnapshot::map_page(std::vector<float>{.5f},0,0,page));
    assert(!WeightSnapshot::map_page(std::vector<float>{std::nanf("")},0,1,page));
    assert(WeightSnapshot::map_page(std::vector<float>(5000,.5f),0,4094,page)&&page.size()==4096);
    assert(!WeightSnapshot::map_page(std::vector<float>(5000,.5f),0,4095,page));
    assert(w.patch(0,1,.5,0)&&w.change_joint(1,false)&&w.change_joint(3,true));
    assert(w.weights==std::vector<float>(4)&&w.joints[0]==2&&w.joints[1]==3);
    auto added=w;
    added.rest.back()[48]=12;
    assert(w.accept_added_rest(added,3)&&w==added);
    added.rest.front()[48]=8;
    assert(w.accept_added_rest(added,3)&&w!=added);
    rig.ids[1]=0;assert(!collect(117));
    rig.ids[1]=1;assert(!collect(117));
    // Stale IDs and before-values fail, and all other rows remain unchanged.
    const WeightSnapshot::MatrixValues identity={0,0,0,1,0,0,0,1,0,0,0,1};
    WeightSnapshot bind;
    bind.points=2;bind.joints={1,2};bind.weights={.5f,0.f,.5f,0.f};bind.geometry=identity;
    WeightSnapshot::RestValues state{};
    for(int i=0;i<4;++i)std::copy(identity.begin(),identity.end(),state.begin()+12*i);
    state.back()=1;bind.rest={state,state};
    assert(bind.preview_ready());
    for(int fault=0;fault<6;++fault){
        auto broken=bind;
        if(fault==0)broken.weights[0]=.25f;
        if(fault==1)broken.geometry[3]=0.;
        if(fault==2)broken.rest[0][12]=1.;
        if(fault==3)broken.weights.assign(4,0.f);
        if(fault==4)broken.weights.pop_back();
        if(fault==5)broken.weights[1]=std::nanf("");
        assert(!broken.preview_ready());
    }
    assert(WeightSnapshot::rest_valid(state));
    {
        auto prior=bind;prior.geometry=identity;prior.rest={state,state};
        auto actual=prior;
        std::vector<WeightSnapshot::MatrixValues> pose={identity,identity};
        pose[1][1]=100.;actual.rest[1][25]=100.;actual.rest[1][37]=-100.;
        assert(prior.bind_readback(actual,pose));
        for(int fault=0;fault<7;++fault){
            auto broken=actual;
            if(fault==0)broken.weights[0]+=.01f;
            if(fault==1)broken.joints[1]=3;
            if(fault==2)broken.points=3;
            if(fault==3)broken.geometry[0]=1;
            if(fault==4)broken.rest[1][37]=100;
            if(fault==5)broken.rest[1][25]=99;
            if(fault==6)broken.rest[1][48]=-1;
            assert(!prior.bind_readback(broken,pose));
        }
        actual.rest.pop_back();assert(!prior.bind_readback(actual,pose));
    }
    auto after=state;after[0]=2;after[12]=-2;after.back()=3;
    std::vector<double> restEdit(state.begin(),state.end());restEdit.insert(restEdit.end(),after.begin(),after.end());
    assert(!bind.patch_rest(1,1,restEdit)&&!bind.patch_rest(2,2,restEdit));
    restEdit[61]=2;assert(!bind.patch_rest(1,2,restEdit));restEdit[61]=-2;
    assert(bind.patch_rest(1,2,restEdit)&&bind.rest[0]==state&&bind.rest[1]==after);
    assert(!bind.patch_rest(1,2,restEdit));
    Rig::Rest rest;
    WeightSnapshot::assign_rest(rest,after);
    WeightSnapshot::RestValues observed;
    assert(WeightSnapshot::rest_values(rest,observed)&&observed==after);
    std::vector<double> matrixEdit(identity.begin(),identity.end());
    matrixEdit.insert(matrixEdit.end(),identity.begin(),identity.end());matrixEdit[12]=3;
    matrixEdit[15]=0;assert(!bind.patch_geometry(matrixEdit));matrixEdit[15]=1;
    assert(bind.patch_geometry(matrixEdit)&&bind.geometry[0]==3&&!bind.patch_geometry(matrixEdit));
    const auto prior=bind;
    std::vector<double> maps={.5,0,.5,0, .25,0,.75,0};
    assert(!bind.patch_maps(std::vector<int>{2,1},maps));
    maps[6]=.5;assert(!bind.patch_maps(std::vector<int>{1,2},maps)&&bind==prior);
    maps[6]=.75;assert(bind.patch_maps(std::vector<int>{1,2},maps));
    assert(bind.weights==std::vector<float>({.25f,0.f,.75f,0.f})&&bind.rest==prior.rest&&bind.geometry==prior.geometry);
    assert(!bind.patch_maps(std::vector<int>{1,2},maps));
    // Large complete maps are staged in wire-sized pages. Reject overlap,
    // stale priors and non-normalized replacements before publication.
    WeightSnapshot staged;
    staged.points=3;staged.joints={1,2};staged.weights={.5f,0.f,.5f,.5f,1.f,.5f};
    WeightMapUpload upload;
    assert(!upload.staging_only({1,3,0,0},6));
    assert(upload.staging_only({1,2,3,0,0},6));
    assert(!upload.staging_only({1,2,-1,0,0},6));
    const std::vector<std::int32_t> first={1,2,3,0,0};
    const std::vector<std::int32_t> second={1,2,3,1,0};
    assert(upload.accept(7,first,{.5,0,.5,.25,0,.5})==WeightMapUpload::State::pending);
    assert(!upload.apply(staged));
    assert(upload.accept(7,first,{.5,0,.5,.25,0,.5})==WeightMapUpload::State::rejected);
    assert(!upload.pending());
    assert(upload.accept(7,first,{.5,0,.5,.25,0,.5})==WeightMapUpload::State::pending);
    assert(!upload.staging_only(second,6));
    assert(upload.accept(7,second,{.5,1,.5,.75,1,.5})==WeightMapUpload::State::complete);
    assert(upload.apply(staged));
    assert(staged.weights==std::vector<float>({.25f,0.f,.5f,.75f,1.f,.5f}));
    upload.reset();
    assert(upload.accept(7,first,{.5,0,.25,.5,0,.25})==WeightMapUpload::State::pending);
    assert(upload.accept(7,second,{.5,1,.5,.5,1,.5})==WeightMapUpload::State::complete);
    assert(!upload.apply(staged));
    upload.reset();
    // A different double prior must not be accepted just because float
    // conversion would round it back to the stored value.
    assert(upload.accept(7,first,{.25+1e-12,0,.5,.5,0,.5})==WeightMapUpload::State::pending);
    assert(upload.accept(7,second,{.75,1,.5,.5,1,.5})==WeightMapUpload::State::complete);
    const auto untouched=staged;
    assert(!upload.apply(staged)&&staged==untouched);
    upload.reset();
    // Exercise a true multi-page upload, including a final short page.
    staged.points=4097;staged.weights.assign(8194,.5f);
    for(int j=0;j<2;++j)for(int offset=0;offset<4097;offset+=2048){
        const int count=std::min(2048,4097-offset);
        std::vector<double> values(2*count,.5);
        std::fill(values.begin()+count,values.end(),j==0?.25:.75);
        const auto status=upload.accept(7,{1,2,4097,j,offset},values);
        assert(status==(j==1&&offset==4096?WeightMapUpload::State::complete:WeightMapUpload::State::pending));
    }
    assert(upload.apply(staged)&&staged.weights.front()==.25f&&staged.weights.back()==.75f);
    // Real CA backends use UInt16 bins. Validate only authored map values
    // within that documented resolution; retain exact metadata and priors.
    auto quantized=staged;
    for(auto& value:quantized.weights)value=static_cast<float>(std::floor(double(value)*65535.)/65535.);
    assert(staged!=quantized&&staged.map_readback(quantized));
    for(int failure=0;failure<7;++failure){
        auto changed=quantized;
        if(failure==0)changed.geometry[0]+=1.;
        if(failure==1)std::swap(changed.joints[0],changed.joints[1]);
        if(failure==2)changed.rest.emplace_back();
        if(failure==3)changed.points-=1;
        if(failure==4)changed.weights.pop_back();
        if(failure==5)changed.weights[0]=static_cast<float>(.25-2./65535.);
        if(failure==6)changed.weights.back()=std::nanf("");
        assert(!staged.map_readback(changed));
    }
    assert(WeightSnapshot::map_value_matches(0.,0.)&&WeightSnapshot::map_value_matches(1.,1.));
    assert(!WeightSnapshot::map_value_matches(0.,-1e-8)&&!WeightSnapshot::map_value_matches(1.,1.+1e-8));
    assert(!WeightSnapshot::map_value_matches(std::nan(""),.5));
    // The new readback policy must not relax exact stale-prior checks.
    WeightMapUpload stale;
    const std::vector<std::int32_t> stale_first={1,2,3,0,0},stale_second={1,2,3,1,0};
    WeightSnapshot prior_map;prior_map.points=3;prior_map.joints={1,2};prior_map.weights.assign(6,.5f);
    assert(stale.accept(7,stale_first,{.5+1e-12,.5,.5,.25,.25,.25})==WeightMapUpload::State::pending);
    assert(stale.accept(7,stale_second,{.5,.5,.5,.75,.75,.75})==WeightMapUpload::State::complete);
    assert(!stale.apply(prior_map)&&prior_map.weights==std::vector<float>(6,.5f));
    WeightMapUpload ratios;
    using State=WeightMapUpload::State;
    const std::vector<double> row_a={.5,.5,.5,.25,0,1e-80},row_b={.5,.5,.5,.5,0,3e-80};
    assert(ratios.accept(7,stale_first,row_a,true)==State::pending);
    assert(ratios.accept(7,stale_second,row_b)==State::rejected&&!ratios.pending());
    assert(ratios.accept(7,stale_first,row_a)==State::pending);
    assert(ratios.accept(7,stale_second,row_b)==State::complete);
    assert(!ratios.apply(prior_map)&&prior_map.weights==std::vector<float>(6,.5f));
    ratios.reset();
    assert(ratios.accept(7,stale_second,row_b,true)==State::pending);
    assert(ratios.accept(7,{1,2,3,0,1},{.5,.5,0,1e-80},true)==State::pending);
    assert(!ratios.apply(prior_map));
    assert(ratios.accept(7,{1,2,3,0,0},{.5,.25},true)==State::complete);
    prior_map.weights[5]=0;
    assert(!ratios.apply(prior_map)&&prior_map.weights[0]==.5f);
    prior_map.weights[5]=.5f;
    assert(ratios.apply(prior_map));
    assert(prior_map.weights==std::vector<float>({1.f/3,0,.25f,2.f/3,0,.75f}));
    ratios.reset();
    assert(ratios.accept(7,stale_first,{1.f/3,0,.25,.25,0,.25},true)==State::pending);
    assert(ratios.accept(7,stale_second,{2.f/3,0,.75,.5,0,.75},true)==State::complete);
    assert(!ratios.apply(prior_map));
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
