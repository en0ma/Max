#include "omni_constraint_targets.h"
#include <cassert>
using namespace omni::external;
struct Entry {unsigned id,parent;bool joint;};
int main(){
    std::vector<Entry> nodes={{1,0,true},{2,1,true},{3,2,true},{4,0,false}};
    auto joint=[](const Entry& e){return e.joint;};
    assert(rig_target_hierarchy(nodes,1,3,true,joint));
    assert(rig_target_hierarchy(nodes,1,4,false,joint));
    assert(rig_target_hierarchy(nodes,1,0,false,joint));
    assert(!rig_target_hierarchy(nodes,1,3,false,joint));
    assert(!rig_target_hierarchy(nodes,1,4,true,joint));
    assert(!rig_target_hierarchy(nodes,1,1,true,joint));
    assert(!rig_target_hierarchy(nodes,1,99,false,joint));
    assert(!rig_target_hierarchy(nodes,99,4,false,joint));
    assert(!rig_target_hierarchy(nodes,1,2,true,joint));
    nodes.push_back({5,2,true});assert(!rig_target_hierarchy(nodes,1,3,true,joint));
    assert(rig_target_hierarchy(nodes,1,3,true,joint,true));
    nodes.push_back({6,5,true});assert(rig_target_hierarchy(nodes,1,3,true,joint,true));
    nodes.push_back({7,6,true});nodes.push_back({8,7,true});nodes.push_back({9,8,true});
    assert(!rig_target_hierarchy(nodes,1,3,true,joint,true));
    for(int i=0;i<4;++i)nodes.pop_back();
    nodes.back().joint=false;assert(!rig_target_hierarchy(nodes,1,3,true,joint,true));nodes.pop_back();
    nodes[1].joint=false;assert(!rig_target_hierarchy(nodes,1,3,true,joint));nodes[1].joint=true;
    nodes[1].parent=3;assert(!rig_target_hierarchy(nodes,1,3,true,joint));
    assert(!rig_target_hierarchy(nodes,1,3,false,joint));
    nodes.clear();for(unsigned i=1;i<=67;++i)nodes.push_back({i,i-1,true});
    assert(!rig_target_hierarchy(nodes,1,67,true,joint));
    nodes.clear();for(unsigned i=1;i<=6;++i)nodes.push_back({i,i-1,true});
    assert(rig_target_hierarchy(nodes,1,6,true,joint,true));
    nodes.insert(nodes.end(),{{7,1,true},{8,7,true},{9,8,true},{10,9,true},{11,2,true},{12,11,true}});
    assert(rig_target_hierarchy(nodes,1,6,true,joint,true));
    assert(!rig_target_hierarchy(nodes,1,6,true,joint));
    nodes.push_back({13,10,true});assert(!rig_target_hierarchy(nodes,1,6,true,joint,true));
    // Independently bound the total node budget of a sibling subtree.
    nodes={{1,0,true}};for(unsigned i=2;i<=64;++i)nodes.push_back({i,1,true});
    assert(rig_side_tree(nodes,1,joint));
    nodes.push_back({65,1,true});assert(!rig_side_tree(nodes,1,joint));
}
