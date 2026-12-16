#include "omni_discovery_owner_policy.h"
#include <cassert>
using namespace omni;
int main() {
    using namespace discovery_owner;
    const Policy p{"ob:fixture",Receiver::point,Guard::point_index,Value::real,3,0,8,-10,10};
    typed_wire::Request request{};
    assert(!arguments(p,request,4,0));
    request.count=1;request.arguments[0]=std::int32_t(3);
    assert(arguments(p,request,4,0));
    request.arguments[0]=std::int32_t(4);
    assert(!arguments(p,request,4,0));
    request.arguments[0]=3.0;
    assert(!arguments(p,request,4,0));
    assert(result(p,native_call::Result{std::array<double,3>{1,2,3}}));
    assert(!result(p,native_call::Result{std::array<double,3>{1,2,11}}));
    assert(!result(p,native_call::Result{std::array<double,1>{1}}));
    const Policy rows[]={p,p};
    assert(find(rows,p.id)==nullptr);
}
