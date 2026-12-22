#pragma once
#include <algorithm>
#include <array>
#include <vector>
#include <unordered_set>
#include <cmath>
#include <utility>
#include <cstdint>
#include <limits>
namespace omni::external {
// Page by native influence ordinal. A point index need not equal its ordinal.
template<class Tag>
bool sparse_weights(Tag* tag,int joint,int points,int total,int offset,int count,std::vector<double>& out){
    if(total<0||total>points||offset<0||offset>total||count<1||count>2046)return false;
    const int size=(std::min)(count,total-offset);
    std::vector<double> page{double(total),double(offset),double(points)};
    std::unordered_set<std::int32_t> seen;
    for(int i=0;i<size;++i){
        std::int32_t point=-1;
        auto weight=decltype(tag->GetWeight(joint,0))(-1);
        tag->GetIndexWeight(joint,offset+i,point,weight);
        if(point<0||point>=points||!seen.insert(point).second||!std::isfinite(weight)||
           weight<0||weight>1||weight!=tag->GetWeight(joint,point))return false;
        page.push_back(point);page.push_back(weight);
    }
    if(tag->GetWeightCount(joint)!=total)return false;
    out.swap(page);return true;
}

struct WeightSnapshot {
    using MatrixValues=std::array<double,12>;
    using RestValues=std::array<double,49>;
    static constexpr int map_page_limit=524288;
    MatrixValues geometry{};
    std::vector<RestValues> rest;
    template<class Matrix>
    static MatrixValues matrix(const Matrix& m){
        return {m.off.x,m.off.y,m.off.z,m.sqmat.v1.x,m.sqmat.v1.y,m.sqmat.v1.z,
                m.sqmat.v2.x,m.sqmat.v2.y,m.sqmat.v2.z,m.sqmat.v3.x,m.sqmat.v3.y,m.sqmat.v3.z};
    }
    template<class Values>
    static bool finite(const Values& v){
        return std::all_of(v.begin(),v.end(),[](double x){return std::isfinite(x);});
    }
    template<class Values>
    static bool map_page(const Values& values,int offset,int count,std::vector<double>& result){
        if(values.empty()||values.size()>map_page_limit||offset<0||count<1||count>4094||offset>static_cast<int>(values.size()))return false;
        const int total=static_cast<int>(values.size());
        const int end=std::min(total,offset+count);
        result={double(total),double(offset)};
        for(int i=offset;i<end;++i){
            const auto value=static_cast<double>(values[i]);
            if(!std::isfinite(value)||value<0||value>1)return false;
            result.push_back(value);
        }
        return true;
    }
    template<class State>
    static bool rest_values(const State& s,RestValues& result){
        const std::array<MatrixValues,4> matrices={matrix(s.m_bMg),matrix(s.m_bMi),matrix(s.m_oMg),matrix(s.m_oMi)};
        for(std::size_t i=0;i<matrices.size();++i)
            std::copy(matrices[i].begin(),matrices[i].end(),result.begin()+12*i);
        result.back()=s.m_Len;
        return finite(result);
    }
    template<class Matrix>
    static void assign_matrix(Matrix& m,const double* p){
        auto assign=[](auto& v,const double* a){v.x=a[0];v.y=a[1];v.z=a[2];};
        assign(m.off,p);assign(m.sqmat.v1,p+3);assign(m.sqmat.v2,p+6);assign(m.sqmat.v3,p+9);
    }
    static bool matrix_valid(const double* p){
        for(int i=0;i<12;++i)if(!std::isfinite(p[i])||std::abs(p[i])>1e12)return false;
        const auto* a=p+3;const auto* b=p+6;const auto* c=p+9;
        const double denom=std::hypot(a[0],a[1],a[2])*std::hypot(b[0],b[1],b[2])*std::hypot(c[0],c[1],c[2]);
        const double det=a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]);
        return denom>0&&std::abs(det/denom)>1e-10;
    }
    static bool inverse_pair(const double* p,const double* q){
        if(!matrix_valid(p)||!matrix_valid(q))return false;
        for(int col=0;col<4;++col)for(int r=0;r<3;++r){
            double x=(col==0?p[r]:0);
            for(int k=0;k<3;++k)x+=p[3+3*k+r]*q[3*col+k];
            if(std::abs(x-(col==r+1?1.:0.))>1e-6)return false;
        }
        return true;
    }
    static bool rest_valid(const RestValues& r){
        return std::isfinite(r.back())&&r.back()>=0&&r.back()<=1e12&&
            inverse_pair(r.data(),r.data()+12)&&inverse_pair(r.data()+12,r.data())&&
            inverse_pair(r.data()+24,r.data()+36)&&inverse_pair(r.data()+36,r.data()+24);
    }
    template<class State>
    static void assign_rest(State& s,const RestValues& r){
        assign_matrix(s.m_bMg,r.data());assign_matrix(s.m_bMi,r.data()+12);
        assign_matrix(s.m_oMg,r.data()+24);assign_matrix(s.m_oMi,r.data()+36);s.m_Len=r.back();
    }
    // Binding may compute rest/bone data, but may not change weights,
    // identities, geometry or the independently observed joint object pose.
    bool bind_readback(const WeightSnapshot& actual,const std::vector<MatrixValues>& pose)const{
        if(points<=0||joints.empty()||actual.points!=points||actual.joints!=joints||
           actual.weights!=weights||actual.geometry!=geometry||pose.size()!=joints.size()||actual.rest.size()!=pose.size())return false;
        for(std::size_t j=0;j<pose.size();++j){
            if(!matrix_valid(pose[j].data())||!rest_valid(actual.rest[j]))return false;
            for(std::size_t k=0;k<12;++k)
                if(std::abs(actual.rest[j][24+k]-pose[j][k])>1e-7+1e-12*std::abs(pose[j][k]))return false;
        }
        return true;
    }
    bool patch_rest(int index,unsigned id,const std::vector<double>& data){
        if(index<0||static_cast<std::size_t>(index)>=joints.size()||joints[index]!=id||data.size()!=98||
           !std::equal(rest[index].begin(),rest[index].end(),data.begin()))return false;
        RestValues next;
        std::copy_n(data.begin()+49,49,next.begin());
        if(!rest_valid(next)||next==rest[index])return false;
        rest[index]=next;return true;
    }
    bool patch_geometry(const std::vector<double>& data){
        if(data.size()!=24||!std::equal(geometry.begin(),geometry.end(),data.begin())||
           !matrix_valid(data.data()+12)||std::equal(geometry.begin(),geometry.end(),data.begin()+12))return false;
        std::copy_n(data.begin()+12,12,geometry.begin());return true;
    }
    // All current scoped joint rows, in native joint order; weights are joint-major.
    // The caller authors the new maps; we only enforce the normalized invariant.
    template<class IDs>
    bool patch_maps(const IDs& ids,const std::vector<double>& data){
        if(points<=0||joints.empty()||ids.size()!=joints.size()||weights.empty()||
           weights.size()>2048||data.size()!=2*weights.size()||
           !std::equal(joints.begin(),joints.end(),ids.begin(),[](unsigned a,auto b){return a==static_cast<unsigned>(b);})||
           !std::equal(weights.begin(),weights.end(),data.begin()))return false;
        std::vector<float> next;next.reserve(weights.size());
        for(auto i=data.begin()+weights.size();i!=data.end();++i){
            if(!std::isfinite(*i)||*i<0||*i>1)return false;
            next.push_back(static_cast<float>(*i));
        }
        if(next==weights)return false;
        for(int p=0;p<points;++p){
            double total=0;
            for(std::size_t j=0;j<joints.size();++j)total+=next[j*points+p];
            if(total!=0&&std::abs(total-1.)>1e-6)return false;
        }
        weights=std::move(next);return true;
    }
    int points=0;
    std::vector<unsigned> joints;
    std::vector<float> weights;
    bool operator==(const WeightSnapshot&)const=default;
    // CA weights use UInt16 bins in the native character backend. Only the
    // authored bulk-map readback admits one bin plus Float32 projection error.
    // Exact equality remains the default for priors, untouched state and saves.
    static constexpr double map_quantum=1.0/65535.0;
    static constexpr double map_tolerance=map_quantum+std::numeric_limits<float>::epsilon();
    static bool map_value_matches(double authored,double observed){
        return std::isfinite(authored)&&std::isfinite(observed)&&authored>=0&&authored<=1&&observed>=0&&observed<=1&&
            std::abs(authored-observed)<=map_tolerance;
    }
    bool same_map_metadata(const WeightSnapshot& actual)const{
        return points>0&&!joints.empty()&&weights.size()==static_cast<std::size_t>(points)*joints.size()&&
            points==actual.points&&joints==actual.joints&&geometry==actual.geometry&&rest==actual.rest&&
            weights.size()==actual.weights.size();
    }
    bool map_readback(const WeightSnapshot& actual)const{
        if(!same_map_metadata(actual))return false;
        for(std::size_t i=0;i<weights.size();++i)if(!map_value_matches(weights[i],actual.weights[i]))return false;
        return true;
    }
    template<class Tag,class Doc,class Resolve>
    bool collect(Tag* tag,Doc* doc,int count,std::size_t& budget,Resolve resolve){
        const int n=tag->GetJointCount();
        if(n<0||n>1024||count<0||13ull+n*(50ull+count)>budget)return false;
        budget-=13ull+n*(50ull+count);
        points=count;joints.clear();weights.clear();rest.clear();
        geometry=matrix(tag->GetGeomMg());
        if(!finite(geometry))return false;
        for(int i=0;i<n;++i){
            auto* joint=tag->GetJoint(i,doc);
            if(!joint)return false;
            const auto id=resolve(joint);
            if(!id||std::find(joints.begin(),joints.end(),id)!=joints.end())return false;
            joints.push_back(id);
            rest.emplace_back();
            if(!rest_values(tag->GetJointRestState(i),rest.back()))return false;
            for(int j=0;j<points;++j){
                const auto w=tag->GetWeight(i,j);
                if(!std::isfinite(w)||w<0||w>1)return false;
                weights.push_back(static_cast<float>(w));
            }
        }
        return true;
    }
    // Desktop watcher compares copied values only. collect() has already
    // charged one point count, 12 geometry values and 50+points per joint.
    void watch_values(std::vector<double>& values)const{
        values.assign(1,double(points));
        values.insert(values.end(),geometry.begin(),geometry.end());
        for(std::size_t i=0;i<joints.size();++i){
            values.push_back(joints[i]);
            values.insert(values.end(),rest[i].begin(),rest[i].end());
        }
        values.insert(values.end(),weights.begin(),weights.end());
    }
    bool preview_ready()const{
        if(points<=0||joints.empty()||rest.size()!=joints.size()||
           weights.size()!=joints.size()*static_cast<std::size_t>(points)||!matrix_valid(geometry.data()))return false;
        for(const auto& state:rest)if(!rest_valid(state))return false;
        bool weighted=false;
        for(int i=0;i<points;++i){
            double sum=0.;
            for(std::size_t j=0;j<joints.size();++j){
                const auto w=weights[j*points+i];
                if(!std::isfinite(w)||w<0||w>1)return false;
                sum+=w;
            }
            if(sum==0)continue;
            if(std::abs(sum-1.)>4e-5)return false;
            weighted=true;
        }
        return weighted;
    }
    bool change_joint(unsigned id,bool add){
        const auto it=std::find(joints.begin(),joints.end(),id);
        if(!id||add!=(it==joints.end()))return false;
        if(add){
            if(joints.size()>=1024||13+(joints.size()+1)*(50ull+points)>2097152)return false;
            joints.push_back(id);rest.emplace_back();weights.resize(weights.size()+points);return true;
        }
        const auto begin=weights.begin()+(it-joints.begin())*points;
        if(std::any_of(begin,begin+points,[](float w){return w!=0;}))return false;
        weights.erase(begin,begin+points);rest.erase(rest.begin()+(it-joints.begin()));joints.erase(it);return true;
    }
    bool accept_added_rest(const WeightSnapshot& observed,unsigned id){
        if(joints.empty()||joints.back()!=id||observed.joints!=joints||
           rest.size()!=joints.size()||observed.rest.size()!=rest.size()||!finite(observed.rest.back()))return false;
        rest.back()=observed.rest.back();
        return true;
    }
    bool patch(int joint,int point,double prior,double value){
        if(joint<0||static_cast<std::size_t>(joint)>=joints.size()||point<0||point>=points||
           !std::isfinite(value)||value<0||value>1)return false;
        auto& w=weights[joint*points+point];
        if(w!=prior||w==static_cast<float>(value))return false;
        w=static_cast<float>(value);return true;
    }
};

// A full weight map snapshot is intentionally larger than one OB03 bulk
// buffer. Keep all map pages inert until every page of every joint has been
// supplied and its observed prior value has been checked. This is a staging
// codec, not a partial authoring API: an incomplete upload cannot alter a tag.
struct WeightMapUpload {
    enum class State { rejected, pending, complete };
    static constexpr std::size_t page_limit=2048;
    static constexpr std::size_t snapshot_limit=2097152;
private:
    std::uint32_t tag_id=0;
    int point_count=0;
    std::vector<unsigned> joint_ids;
    std::vector<double> before_values;
    std::vector<double> after_values;
    bool normalize=false;
    std::vector<unsigned char> received;
    std::size_t received_count=0;
    static bool finite_weight(double value){return std::isfinite(value)&&value>=0&&value<=1;}
    bool complete()const{return !received.empty()&&received_count==received.size();}
public:
    bool pending()const{return tag_id!=0;}
    // Only a page that cannot complete an upload may bypass desktop Undo.
    // accept() still validates every header, identity, range and prior.
    bool staging_only(const std::vector<std::int32_t>& header,std::size_t values)const{
        if(header.size()<4||header.size()>1027||!values||values%2)return false;
        const auto rows=header.size()-3;
        const auto points=header[rows];
        if(points<=0||points>WeightSnapshot::map_page_limit)return false;
        return received_count+values/2<rows*static_cast<std::size_t>(points);
    }
    void reset(){normalize=false;tag_id=0;point_count=0;joint_ids.clear();before_values.clear();after_values.clear();received.clear();received_count=0;}
    State accept(std::uint32_t receiver,const std::vector<std::int32_t>& header,const std::vector<double>& values,bool proportional=false){
        if(!receiver||header.size()<4||values.empty()||values.size()%2){reset();return State::rejected;}
        const auto rows=header.size()-3;
        const auto total=header[rows],joint=header[rows+1],offset=header[rows+2];
        const auto page=values.size()/2;
        if(rows==0||rows>1024||total<1||total>WeightSnapshot::map_page_limit||joint<0||joint>=static_cast<int>(rows)||
           offset<0||page>page_limit||offset>total||page>static_cast<std::size_t>(total-offset)||
           13ull+rows*(50ull+static_cast<std::size_t>(total))>snapshot_limit){reset();return State::rejected;}
        std::vector<unsigned> ids;ids.reserve(rows);
        for(std::size_t i=0;i<rows;++i){
            if(header[i]<=0||header[i]>9999||std::find(ids.begin(),ids.end(),static_cast<unsigned>(header[i]))!=ids.end()){
                reset();return State::rejected;
            }
            ids.push_back(static_cast<unsigned>(header[i]));
        }
        if(!pending()){
            normalize=proportional;tag_id=receiver;point_count=total;joint_ids=std::move(ids);
            const auto size=joint_ids.size()*static_cast<std::size_t>(point_count);
            before_values.assign(size,0.f);after_values.assign(size,0.f);received.assign(size,0);
        }else if(normalize!=proportional||tag_id!=receiver||point_count!=total||joint_ids!=ids){reset();return State::rejected;}
        std::vector<double> before(page);
        std::vector<double> after(page);
        for(std::size_t i=0;i<page;++i){
            if(!finite_weight(values[i])||!finite_weight(values[page+i])){reset();return State::rejected;}
            before[i]=values[i];after[i]=values[page+i];
        }
        const auto begin=static_cast<std::size_t>(joint)*point_count+offset;
        for(std::size_t i=0;i<page;++i)if(received[begin+i]){reset();return State::rejected;}
        for(std::size_t i=0;i<page;++i){
            before_values[begin+i]=before[i];after_values[begin+i]=after[i];received[begin+i]=1;
        }
        received_count+=page;
        return complete()?State::complete:State::pending;
    }
    bool apply(WeightSnapshot& snapshot)const{
        if(!complete()||snapshot.points!=point_count||snapshot.joints!=joint_ids||snapshot.weights.size()!=before_values.size())return false;
        if(!std::equal(snapshot.weights.begin(),snapshot.weights.end(),before_values.begin()))return false;
        // Normalize only complete columns, in double precision. Preserve
        // unweighted points and the legacy Float32 sum check in strict mode.
        std::vector<float> projected(after_values.size());
        for(int point=0;point<point_count;++point){
            double total=0;
            for(std::size_t i=point;i<after_values.size();i+=point_count)
                total+=normalize?after_values[i]:static_cast<float>(after_values[i]);
            if(!normalize&&total!=0&&std::abs(total-1.)>1e-6)return false;
            const double divisor=normalize&&total>0?total:1.;
            for(std::size_t i=point;i<after_values.size();i+=point_count)
                projected[i]=static_cast<float>(after_values[i]/divisor);
        }
        if(snapshot.weights==projected)return false;
        snapshot.weights.swap(projected);return true;
    }
};
}
