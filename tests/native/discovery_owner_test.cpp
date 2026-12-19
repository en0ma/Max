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
    const Policy boolean{"ob:bool",Receiver::object,Guard::none,Value::boolean,1,0,0,0,1};
    assert(result(boolean,native_call::Result{true}));
    assert(result(boolean,native_call::Result{false}));
    assert(!result(boolean,native_call::Result{std::array<std::int32_t,1>{1}}));
    assert(!result(boolean,native_call::Result{std::array<double,1>{1}}));
    const Policy bounded{"ob:wide",Receiver::object,Guard::bounded_values,Value::wide,1,0,0,0,0,
        INT64_MIN,INT64_MAX,2,{ArgumentPolicy{Value::wide,1,0,0,INT64_MIN,INT64_MAX},ArgumentPolicy{Value::boolean,1,0,1}}};
    request.count=2;request.arguments[0]=native_call::Int64Value{INT64_MIN};request.arguments[1]=true;
    assert(arguments(bounded,request,0,0));
    assert(result(bounded,native_call::Result{native_call::Int64Value{INT64_MAX}}));
    request.arguments[1]=std::int32_t(1);
    assert(!arguments(bounded,request,0,0));
    assert(!result(bounded,native_call::Result{std::array<double,1>{1}}));
    const Policy rows[]={p,p};
    assert(find(rows,p.id)==nullptr);
    const MutationPolicy mutation{"ob:writer","ob:getter",Value::real,3,-8,8,-10,10};
    request.count=1;request.arguments[0]=native_call::VectorValue{1,2,3};
    native_call::Result wanted;
    assert(desired(mutation,request,wanted));
    assert(matches(mutation,wanted,native_call::Result{native_call::VectorValue{1,2,3}}));
    assert(!matches(mutation,wanted,native_call::Result{native_call::VectorValue{1,2,4}}));
    request.arguments[0]=native_call::VectorValue{9,2,3};
    assert(!desired(mutation,request,wanted));
    request.arguments[0]=std::int32_t(3);
    assert(!desired(mutation,request,wanted));
    const MutationPolicy writers[]={mutation,mutation};
    assert(find_mutation(writers,mutation.id)==nullptr);
}
