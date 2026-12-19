#pragma once
#include "omni_triangulation_verifier.h"
#include <cmath>
#include <map>

namespace omni::external::modeling {
// Compare observable positions and oriented faces, independent of point
// numbering, face order, and cyclic shifts of each face's first corner.
class Surface {
public:
    using Point=std::array<double,3>;
    using Face=std::array<Point,4>;
    std::vector<Point> points;
    std::vector<Face> faces;

    static Face canonical(Face f,unsigned n){
        Face best{};
        for(unsigned i=0;i<n;++i){
            Face next{};
            for(unsigned j=0;j<n;++j)next[j]=f[(i+j)%n];
            if(n==3)next[3]=next[2];
            if(!i||next<best)best=next;
        }
        return best;
    }
    void sort(){
        std::sort(points.begin(),points.end());
        std::sort(faces.begin(),faces.end());
    }
    // Input buffers come from validated Observation::observe_mesh snapshots.
    bool read(const std::vector<double>& data,const std::vector<std::int32_t>& removed={},
              bool point_mode=false,std::int32_t destination=-1){
        if(data.size()<2||data[0]<3||data[1]<1||data[0]>data.size()||data[1]>data.size())return false;
        const auto p=static_cast<std::size_t>(data[0]),f=static_cast<std::size_t>(data[1]);
        if(data.size()!=2+3*p+4*f||destination>=static_cast<std::int32_t>(p))return false;
        std::vector<bool> omit(point_mode?p:f,false);
        for(auto i:removed){
            if(i<0||static_cast<std::size_t>(i)>=omit.size()||omit[i]||i==destination)return false;
            omit[i]=true;
        }
        const auto point=[&](std::size_t i){return Point{data[2+3*i],data[3+3*i],data[4+3*i]};};
        for(std::size_t i=0;i<p;++i)if(!point_mode||!omit[i])points.push_back(point(i));
        for(std::size_t i=0;i<f;++i){
            if(!point_mode&&omit[i])continue;
            const auto start=2+3*p+4*i;
            const unsigned n=data[start+2]==data[start+3]?3:4;
            Face row{};unsigned count=0;
            std::array<std::int32_t,4> ids{};
            for(unsigned j=0;j<n;++j){
                const auto v=data[start+j];
                if(v<0||v>=p||std::floor(v)!=v)return false;
                auto id=static_cast<std::int32_t>(v);
                if(point_mode&&omit[id]){
                    if(destination<0){count=0;break;}
                    id=destination;
                }
                if(count&&ids[count-1]==id)continue;
                ids[count]=id;row[count++]=point(id);
            }
            if(count&&ids[0]==ids[count-1])--count;
            if(count<3)continue;
            for(unsigned k=0;k<count;++k)for(unsigned j=0;j<k;++j)if(ids[j]==ids[k])return false;
            faces.push_back(canonical(row,count));
        }
        sort();
        return !faces.empty();
    }
    bool exact(const Surface& other)const{return points==other.points&&faces==other.faces;}
    bool reflected(const Surface& live,const Point& origin,const Point& normal,bool duplicate)const{
        auto reflect=[&](Point p){
            double distance=0;
            for(unsigned i=0;i<3;++i)distance+=(p[i]-origin[i])*normal[i];
            for(unsigned i=0;i<3;++i)p[i]-=2*distance*normal[i];
            return p;
        };
        Surface expected;
        if(duplicate)expected=*this;
        for(auto p:points)expected.points.push_back(reflect(p));
        for(auto f:faces){
            const unsigned n=f[2]==f[3]?3:4;
            for(auto& p:f)p=reflect(p);
            std::reverse(f.begin(),f.begin()+n);
            expected.faces.push_back(canonical(f,n));
        }
        expected.sort();
        if(expected.points.size()!=live.points.size()||expected.faces.size()!=live.faces.size())return false;
        auto close=[](Point a,Point b){
            for(unsigned i=0;i<3;++i)if(!(std::abs(a[i]-b[i])<=1e-7+1e-12*std::abs(a[i])))return false;
            return true;
        };
        for(std::size_t i=0;i<live.points.size();++i)if(!close(expected.points[i],live.points[i]))return false;
        for(std::size_t i=0;i<live.faces.size();++i)
            for(unsigned j=0;j<4;++j)if(!close(expected.faces[i][j],live.faces[i][j]))return false;
        return true;
    }
};

// Walk the observed side strips from one boundary to the other. Each
// boundary edge consumes a unique quad, each new ring is a bijection.
inline bool bridge_strips(std::vector<std::int32_t> ring,const std::vector<std::int32_t>& end,
                          const std::vector<triangulation::Face>& sides,std::int32_t original,int subdivisions){
    using Id=std::int32_t;
    using Edge=std::array<Id,2>;
    const auto n=ring.size();
    if(n<3||n!=end.size()||subdivisions<0||subdivisions>16||sides.size()!=n*(subdivisions+1))return false;
    auto key=[](Id a,Id b){return Edge{std::min(a,b),std::max(a,b)};};
    std::vector<bool> used(sides.size()),added(n*subdivisions);
    std::map<Edge,std::vector<std::size_t>> by_edge;
    for(std::size_t i=0;i<sides.size();++i){
        const auto& f=sides[i];
        for(unsigned j=0;j<4;++j){
            for(unsigned k=0;k<j;++k)if(f[j]==f[k])return false;
            by_edge[key(f[j],f[(j+1)%4])].push_back(i);
        }
    }
    for(int step=0;step<=subdivisions;++step){
        std::vector<Id> next(n,-1);
        for(std::size_t i=0;i<n;++i){
            const auto j=(i+1)%n;
            const auto edge=key(ring[i],ring[j]);
            unsigned matches=0;
            for(auto id:by_edge[edge]){
                if(used[id])continue;
                ++matches;used[id]=true;
                const auto& face=sides[id];
                for(unsigned k=0;k<4;++k)if(key(face[k],face[(k+1)%4])==edge){
                    const auto a=face[k]==ring[i]?i:j,b=a==i?j:i;
                    const auto u=face[(k+3)%4],v=face[(k+2)%4];
                    if((next[a]!=-1&&next[a]!=u)||(next[b]!=-1&&next[b]!=v))return false;
                    next[a]=u;next[b]=v;
                }
            }
            if(matches!=1)return false;
        }
        if(step<subdivisions)for(auto p:next){
            if(p<original||static_cast<std::size_t>(p-original)>=added.size()||added[p-original])return false;
            added[p-original]=true;
        }
        ring=std::move(next);
    }
    for(std::size_t start=0;start<n;++start)for(auto delta:{std::size_t(1),n-1}){
        bool same=true;
        for(std::size_t i=0;i<n;++i)if(ring[i]!=end[(start+i*delta)%n])same=false;
        if(same)return true;
    }
    return false;
}
}
