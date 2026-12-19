#pragma once
#include "omni_native_call.h"
namespace omni::external {
template<class Array,class Append>
bool motion_page(const Array& array,int total,int start,int size,int width,native_call::RealBuffer& out,Append append){
    if(!array.GetPointer()||start<0||size<1||width<1||size>4096/width||start>total||size>total-start)return false;
    out.values.clear();
    for(int i=0;i<size;++i)append(array[start+i],out.values);
    return out.values.size()==static_cast<std::size_t>(width*size)&&native_call::valid_buffer(out);
}
}
