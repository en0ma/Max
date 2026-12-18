#include "omni_wire_removal.h"
#include <cassert>
int main(){
    using Plan=omni::external::WireRemoval<int,int>;
    Plan plan{{{1,3},{4,5}},{{2,3}}};
    assert(plan.prepare(1,2,3)&&plan.from_output&&plan.incoming.size()==1&&plan.incoming[0].path==4);
    Plan fan{{{1,3}},{{2,3},{6,7}}};
    assert(fan.prepare(1,2,3)&&!fan.from_output&&fan.outgoing.size()==1);
    Plan both{{{1,3},{4,5}},{{2,3},{6,7}}};
    assert(both.prepare(1,2,3)&&both.selective()&&!fan.selective()&&!plan.selective());
    Plan duplicate{{{1,3},{1,3}},{{2,3}}};
    assert(!duplicate.prepare(1,2,3));
    Plan stale{{{1,3}},{{2,4}}};
    assert(!stale.prepare(1,2,3));
}
