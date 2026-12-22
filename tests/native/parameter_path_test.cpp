#include "omni_parameter_value.h"
#include <cassert>
int main() {
    std::array<omni::ParameterLevel,16> expected{},actual{};
    expected[0]={10,20,-1}; expected[1]={30,40,50};
    actual[0]={10,20,99}; actual[1]={30,40,50};
    assert(omni::parameter_path_matches(expected,2,actual,2));
    assert(!omni::parameter_path_matches(expected,1,actual,2));
    actual[1].creator=51;
    assert(!omni::parameter_path_matches(expected,2,actual,2));
    actual[1].creator=50; actual[0].dtype=21;
    assert(!omni::parameter_path_matches(expected,2,actual,2));
    assert(!omni::parameter_path_matches(expected,0,actual,0));
    assert(!omni::parameter_path_matches(expected,17,actual,17));
}
