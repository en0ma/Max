#include "omni_motion_page.h"
#include <cassert>
#include <limits>
struct Data {
    const double* p;
    const double* GetPointer()const{return p;}
    double operator[](int i)const{return p[i];}
};
int main(){
    using omni::external::motion_page;
    double data[]={1,2,3};
    omni::native_call::RealBuffer out;
    auto copy=[](double v,auto& values){values.push_back(v);};
    assert(motion_page(Data{data},3,1,2,1,out,copy)&&out.values==std::vector<double>({2,3}));
    assert(!motion_page(Data{nullptr},3,0,1,1,out,copy));
    assert(!motion_page(Data{data},3,2,2,1,out,copy));
    assert(!motion_page(Data{data},3,0,1,3,out,copy));
    data[0]=std::numeric_limits<double>::infinity();
    assert(!motion_page(Data{data},3,0,1,1,out,copy));
}
