#include "omni_constraint_targets.h"
#include <cassert>
#include <string>
using namespace omni::external;
struct Row {std::string path;int type;double value;};
int main(){
    std::vector<Row> before={{"enabled",0,1},{"target",1,7},{"strength",0,1}};
    auto after=before;after.push_back({"target2",1,0});after.push_back({"weight2",0,1});
    auto link=[](const Row& r){return r.type==1;};
    auto same=[](const Row& a,const Row& b){return a.type==b.type&&a.value==b.value;};
    auto fresh=[](const Row& r){return r.type==1?r.value==0:r.type==0;};
    assert(appended_rig_target(before,after,link,same,fresh));
    for(int fault=0;fault<7;++fault){
        auto bad=after;
        if(fault==0)bad[1].value=8;
        if(fault==1)bad[2].value=.5;
        if(fault==2)bad[3].value=9;
        if(fault==3)bad.push_back({"target3",1,0});
        if(fault==4)bad.push_back(bad[3]);
        if(fault==5)std::swap(bad[0],bad[1]);
        if(fault==6)bad[4].type=9;
        assert(!appended_rig_target(before,bad,link,same,fresh));
    }
    assert(!appended_rig_target(before,before,link,same,fresh));
    assert(!appended_rig_target(std::vector<Row>{},after,link,same,fresh));
}
