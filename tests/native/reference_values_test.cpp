#include "omni_reference_values.h"
#include <cassert>
#include <limits>
#include <string_view>

int main(){
    using omni::external::reference::Values;
    const Values baseline{{0,5100,1},{1,2,3},{0,1,2},{0.25,0.5}};
    auto check=[&](const Values& live,std::string_view reason){
        assert(baseline.difference(live)==reason);
    };
    auto live=baseline;
    live.geometry[0]+=1e-8;
    check(live,"matched");
    live.geometry[0]+=1e-6;
    check(live,"geometry");
    live=baseline;
    live.hierarchy[0]=1;
    check(live,"hierarchy");
    live=baseline;
    live.topology[1]+=1e-9;
    check(live,"topology");
    live=baseline;
    live.attributes.pop_back();
    check(live,"attributes");
    live=baseline;
    live.attributes[1]=std::numeric_limits<double>::quiet_NaN();
    check(live,"attributes");
}
