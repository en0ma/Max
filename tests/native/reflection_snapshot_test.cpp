#include "omni_reflection_snapshot.h"
#include <cassert>
#include <iostream>
int main() {
    using namespace omni;
    ReflectionCollector c(40);
    ReflectedMember package;
    package.kind=ReflectionKind::package;
    for(int i=0;i<32;++i) assert(c.add(package.kind,&package));
    ReflectedMember f;
    f.kind=ReflectionKind::const_instance_function;
    f.arity=10;
    f.captured=8;
    f.invocation_enabled=true;
    assert(c.add(f.kind,&f));
    auto s=c.finish(false,false);
    assert(s.visited==33 && s.captured==32 && s.counts[0]==32 && s.counts[4]==1);
    assert(s.incomplete_signatures==1 && !s.rows[0].invocation_enabled);
    assert(s.status==ReflectionStatus::truncated);
    for(int i=0;i<7;++i) assert(c.add(ReflectionKind::other));
    assert(!c.can_visit() && !c.add(ReflectionKind::other));
    assert(c.finish(false,true).status==ReflectionStatus::complete);
    assert(c.finish(true,false).status==ReflectionStatus::error);
    std::cout<<"Reflection fixture passed: bounded inventory, signature sample and disabled invocation\n";
}
