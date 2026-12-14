#include "omni_parameter_write.h"
#include <cassert>
#include <iostream>
#include <limits>
using namespace omni;
struct Fake {
    Value value=integer_value(5,false), old{};
    bool read_ok=true, begin_ok=true, write_ok=true, finish_ok=true, undo_ok=true, clamp=false;
    int begins=0,writes=0,undos=0;
    bool read(Value& v) { v=value; return read_ok; }
    bool begin() { ++begins; old=value; return begin_ok; }
    bool write(const Value& v) { ++writes; value=clamp?integer_value(7,false):v; return write_ok; }
    bool finish() { return finish_ok; }
    bool undo() { ++undos; if(undo_ok) value=old; return undo_ok; }
};
int main() {
    const auto five=integer_value(5,false), ten=integer_value(10,false);
    { Fake p; assert(guarded_write(p,five,ten)==WriteStatus::applied); assert(same_value(p.value,ten)); }
    { Fake p; assert(guarded_write(p,ten,five)==WriteStatus::stale_value && p.writes==0); }
    { Fake p; assert(guarded_write(p,five,five)==WriteStatus::unchanged && p.begins==0); }
    { Fake p; p.begin_ok=false; assert(guarded_write(p,five,ten)==WriteStatus::prepare_failed && p.writes==0); }
    { Fake p; p.clamp=true; assert(guarded_write(p,five,ten)==WriteStatus::restored && same_value(p.value,five)); }
    { Fake p; p.write_ok=false; assert(guarded_write(p,five,ten)==WriteStatus::restored && p.undos==1); }
    { Fake p; p.clamp=true; p.undo_ok=false; assert(guarded_write(p,five,ten)==WriteStatus::state_uncertain); }
    { Fake p; p.finish_ok=false; assert(guarded_write(p,five,ten)==WriteStatus::state_uncertain && p.undos==0); }
    { Fake p; assert(guarded_write(p,five,integer_value(INT64_MAX,false))==WriteStatus::invalid_value && p.writes==0); }
    { Fake p; p.read_ok=false; assert(guarded_write(p,five,ten)==WriteStatus::read_failed && p.writes==0); }
    { Fake p; assert(guarded_write(p,five,numeric_value(std::numeric_limits<double>::infinity()))==WriteStatus::invalid_value); }
    std::cout<<"Guarded parameter write fixture passed: 11 scenarios, no host execution\n";
}
