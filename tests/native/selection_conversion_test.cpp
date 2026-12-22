#include "omni_selection_conversion.h"
#include <cassert>
int main(){
    using omni::external::modeling::converted_selection;
    struct Face {int a,b,c,d;} faces[]={{0,1,2,2},{1,3,4,2}};
    std::vector<int> out;
    using namespace omni::external::modeling;
    assert(point_ring(faces,2,5,{1},out)&&out==std::vector<int>({0,1,2,3}));
    assert(!point_ring(faces,2,4,{1},out));
    struct V{double x,y,z;} points[]={{-2,1,0},{2,1,0},{2,1.01,0}};
    assert(reflected_points(points,3,{0},0,.001,out)&&out==std::vector<int>({1}));
    assert(!reflected_points(points,3,{0},0,.02,out));
    assert(!reflected_points(points,3,{0},1,.001,out));
    assert(converted_selection(faces,2,5,true,{1},out)&&out==std::vector<int>({1,2,3,4}));
    assert(converted_selection(faces,2,5,false,{2,0,1},out)&&out==std::vector<int>({0}));
    assert(converted_selection(faces,2,5,false,{1,2},out)&&out.empty());
    assert(!converted_selection(faces,2,5,true,{2},out));
    assert(!converted_selection(faces,2,4,false,{1},out));
}
