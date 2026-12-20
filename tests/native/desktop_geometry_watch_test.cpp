#include "omni_desktop_geometry_watch.h"
#include <cassert>
int main(){
    // Model the flattened mesh, selection and corner-attribute observation.
    // No dirty-counter changes are required for this watcher to reject drift.
    std::vector<double> state{4,1,0.,0.,0.,1,2,.25};
    bool readable=true;
    auto read=[&](auto& out,auto& budget){
        if(!readable||budget<state.size())return false;
        budget-=state.size();out=state;return true;
    };
    omni::desktop::GeometryWatch watch;
    std::size_t budget=32;
    assert(watch.capture(read,budget)&&budget==24);
    budget=32;assert(watch.unchanged(read,budget));
    for(unsigned index:{2,5,7}){
        const auto old=state[index];state[index]+=.125;
        budget=32;assert(!watch.unchanged(read,budget));state[index]=old;
    }
    state.push_back(9);budget=32;assert(!watch.unchanged(read,budget));state.pop_back();
    budget=1;assert(!watch.unchanged(read,budget));
    readable=false;budget=32;assert(!watch.unchanged(read,budget));
    assert(!watch.capture(read,budget));
}
