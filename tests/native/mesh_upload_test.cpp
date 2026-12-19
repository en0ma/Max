#include "omni_mesh_upload.h"
#include <cassert>
using namespace omni;
using namespace omni::external::modeling;
using namespace omni::native_call;

static typed_wire::Request frame(int seq,int points,int faces,int po,int fo){
    typed_wire::Request r;
    r.receiver=5;r.count=6;r.sequence=seq;r.id[0]='a';
    r.arguments[0]=points;r.arguments[1]=faces;
    RealBuffer xyz;
    for(int i=po;i<std::min(po+1365,points);++i)
        xyz.values.insert(xyz.values.end(),{static_cast<double>(i),0.,0.});
    IndexBuffer ids;
    for(int i=fo;i<std::min(fo+1024,faces);++i)
        ids.values.insert(ids.values.end(),{0,1,points-1,points-1});
    r.arguments[2]=xyz;r.arguments[3]=ids;r.arguments[4]=po;r.arguments[5]=fo;
    return r;
}

int main(){
    constexpr std::size_t budget=2097152;
    MeshData output;
    MeshUpload upload;
    auto first=frame(1,1400,1100,0,0),last=frame(2,1400,1100,1365,1024);
    for(int i=0;i<9;++i){
        assert(upload.accept(first,budget,output)==Upload::pending);
        assert(upload.pending()&&output.points==0);
        auto bad=last;
        switch(i){
            case 0:bad.id[0]='b';break;
            case 1:bad.receiver++;break;
            case 2:bad.sequence++;break;
            case 3:bad.arguments[4]=1364;break;
            case 4:bad.arguments[0]=1401;break;
            case 5:std::get<RealBuffer>(bad.arguments[2]).values.back()=INFINITY;break;
            case 6:std::get<IndexBuffer>(bad.arguments[3]).values.back()=1400;break;
            case 7:std::get<IndexBuffer>(bad.arguments[3]).values[1]=0;break;
            case 8:bad=first;break;
        }
        assert(upload.accept(bad,budget,output)==Upload::rejected);
        assert(!upload.pending()&&output.points==0);
        assert(upload.accept(last,budget,output)==Upload::rejected);
    }
    assert(upload.accept(first,1000,output)==Upload::rejected);
    auto small=frame(1,3,1,0,0);small.count=4;
    assert(upload.accept(small,budget,output)==Upload::complete);
    for(auto sizes:{std::pair{1400,1100},std::pair{66000,2},std::pair{3,66000}}){
        auto [p,f]=sizes;
        for(int i=0;;++i){
            auto chunk=frame(i+1,p,f,std::min(i*1365,p),std::min(i*1024,f));
            const auto state=upload.accept(chunk,budget,output);
            if(state==Upload::complete)break;
            assert(state==Upload::pending);
        }
        assert(!upload.pending()&&output.points==p&&output.polygons==f);
        assert(output.coordinates.size()==3ull*p&&output.indices.size()==4ull*f);
        assert(output.coordinates[3*(p-1)]==p-1&&output.indices.back()==p-1);
    }
}
