#pragma once
#include <algorithm>
#include <cmath>
#include <vector>
namespace omni::external::modeling {
// Patch the same flattened layout used by Observation::observe_mesh.
// No allocation or topology resizing is permitted on an attached spline.
enum class TangentRule { none,length,direction,soft };
inline bool check_handles(const std::vector<double>& before,const std::vector<double>& after,TangentRule rule,int selected=-1){
    if(rule==TangentRule::none||before.size()!=after.size()||before.size()<5||
       !(before[0]>=3&&before[0]<=before.size()&&before[0]==std::floor(before[0]))||
       before[0]!=before[2]||(before[1]!=0&&before[1]!=1))return false;
    const auto count=static_cast<std::size_t>(before[0]);
    const auto start=5+3*count+2*static_cast<std::size_t>(before[1]);
    if(start+6*count!=after.size()||!std::equal(before.begin(),before.begin()+start,after.begin()))return false;
    if(selected<-1||selected>=static_cast<int>(count))return false;
    const bool closed=before[1]?before[start-1]!=0:before[4]!=0;
    for(std::size_t i=0;i<count;++i){
        auto left=after.data()+start+6*i;
        auto right=left+3;
        for(int j=0;j<6;++j)if(!std::isfinite(left[j])||std::abs(left[j])>1e12)return false;
        if(selected>=0&&i!=static_cast<std::size_t>(selected)){
            if(!std::equal(left,left+6,before.data()+start+6*i))return false;
            continue;
        }
        const auto a=std::hypot(left[0],left[1],left[2]),b=std::hypot(right[0],right[1],right[2]);
        if(rule==TangentRule::soft&&!closed&&(i==0||i+1==count)){
            if((i==0?b:a)==0)return false;
            continue;
        }
        if(a==0||b==0)return false;
        const auto dot=left[0]*right[0]+left[1]*right[1]+left[2]*right[2];
        if(rule==TangentRule::length){
            if(std::abs(a-b)>1e-7*std::max(a,b))return false;
        }else if(std::abs(dot/(a*b)+1.)>1e-7)return false;
    }
    return true;
}
// Validate a single open linear segment before and after the public Line Up command.
inline bool lineup_shape(const std::vector<double>& v){
    if(v.size()<14||!std::isfinite(v[0])||v[0]<3||v[0]>v.size()||
       v[0]!=std::floor(v[0])||(v[1]!=0&&v[1]!=1)||v[2]!=0||v[4]!=0)return false;
    const auto n=static_cast<std::size_t>(v[0]),tail=5+3*n;
    if(v.size()!=tail+2*static_cast<std::size_t>(v[1])||
       (v[1]&&(v[tail]!=v[0]||v[tail+1]!=0)))return false;
    for(auto x:v)if(!std::isfinite(x)||std::abs(x)>1e12)return false;
    const auto p=v.data()+5,q=p+3*(n-1);
    return std::hypot(q[0]-p[0],q[1]-p[1],q[2]-p[2])>1e-7;
}
inline bool check_lineup(const std::vector<double>& before,const std::vector<double>& after,int first=0,int last=-1){
    if(!lineup_shape(before)||!lineup_shape(after)||before.size()!=after.size()||
       !std::equal(before.begin(),before.begin()+5,after.begin()))return false;
    const auto n=static_cast<int>(before[0]);
    if(last==-1)last=n-1;
    if(first<0||last>=n||last-first<2)return false;
    const auto start=5+3*first,end=5+3*last;
    if(!std::equal(before.begin(),before.begin()+start+3,after.begin())||
       !std::equal(before.begin()+end,before.end(),after.begin()+end))return false;
    const auto p=before.data()+start,q=before.data()+end;
    const double length=std::hypot(q[0]-p[0],q[1]-p[1],q[2]-p[2]);
    if(length<=1e-7)return false;
    const double u[]={ (q[0]-p[0])/length,(q[1]-p[1])/length,(q[2]-p[2])/length };
    const double tolerance=1e-7*std::max(1.,length);
    double previous=0;
    for(int i=first+1;i<last;++i){
        const auto r=after.data()+5+3*i;
        const double d[]={r[0]-p[0],r[1]-p[1],r[2]-p[2]};
        const double t=d[0]*u[0]+d[1]*u[1]+d[2]*u[2];
        if(!(t>previous&&t<length)||
           std::hypot(d[0]-t*u[0],d[1]-t*u[1],d[2]-t*u[2])>tolerance)return false;
        previous=t;
    }
    return true;
}
enum class KnotOrder { reverse,up,down,hard };
inline bool remap_knots(std::vector<double>& values,KnotOrder order,std::size_t shift=1,int selected=-1){
    if(values.size()<5||!(values[0]>=2&&values[0]<=values.size()&&std::floor(values[0])==values[0])||
       (values[1]!=0&&values[1]!=1)||(values[2]!=0&&values[2]!=values[0]))return false;
    const auto count=static_cast<std::size_t>(values[0]);
    const auto handles=5+3*count+2*static_cast<std::size_t>(values[1]);
    const bool bezier=values[2]!=0;
    if(values.size()!=handles+(bezier?6*count:0)||(values[1]&&values[handles-2]!=values[0]))return false;
    if(order==KnotOrder::hard){
        if(!bezier)return false;
        if(selected<-1||selected>=static_cast<int>(count))return false;
        if(selected<0)std::fill(values.begin()+handles,values.end(),0.);
        else std::fill_n(values.begin()+handles+6*selected,6,0.);
        return true;
    }
    const auto before=values;
    for(std::size_t i=0;i<count;++i){
        const auto src=order==KnotOrder::reverse?count-1-i:order==KnotOrder::up?(i+shift)%count:(i+count-1)%count;
        for(std::size_t j=0;j<3;++j)values[5+3*i+j]=before[5+3*src+j];
        if(bezier)for(std::size_t j=0;j<6;++j)
            values[handles+6*i+j]=before[handles+6*src+(order==KnotOrder::reverse?(j+3)%6:j)];
    }
    return true;
}
// Linear segments can be compared independently of whether the SDK
// represents one open segment implicitly or with a segment record.
inline bool segment_edit(std::vector<double>& v,int split,bool join,double position){
    if(v.size()<11||v[2]!=0||v[4]!=0||v[0]<2||v[0]>1365||v[0]!=std::floor(v[0]))return false;
    const int n=static_cast<int>(v[0]),tail=5+3*n;
    if(join){
        if(v[1]!=2||v.size()!=static_cast<std::size_t>(tail+4)||split<2||n-split<2||
           v[tail]!=split||v[tail+1]||v[tail+2]!=n-split||v[tail+3])return false;
        v.resize(tail);v[1]=0;return true;
    }
    if(v[1]!=0||v.size()!=static_cast<std::size_t>(tail))return false;
    if(split){
        if(split<1||split>=n-1)return false;
        auto p=v.begin()+5+3*split;
        const std::vector<double> knot(p,p+3);
        v.insert(p,knot.begin(),knot.end());
        v.insert(v.end(),{double(split+1),0.,double(n-split),0.});v[1]=2;
    }else{
        if(!(position>0&&position<1))return false;
        const double t=position*(n-1);
        const int i=static_cast<int>(t);
        if(t==i)return false;
        const auto p=v.begin()+5+3*i;
        std::vector<double> knot;
        for(int j=0;j<3;++j)knot.push_back(p[j]+(t-i)*(p[3+j]-p[j]));
        v.insert(p+3,knot.begin(),knot.end());
    }
    ++v[0];return true;
}
struct SplinePatch {
    template<class T>
    static bool prepare(std::vector<double>& expected,bool segments,int offset,const std::vector<T>& values){
        if(expected.size()<5||offset<0||values.empty())return false;
        for(int i=0;i<3;++i)if(!(expected[i]>=0&&expected[i]<=expected.size()&&std::floor(expected[i])==expected[i]))return false;
        const std::size_t points=expected[0],count=expected[1],handles=expected[2];
        if(expected.size()!=5+3*points+2*count+6*handles)return false;
        const auto width=segments?2u:6u;
        if(values.size()%width||offset+values.size()/width>(segments?count:handles))return false;
        const auto start=5+3*points+(segments?0:2*count)+static_cast<std::size_t>(offset)*width;
        for(auto x:values)if(!std::isfinite(double(x))||std::abs(double(x))>1e7)return false;
        std::copy(values.begin(),values.end(),expected.begin()+start);
        if(!segments)return handles==points;
        std::size_t total=0;
        for(std::size_t i=5+3*points;i<expected.size()-6*handles;i+=2){
            const auto n=expected[i],closed=expected[i+1];
            if((closed!=0&&closed!=1)||n<2+closed||n>points||std::floor(n)!=n)return false;
            total+=static_cast<std::size_t>(n);
        }
        return total==points;
    }
};
}
