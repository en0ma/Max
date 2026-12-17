#include "omni_native_call.h"
#include <cassert>
enum {DA_LONG,DA_LLONG,DA_REAL,DA_VECTOR,DA_TIME};
struct GeData {
    int type;
    int GetType()const{return type;}
    int GetInt32()const{return -17;}
    long long GetInt64()const{return -4294967295LL;}
    double GetFloat()const{return 1.;}
    struct Vec {double x,y,z;};
    Vec GetVector()const{return {1.,2.,3.};}
    struct Time {
        double GetNumerator()const{return 2.;}
        double GetDenominator()const{return 3.;}
    };
    Time GetTime()const{return {};}
};
#include "omni_cycle_payload.h"
int main(){
    using omni::external::description_selector::cycle_payload;
    std::vector<int> out;
    for(int kind:std::vector<int>{DA_LONG,DA_LLONG,DA_REAL,DA_VECTOR,DA_TIME,999})cycle_payload({kind},out);
    assert(out==std::vector<int>({1,-17,2,-1,1,3,0x3ff00000,0,4,0x3ff00000,0,0x40000000,0,
        0x40080000,0,5,0x40000000,0,0x40080000,0,0}));
}
