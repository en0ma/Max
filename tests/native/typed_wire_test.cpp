#include "omni_typed_wire.h"
#include <cassert>
using namespace omni;
using namespace omni::typed_wire;
int main() {
    std::array<std::uint8_t,46> bytes{};
    put(bytes,0,0x3330424f,4);put(bytes,4,7,4);bytes[8]=0xab;put(bytes,24,42,4);
    bytes[28]=2;bytes[32]=1;put(bytes,33,std::bit_cast<std::uint32_t>(std::int32_t(-5)),4);
    bytes[37]=2;put(bytes,38,std::bit_cast<std::uint64_t>(1.25),8);
    Request request;
    assert(decode(bytes,request));
    assert(request.identity()=="ob:ab000000000000000000000000000000");
    assert(request.sequence==7 && request.receiver==42 && request.count==2);
    assert(std::get<std::int32_t>(request.arguments[0])==-5 && std::get<double>(request.arguments[1])==1.25);
    Response response;
    int calls=0;
    auto owner=[&](const Request& r,native_call::Result& result) {
        ++calls;
        if(r.receiver!=42)return native_call::Status::invalid_receiver;
        result=std::array<double,3>{1,2,3};return native_call::Status::ok;
    };
    assert(exchange(bytes,owner,response));
    assert(calls==1 && response.size==56 && response.bytes[29]==3);
    assert(u32(response.bytes,0)==0x3330524f && f64(response.bytes,48)==3);
    bytes[30]=1;
    assert(!exchange(bytes,owner,response) && calls==1 && response.size==0);
    bytes[30]=0;
    assert(!decode(std::span<const std::uint8_t>(bytes.data(),45),request));
    put(bytes,38,std::bit_cast<std::uint64_t>(std::numeric_limits<double>::infinity()),8);
    assert(!decode(bytes,request));
    put(bytes,38,std::bit_cast<std::uint64_t>(1.25),8);put(bytes,24,43,4);
    assert(exchange(bytes,owner,response) && response.size==32 && response.bytes[28]==2 && !response.bytes[29]);
}
