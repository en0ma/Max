#include <cassert>
#include <cstdint>
#include <vector>
#include <limits>
using Int32=std::int32_t;
struct BaseTime {
    double n=0;
    double d=1;
    double GetNumerator()const{return n;}
    double GetDenominator()const{return d;}
    double Get()const{return n/d;}
    bool operator<(const BaseTime& other)const{return Get()<other.Get();}
    bool operator==(const BaseTime& x)const{return n==x.n&&d==x.d;}
};
enum class CCURVE {CURVE};
constexpr Int32 CTRACK_CATEGORY_VALUE=1;
constexpr Int32 CTRACK_CATEGORY_DATA=2;
constexpr Int32 CTRACK_CATEGORY_PLUGIN=3;
struct CKey {
    BaseTime time{1,24};
    BaseTime left{-1,48};
    BaseTime right{1,48};
    double value=3;
    double GetValue()const{return value;}
    double GetValueLeft()const{return -1;}
    double GetValueRight()const{return 1;}
    BaseTime GetTime()const{return time;}
    BaseTime GetTimeLeft()const{return left;}
    BaseTime GetTimeRight()const{return right;}
    Int32 GetInterpolation()const{return 2;}
};
struct CCurve {
    std::vector<CKey> keys;
    Int32 GetKeyCount()const{return static_cast<Int32>(keys.size());}
    const CKey* GetKey(Int32 i)const{return &keys.at(i);}
};
struct CTrack {
    Int32 category=CTRACK_CATEGORY_VALUE;
    const CCurve* curve=nullptr;
    Int32 GetTrackCategory()const{return category;}
    Int32 GetBefore()const{return 0;}
    Int32 GetAfter()const{return 1;}
    Int32 GetEvaluationMode()const{return 0;}
    const CCurve* GetCurve(CCURVE)const{return curve;}
};
enum class CINTERPOLATION { SPLINE, LINEAR, STEP, DUMMY };
#include "omni_curve_values.h"
struct Sink {
    std::vector<double> values;
    bool add(double v){values.push_back(v);return true;}
};
int main(){
    using namespace omni::curve_observation;
    CCurve curve;
    curve.keys.push_back(CKey{});
    CTrack track;
    track.curve=&curve;
    Track a,b;
    std::size_t budget=2;
    assert(collect(&track,a,budget)&&budget==1);
    assert(collect(&track,b,budget)&&budget==0&&a.equal(b));
    assert(!collect(&track,b,budget));
    budget=2;
    curve.keys[0].right={1,49};
    assert(collect(&track,b,budget)&&!a.equal(b));
    track.category=7;
    assert(!collect(&track,b,budget));
    track.category=CTRACK_CATEGORY_DATA;
    budget=2;
    assert(!collect(&track,b,budget));
    budget=2;
    assert(collect(&track,a,budget,[](const CKey*,std::vector<double>& out){out={1,65};return true;}));
    assert(collect(&track,b,budget,[](const CKey*,std::vector<double>& out){out={1,66};return true;}));
    assert(!a.equal(b));
    track.curve=nullptr;
    assert(collect(&track,b,budget)&&!b.curve_present);
    Sink first,second;
    assert(append_time(BaseTime{9007199254740991.0,1},first));
    assert(append_time(BaseTime{9007199254740990.0,1},second));
    assert(first.values.size()==4&&second.values.size()==4);
    bool different=false;
    for(std::size_t i=0;i<4;++i)
        if(std::abs(first.values[i]-second.values[i])>1e-7+1e-12*std::abs(first.values[i]))different=true;
    assert(different);
    assert(!append_time(BaseTime{1,0},first));
    assert(!append_time(BaseTime{1.5,1},first));
    track.category=CTRACK_CATEGORY_VALUE;
    track.curve=&curve;
    assert(numeric_snapshot(&track,a));
    omni::native_call::RealBuffer values;
    assert(page(a,0,1,values)&&values.values.size()==16);
    assert(values.values[6]==1&&values.values[7]==24&&values.values[9]==2);
    assert(!page(a,2,1,values)&&!page(a,0,257,values));
    using namespace omni::native_call;
    omni::typed_wire::Request request;
    request.count=6;
    request.arguments={TimeValue{1,48},2.,TextValue{"SPLINE"},TimeValue{-1,96},TimeValue{1,96},RealBuffer{{-1.,1.}}};
    Insertion edit;
    assert(edit.parse(request,24));
    b=a;
    Key added;
    added.time=edit.time;added.value=2;
    added.left=edit.left;added.right=edit.right;added.left_value=-1;added.right_value=1;
    b.keys.insert(b.keys.begin(),added);
    assert(edit.verified(a,b));
    b.keys[1].right_value+=0.5;
    assert(!edit.verified(a,b));
    b.keys[1]=a.keys.front();
    b.keys[0].left_value+=0.5;
    assert(!edit.verified(a,b));
    request.arguments[2]=TextValue{"LINEAR"};
    assert(!edit.parse(request,24));
    request.count=3;
    assert(edit.parse(request,24));
    request.arguments[0]=TimeValue{1000001,24};
    assert(!edit.parse(request,24));
    request.arguments[0]=TimeValue{1,0};
    assert(!edit.parse(request,24));
    Replacement patch;
    assert(page(a,0,1,values));
    RealBuffer original;
    original.values.assign(values.values.begin()+6,values.values.end());
    auto desired=original;
    desired.values[2]=10;
    desired.values[3]=1;
    assert(!patch.prepare(a,desired,original));
    assert(patch.prepare(a,original,desired));
    b=a;
    b.keys[0]=patch.desired;
    RealBuffer receipt;
    assert(patch.verify(a,b,receipt)&&receipt.values.size()==20);
    assert(patch.prepare(b,desired,original)&&patch.verify(b,a,receipt));
    b.keys[0].left_value=99;
    assert(!patch.prepare(b,desired,original));
    desired.values[1]=0;
    assert(!patch.prepare(a,original,desired));
    a.keys.push_back(a.keys[0]);
    desired.values[1]=original.values[1];
    assert(!patch.prepare(a,original,desired));
    a.keys[1].time={3,24};
    assert(patch.prepare(a,original,desired));
    b=a;
    b.keys[0]=patch.desired;
    b.keys[1].value+=1;
    assert(!patch.verify(a,b,receipt));
    Int32 position;
    TimeValue destination{5,24};
    assert(patch.timeline(a,&destination,24,b,position)&&position==1);
    assert(b.keys[0].time==a.keys[1].time&&b.keys[1].value==a.keys[0].value);
    destination={3,24};
    assert(!patch.timeline(a,&destination,24,b,position));
    destination={-1000001,24};
    assert(!patch.timeline(a,&destination,24,b,position));
    assert(patch.timeline(a,nullptr,24,b,position)&&b.keys.size()==1);
    assert(b.keys.front().time==a.keys[1].time&&!patch.locate(b,original));
    a.category=CTRACK_CATEGORY_DATA;
    for(auto& k:a.keys){k.data_key=true;k.data={-3,4,5,6};}
    assert(page(a,0,1,values));
    original.values.assign(values.values.begin()+6,values.values.end());
    assert(original.values[3]==-3&&patch.locate(a,original));
    destination={7,24};
    assert(patch.timeline(a,&destination,24,b,position)&&position==1&&b.keys[1].data==a.keys[0].data);
    assert(patch.timeline(a,nullptr,24,b,position)&&b.keys.size()==1&&b.keys[0].equal(a.keys[1]));
    original.values[4]+=1;
    assert(!patch.locate(a,original));
    a.keys[0].data={-7,3,97,98,99};
    assert(page(a,0,1,values)&&values.values.size()==13);
    original.values.assign(values.values.begin()+6,values.values.end());
    assert(patch.locate(a,original));
    original.values.push_back(0);
    assert(!patch.locate(a,original));
    a.keys[0].data={-6,1,2,3,4,5,6,7,8,9,10,11,12};
    assert(page(a,0,1,values)&&values.values.size()==21);
    a.plugin=true;
    a.keys[0].data={-9,1361,0};
    a.keys[0].data.resize(4086,0.25);
    assert(page(a,0,1,values)&&values.values.size()==4094);
    original.values.assign(values.values.begin()+6,values.values.end());
    assert(patch.locate(a,original));
    original.values.back()=1;
    assert(!patch.locate(a,original));
    a.keys[0].data[1]=1362;
    a.keys[0].data.resize(4089,0.25);
    original.values.resize(4091,0.25);original.values[2]=1362;original.values[4087]=0.25;
    assert(patch.locate(a,original));
    original.values.back()=0.75;
    assert(!patch.locate(a,original));
    assert(!page(a,0,1,values));
}
