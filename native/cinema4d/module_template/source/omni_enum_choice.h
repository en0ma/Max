#pragma once
#include <string_view>
namespace omni::external {
struct EnumChoice { std::string_view symbol; int owner,parameter,value; };
// A symbol is meaningful only for this exact native owner and visible cycle.
template<class Choices,class Contains>
bool enum_choice(std::string_view symbol,int owner,int parameter,const Choices& choices,Contains contains,int& out){
    bool found=false;
    int value=0;
    for(const auto& row:choices)if(row.symbol==symbol&&row.owner==owner&&row.parameter==parameter){
        if(found||!contains(row.value))return false;
        found=true;value=row.value;
    }
    if(found)out=value;
    return found;
}
}
