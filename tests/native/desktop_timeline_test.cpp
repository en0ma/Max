#include "omni_desktop_timeline.h"
#include <cassert>
#include <vector>
#include <limits>
int main(){
    using namespace omni::desktop;using omni::native_call::Status;
    Preview preview;
    assert(preview.permits(true));assert(preview_time(.5,24,0,1,false));
    for(double bad:{-.1,1.1,.51,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()})assert(!preview_time(bad,24,0,1,false));
    assert(!preview_time(0,0,0,1,false));assert(!preview_time(0,241,0,1,false));
    assert(!preview_time(0,24,0,1,true));assert(!preview_time(241.,1,0,300,false));
    assert(preview_time(240.,1,0,300,false));assert(preview_time(0,24,-1,10,false));
    for(int fault:{0,1,2,3,4}){
        Preview state;std::vector<int> calls;int validations=0;
        const auto result=seek_preview(state,.5,24,0,1,false,[&]{calls.push_back(1);},
            [&]{calls.push_back(2);return fault!=1;},[&]{calls.push_back(4);return fault!=3;},
            [&]{calls.push_back(3);return (++validations==1?fault!=2:fault!=4);},[&]{calls.push_back(5);});
        assert(state.sampled&&!state.permits(true)&&state.permits(false)&&state.permits(true,true));
        assert(result==(fault?Status::failed:Status::ok));
        assert((calls==(!fault?std::vector<int>{1,2,3,4,3,5}:fault==1?std::vector<int>{1,2}:
            fault==2?std::vector<int>{1,2,3}:fault==3?std::vector<int>{1,2,3,4}:std::vector<int>{1,2,3,4,3})));
    }
    bool entered=false;
    assert(seek_preview(preview,.51,24,0,1,false,[&]{entered=true;},[]{return true;},[]{return true;},[]{return true;},[]{})==Status::invalid_arguments);
    assert(!entered&&!preview.sampled);
}
