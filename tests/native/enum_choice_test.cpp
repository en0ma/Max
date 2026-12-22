#include "omni_enum_choice.h"
#include <cassert>
using namespace omni::external;
int main(){
    constexpr EnumChoice choices[]={{"LINEAR",10,20,0},{"OBJECT",10,21,3}};
    auto contains=[](int value){return value==0;};
    int result=99;
    assert(enum_choice("LINEAR",10,20,choices,contains,result)&&result==0);
    for(auto args:{EnumChoice{"UNKNOWN",10,20,0},EnumChoice{"LINEAR",11,20,0},EnumChoice{"LINEAR",10,21,0},EnumChoice{"OBJECT",10,21,3}}){
        result=99;
        assert(!enum_choice(args.symbol,args.owner,args.parameter,choices,contains,result)&&result==99);
    }
    constexpr EnumChoice ambiguous[]={{"LINEAR",10,20,0},{"LINEAR",10,20,1}};
    assert(!enum_choice("LINEAR",10,20,ambiguous,[](int){return true;},result));
}
