#include "omni_typed_wire.h"
#include <cassert>
using Int32=std::int32_t;
constexpr Int32 Zmultipass=1,MULTIPASSOBJECT_TYPE=1000,DA_LONG=15;
namespace DESCFLAGS_GET {enum Value {NONE};}
struct DescLevel {Int32 id;explicit DescLevel(Int32 i):id(i){}};
struct DescID {Int32 id=0;void PushId(DescLevel v){id=v.id;}};
struct GeData {
    Int32 type=DA_LONG,value=37;
    Int32 GetType()const{return type;}
    Int32 GetInt32()const{return value;}
};
struct BaseList2D {
    Int32 type=Zmultipass,calls=0;
    bool readable=true,wrong_type=false;
    Int32 GetType()const{return type;}
    bool GetParameter(const DescID& id,GeData& out,DESCFLAGS_GET::Value flags){
        assert(id.id==MULTIPASSOBJECT_TYPE&&flags==DESCFLAGS_GET::NONE);
        ++calls;out.type=wrong_type?999:DA_LONG;return readable;
    }
};
namespace omni::external {using namespace native_call;}
#include "omni_multipass_parameter.h"
int main(){
    using namespace omni;
    using namespace native_call;
    typed_wire::Request request{};
    request.count=2;request.arguments[0]=TextValue{"MULTIPASSOBJECT_TYPE"};request.arguments[1]=Int32{0};
    BaseList2D pass;Result out;
    assert(external::multipass_parameter::read(&pass,true,request,out)==Status::ok);
    assert((std::get<std::array<std::int32_t,1>>(out)[0]==37&&pass.calls==1));
    assert(external::multipass_parameter::read(&pass,false,request,out)==Status::invalid_receiver);
    assert(external::multipass_parameter::read(nullptr,true,request,out)==Status::invalid_receiver);
    pass.type=99;
    assert(external::multipass_parameter::read(&pass,true,request,out)==Status::invalid_receiver);
    pass.type=Zmultipass;
    for(int invalid=0;invalid<4;++invalid){
        auto bad=request;
        if(invalid==0)bad.count=1;
        if(invalid==1)bad.arguments[0]=TextValue{"OTHER_HIDDEN_PROPERTY"};
        if(invalid==2)bad.arguments[1]=Int32{1};
        if(invalid==3)bad.arguments[1]=false;
        assert(external::multipass_parameter::read(&pass,true,bad,out)==Status::invalid_arguments);
    }
    assert(pass.calls==1);
    pass.readable=false;
    assert(external::multipass_parameter::read(&pass,true,request,out)==Status::failed);
    pass.readable=true;pass.wrong_type=true;
    assert(external::multipass_parameter::read(&pass,true,request,out)==Status::failed);
}
