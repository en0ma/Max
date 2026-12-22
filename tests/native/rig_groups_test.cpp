#include "omni_constraint_targets.h"
#include <cassert>
#include <array>
#include <string>
using namespace omni::external;
struct Row {std::string path,group;int type;};
int main(){
    const auto matches=[](const std::vector<double>& data){
        RigPrior prior(data);
        return prior.row(1,2)&&prior.take(.25)&&prior.take(1)&&prior.path(21,15,0)&&prior.take(-42)&&
               prior.path(22,23,0)&&prior.take(1)&&prior.take(-2)&&prior.take(3)&&
               prior.row(0,0)&&prior.take(.75)&&prior.done();
    };
    const std::vector<double> typed={-1,1,2,.25,1,21,15,0,-42,22,23,0,1,-2,3,0,0,.75};
    assert(matches(typed));
    for(std::size_t i=0;i<typed.size();++i){
        auto data=typed;data[i]+=1;
        assert(!matches(data));
        data.resize(i);assert(!matches(data));
    }
    auto surplus=typed;surplus.push_back(0);assert(!matches(surplus));
    const std::vector<double> legacy={.25,1,.75};
    RigPrior old(legacy);assert(old.row(1,0)&&old.take(.25)&&old.take(1)&&old.row(0,0)&&old.take(.75)&&old.done());
    RigPrior missing(legacy);assert(!missing.row(1,1));
    RigPrior limits(typed);assert(!limits.row(17,0)&&!limits.row(0,9));
    std::vector<Row> rows={{"link1","a",1},{"weight1","a",2},{"p1","a",3},{"link2","b",1},{"weight2","b",2},{"p2","b",3}};
    auto link=[](const Row& row){return row.type==1;};
    auto weight=[](const Row& row){return row.type==2;};
    auto flag=[](const Row& row){return row.type==3;};
    std::vector<std::vector<std::size_t>> groups;
    assert(rig_groups(rows,link,weight,flag,groups));
    assert((groups==std::vector<std::vector<std::size_t>>{{0,1,2},{3,4,5}}));
    assert(rig_group_field(rows,groups,"link1","a"));
    assert(rig_group_field(rows,groups,"unrelated_custom","other_group"));
    assert(!rig_group_field(rows,groups,"opaque_custom","a"));
    assert(!rig_group_field(rows,groups,"link1","b"));
    for(int fault=0;fault<4;++fault){
        auto bad=rows;
        if(fault==0)bad[0].group="";
        if(fault==1)bad[4].group="a";
        if(fault==2)bad[2].type=2;
        if(fault==3)bad[2].type=9;
        assert(!rig_groups(bad,link,weight,flag,groups));
    }
    assert(rig_permutation(std::vector<int>{1,0},2));
    for(auto invalid:{std::vector<int>{0,1},std::vector<int>{1,1},std::vector<int>{-1,0},std::vector<int>{0,2},std::vector<int>{1}})
        assert(!rig_permutation(invalid,2));
    std::vector<std::int32_t> order;
    assert(rig_remove_order(3,1,order)&&(order==std::vector<std::int32_t>{0,2,1}));
    assert(rig_remove_order(3,0,order)&&(order==std::vector<std::int32_t>{1,2,0}));
    assert(rig_remove_order(2,1,order)&&(order==std::vector<std::int32_t>{0,1}));
    for(auto [count,index]:{std::pair{1,0},std::pair{17,0},std::pair{3,-1},std::pair{3,3}})assert(!rig_remove_order(count,index,order));
    struct Resources {std::array<unsigned,16> ids;std::size_t count;};
    const Resources repeated{{7,7},2};
    std::vector<unsigned> ids;
    using Counts=std::vector<std::int32_t>;
    assert(rig_delete_prior(repeated,Counts{1,2,-1,2},{2,0,2},ids)&&(ids==std::vector<unsigned>{7,0,7}));
    assert(rig_delete_prior(Resources{{},0},Counts{0,-17,-1},{16,0},ids)&&(ids==std::vector<unsigned>{0,0}));
    for(const auto& bad:{Counts{1,2,-2,2},Counts{1,2,0,2},Counts{1,-3,-1,2},Counts{1,2,INT32_MIN,2},Counts{1,2,-1}})
        assert(!rig_delete_prior(repeated,bad,{2,0,2},ids));
    assert(!rig_delete_prior(Resources{{7,0},2},Counts{1,2,-1,2},{2,0,2},ids));
    assert(!rig_delete_prior(repeated,Counts{1,17,0},{17,0},ids));
    std::vector<std::pair<int,unsigned>> links={{10,7},{11,7},{12,0}};
    assert(rig_slot_alias(links,10,7u,7u));
    assert(!rig_slot_alias(links,11,0u,7u));
    assert(rig_slot_alias(links,11,7u,0u,true));
    assert(rig_slot_alias(links,12,0u,0u,true));
    assert(rig_slot_alias(links,13,0u,0u,true));
    assert(!rig_slot_alias(links,13,7u,0u,true));
    assert(rig_slot_alias(links,13,0u,7u));
    assert((links==std::vector<std::pair<int,unsigned>>{{10,7},{13,7}}));
    links.emplace_back(10,7);
    assert(!rig_slot_alias(links,10,7u,0u,true));
    auto same=[](int a,int b){return a==b;};
    const std::vector<int> prior{1,2,3,4,5},survivors{1,2,5};const std::vector<std::size_t> removed{2,3};
    assert(rig_removed_projection(prior,survivors,removed,same));
    for(const auto& bad:{std::vector<int>{1,9,5},std::vector<int>{2,1,5},std::vector<int>{1,2,4},std::vector<int>{1,2}})
        assert(!rig_removed_projection(prior,bad,removed,same));
    assert(!rig_removed_projection(prior,survivors,std::vector<std::size_t>{2,2},same));
    assert(!rig_removed_projection(prior,survivors,std::vector<std::size_t>{2,9},same));
}
