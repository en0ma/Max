#include "omni_pla_upload.h"
#include <cassert>
using namespace omni;
using namespace omni::native_call;
using external::PlaUpload;
int main(){
    using State=PlaUpload::State;
    typed_wire::Request first;
    first.count=4;first.sequence=1;first.receiver=3;
    RealBuffer page{{1,24,2000,-9,0}};
    page.values.resize(4096,5);
    first.arguments[0]=page;
    first.arguments[1]=TimeValue{2,24};
    first.arguments[2]=6005;
    first.arguments[3]=0;
    auto last=first;
    last.arguments[0]=RealBuffer{std::vector<double>(1909,2)};
    last.arguments[3]=4096;
    last.sequence=2;
    PlaUpload upload;
    RealBuffer out;
    assert(upload.accept(last,true,out)==State::rejected);
    for(int i=0;i<5;++i){
        auto bad=last;
        if(i==0)bad.receiver++;
        if(i==1)bad.sequence++;
        if(i==2)bad.arguments[3]=4095;
        if(i==3)bad.arguments[1]=TimeValue{3,24};
        if(i==4)bad.arguments[2]=6004;
        assert(upload.accept(first,true,out)==State::pending);
        assert(upload.accept(bad,true,out)==State::rejected&&!upload.pending()&&out.values.empty());
    }
    assert(upload.accept(first,true,out)==State::pending);
    assert(upload.accept(last,true,out)==State::complete&&!upload.pending());
    assert(out.values.size()==6005&&out.values[4095]==5&&out.values[4096]==2);
    for(auto* request:{&first,&last}){
        request->count=3;
        request->arguments[1]=request->arguments[2];
        request->arguments[2]=request->arguments[3];
    }
    assert(upload.accept(first,false,out)==State::pending);
    assert(upload.accept(last,false,out)==State::complete);
    first.arguments[1]=300005;
    std::get<RealBuffer>(first.arguments[0]).values[2]=100000;
    assert(upload.accept(first,false,out)==State::pending);
    for(int i=4096;i<300005;i+=4096){
        first.arguments[0]=RealBuffer{std::vector<double>(std::min(4096,300005-i),1.)};
        first.arguments[2]=i;++first.sequence;
        assert(upload.accept(first,false,out)==(i+4096>=300005?State::complete:State::pending));
    }
    assert(out.values.size()==300005);
}
