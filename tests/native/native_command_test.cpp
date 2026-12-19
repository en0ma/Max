#include "omni_native_command.h"
#include <cassert>
int main(){
    using omni::native_call::Status;
    using omni::native_command::execute_checked;
    int state=0;
    auto invalidate=[&]{assert(state==0);state=1;};
    auto execute=[&]{assert(state==1);state=2;return true;};
    auto observe=[&]{assert(state==2);state=3;return true;};
    assert(execute_checked([]{return false;},invalidate,execute,observe)==Status::invalid_arguments);
    assert(state==0);
    assert(execute_checked([]{return true;},invalidate,execute,observe)==Status::ok);
    assert(state==3);
    state=0;
    assert(execute_checked([]{return true;},invalidate,[]{return false;},observe)==Status::failed);
    assert(state==1);
    state=0;
    assert(execute_checked([]{return true;},invalidate,execute,[]{return false;})==Status::failed);
    assert(state==2);
    state=0;
    assert(execute_checked([]{return true;},invalidate,[]()->bool{throw 1;},observe)==Status::failed);
    assert(state==1);
}
