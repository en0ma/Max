#include "omni_parameter_value.h"
#include <cassert>
#include <limits>
#include <iostream>
int main() {
    using namespace omni;
    auto i=integer_value(9223372036854775807LL,true);
    assert(i.kind==ValueKind::integer64 && i.integer==9223372036854775807LL);
    assert(integer_value(-42,false).integer==-42);
    auto n=numeric_value(2.5);
    assert(n.kind==ValueKind::real && n.numbers[0]==2.5);
    auto v=vector_value(1,2,3);
    assert(v.kind==ValueKind::vector3 && v.numbers[2]==3);
    assert(numeric_value(std::numeric_limits<double>::infinity()).kind==ValueKind::nonfinite);
    assert(vector_value(1,std::numeric_limits<double>::quiet_NaN(),3).kind==ValueKind::nonfinite);
    ParameterSnapshot snapshot;
    assert(snapshot.count==0 && snapshot.status==ParameterStatus::invalid);
    std::cout<<"Parameter value fixture passed: integer precision, scalar/vector transport and nonfinite rejection\n";
}
