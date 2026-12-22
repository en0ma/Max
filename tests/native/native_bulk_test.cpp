#include "omni_typed_mailbox.h"
#include <cassert>
#include <limits>
int main(){
    using namespace omni::native_call;
    using namespace omni::typed_wire;
    std::vector<std::uint8_t> raw(header_size+5+8*bulk_limit);
    put(raw,0,0x3330424f,4);put(raw,4,1,4);put(raw,24,2,4);raw[28]=1;
    raw[32]=14;put(raw,33,bulk_limit,4);
    for(std::size_t i=0;i<bulk_limit;++i)put(raw,37+8*i,std::bit_cast<std::uint64_t>(double(i)),8);
    Request request;assert(decode(raw,request));
    assert(std::get<RealBuffer>(request.arguments[0]).values.back()==bulk_limit-1);
    Response response;
    assert(owner_exchange(raw,[](const Request& r,Result& result){
        result=std::get<RealBuffer>(r.arguments[0]);return Status::ok;
    },response));
    assert(response.size==header_size+4+8*bulk_limit);
    assert(valid_result_payload(std::span<const std::uint8_t>(response.bytes.data(),response.size)));
    put(raw,37,std::bit_cast<std::uint64_t>(std::numeric_limits<double>::infinity()),8);
    assert(!decode(raw,request));
    put(raw,37,0,8);raw.pop_back();assert(!decode(raw,request));
    raw.resize(header_size+5+12);raw[32]=15;put(raw,33,3,4);
    put(raw,37,0x80000000u,4);put(raw,41,0,4);put(raw,45,0x7fffffffu,4);
    assert(decode(raw,request));const auto& indices=std::get<IndexBuffer>(request.arguments[0]).values;
    assert(indices[0]==INT32_MIN&&indices[2]==INT32_MAX);
    assert(owner_exchange(raw,[](const Request& r,Result& result){
        result=std::get<IndexBuffer>(r.arguments[0]);return Status::ok;
    },response));
    assert(response.bytes[29]==15&&valid_result_payload(std::span<const std::uint8_t>(response.bytes.data(),response.size)));
    put(raw,33,bulk_limit+1,4);assert(!decode(raw,request));
}
