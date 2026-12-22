#include "omni_typed_mailbox.h"
#include <cassert>
using namespace omni::typed_wire;
using namespace omni::native_call;
int main(){
    std::array<std::uint8_t,51> raw{};
    put(raw,0,0x3330424f,4);put(raw,4,1,4);put(raw,24,42,4);raw[28]=2;
    raw[32]=9;put(raw,33,0x8000000000000000ull,8);
    raw[41]=10;raw[42]=2;put(raw,43,0x80000001u,4);put(raw,47,0x80000002u,4);
    Request request;
    assert(decode(raw,request));
    assert(std::get<Int64Value>(request.arguments[0]).value==INT64_MIN);
    const auto array=std::get<ResourceArray>(request.arguments[1]);
    assert(array.count==2&&array.ids[1]==0x80000002u);
    Response response;
    assert(owner_exchange(raw,[&](const Request&,Result& out){out=array;return Status::ok;},response));
    assert(response.bytes[29]==10&&response.size==41);
    assert(owner_exchange(raw,[](const Request&,Result& out){out=Int64Value{INT64_MAX};return Status::ok;},response));
    assert(response.bytes[29]==9&&response.size==40);
    raw[42]=17;assert(!decode(raw,request));
    raw[42]=2;put(raw,43,0,4);assert(!decode(raw,request));
}
