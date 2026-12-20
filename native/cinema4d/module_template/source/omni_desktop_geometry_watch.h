#pragma once
#include <cstddef>
#include <vector>
namespace omni::desktop {
// Exact snapshots catch manual point/selection/attribute edits even when the
// parent DATA dirty counter does not change. The native readers share one
// document-wide observation budget; they never retain borrowed array pointers.
class GeometryWatch {
    std::vector<double> expected;
public:
    template<class Read> bool capture(Read read,std::size_t& budget){
        expected.clear();
        if(!read(expected,budget)){expected.clear();return false;}
        return true;
    }
    template<class Read> bool unchanged(Read read,std::size_t& budget)const{
        std::vector<double> actual;
        return read(actual,budget)&&actual==expected;
    }
};
}
