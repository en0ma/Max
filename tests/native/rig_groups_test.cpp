#include "omni_constraint_targets.h"
#include <cassert>
#include <string>
using namespace omni::external;
struct Row {std::string path,group;int type;};
int main(){
    std::vector<Row> rows={{"link1","a",1},{"weight1","a",2},{"p1","a",3},{"link2","b",1},{"weight2","b",2},{"p2","b",3}};
    auto link=[](const Row& row){return row.type==1;};
    auto weight=[](const Row& row){return row.type==2;};
    auto flag=[](const Row& row){return row.type==3;};
    std::vector<std::vector<std::size_t>> groups;
    assert(rig_groups(rows,link,weight,flag,groups));
    assert((groups==std::vector<std::vector<std::size_t>>{{0,1,2},{3,4,5}}));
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
}
