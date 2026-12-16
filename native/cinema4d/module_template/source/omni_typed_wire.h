#pragma once
#include "omni_native_call.h"
#include <bit>
#include <limits>
namespace omni::typed_wire {
// Bounded OB03 typed invocation envelope. Addresses use a complete Genome ID and
// an owner-scoped integer, never a native pointer. This codec grants no authority.
constexpr std::size_t header_size=32,max_args=6,small_request=header_size+max_args*25,small_response=header_size+96;
constexpr std::size_t max_request=65536,max_response=header_size+4+8*native_call::bulk_limit;
enum class Tag : std::uint8_t { none=0,i32=1,f64=2,vector=3,matrix=4,boolean=5,resource=6,text=7,empty=8,i64=9,resources=10,time=11,utf8=12,flagged_links=13,real_buffer=14,index_buffer=15 };
static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
struct Request {
    std::uint32_t sequence=0,receiver=0;
    std::array<char,35> id{};
    std::array<native_call::Scalar,max_args> arguments{};
    std::size_t count=0;
    std::string_view identity() const {return {id.data(),id.size()};}
};
struct Response { std::array<std::uint8_t,max_response> bytes{}; std::size_t size=0; };
inline std::uint32_t u32(std::span<const std::uint8_t> b,std::size_t p) {
    std::uint32_t n=0;for(std::size_t i=0;i<4;++i)n|=std::uint32_t(b[p+i])<<(8*i);return n;
}
inline double f64(std::span<const std::uint8_t> b,std::size_t p) {
    std::uint64_t n=0;for(std::size_t i=0;i<8;++i)n|=std::uint64_t(b[p+i])<<(8*i);return std::bit_cast<double>(n);
}
inline void put(std::span<std::uint8_t> b,std::size_t p,std::uint64_t n,std::size_t count) {
    for(std::size_t i=0;i<count;++i)b[p+i]=static_cast<std::uint8_t>(n>>(8*i));
}
inline bool read_links(std::span<const std::uint8_t> bytes,std::size_t& p,native_call::FlaggedLinks& value) {
    if(p>bytes.size()||bytes.size()-p<9)return false;
    value.count=bytes[p++];
    if(value.count>value.limit||bytes.size()-p<8+8*value.count)return false;
    value.flag_count=std::bit_cast<std::int32_t>(u32(bytes,p));p+=4;
    value.default_flags=std::bit_cast<std::int32_t>(u32(bytes,p));p+=4;
    for(std::size_t i=0;i<value.count;++i){
        value.ids[i]=u32(bytes,p);p+=4;
        value.flags[i]=std::bit_cast<std::int32_t>(u32(bytes,p));p+=4;
    }
    return native_call::valid_links(value);
}
template<class Buffer>
inline bool read_buffer(std::span<const std::uint8_t> bytes,std::size_t& p,Buffer& out){
    constexpr std::size_t stride=std::is_same_v<Buffer,native_call::RealBuffer>?8:4;
    if(p>bytes.size()||bytes.size()-p<4)return false;
    const auto count=u32(bytes,p);p+=4;
    if(count>native_call::bulk_limit||count>(bytes.size()-p)/stride)return false;
    out.values.clear();out.values.reserve(count);
    for(std::uint32_t i=0;i<count;++i){
        if constexpr(std::is_same_v<Buffer,native_call::RealBuffer>)out.values.push_back(f64(bytes,p));
        else out.values.push_back(std::bit_cast<std::int32_t>(u32(bytes,p)));
        p+=stride;
    }
    return native_call::valid_buffer(out);
}
inline bool decode(std::span<const std::uint8_t> bytes,Request& out) {
    out={};
    if(bytes.size()<header_size || bytes.size()>max_request || u32(bytes,0)!=0x3330424f ||
       bytes[29]||bytes[30]||bytes[31]||bytes[28]>max_args) return false;
    Request candidate{};
    candidate.sequence=u32(bytes,4);candidate.receiver=u32(bytes,24);candidate.count=bytes[28];
    if(!candidate.sequence || !candidate.receiver) return false;
    candidate.id[0]='o';candidate.id[1]='b';candidate.id[2]=':';
    constexpr char hex[]="0123456789abcdef";
    for(std::size_t i=0;i<16;++i) {
        candidate.id[3+2*i]=hex[bytes[8+i]>>4];candidate.id[4+2*i]=hex[bytes[8+i]&15];
    }
    std::size_t p=header_size;
    std::size_t bulk_bytes=0;
    for(std::size_t i=0;i<candidate.count;++i) {
        if(p>=bytes.size())return false;
        const auto tag=static_cast<Tag>(bytes[p++]);
        if(tag==Tag::i32) {
            if(bytes.size()-p<4)return false;
            candidate.arguments[i]=std::bit_cast<std::int32_t>(u32(bytes,p));p+=4;
        } else if(tag==Tag::f64) {
            if(bytes.size()-p<8)return false;
            const auto v=f64(bytes,p);if(!std::isfinite(v))return false;
            candidate.arguments[i]=v;p+=8;
        } else if(tag==Tag::real_buffer) {
            const auto start=p;
            native_call::RealBuffer value;
            if(!read_buffer(bytes,p,value))return false;
            bulk_bytes+=p-start+1;candidate.arguments[i]=std::move(value);
        } else if(tag==Tag::index_buffer) {
            const auto start=p;
            native_call::IndexBuffer value;
            if(!read_buffer(bytes,p,value))return false;
            bulk_bytes+=p-start+1;candidate.arguments[i]=std::move(value);
        } else if(tag==Tag::vector) {
            if(bytes.size()-p<24)return false;
            native_call::VectorValue value{};
            for(auto& v:value) {v=f64(bytes,p);p+=8;if(!std::isfinite(v))return false;}
            candidate.arguments[i]=value;
        } else if(tag==Tag::matrix) {
            if(bytes.size()-p<96)return false;
            native_call::MatrixValue value{};
            for(auto& v:value) {v=f64(bytes,p);p+=8;if(!std::isfinite(v))return false;}
            candidate.arguments[i]=value;
        } else if(tag==Tag::boolean) {
            if(p==bytes.size()||bytes[p]>1)return false;
            candidate.arguments[i]=bytes[p++]!=0;
        } else if(tag==Tag::resource) {
            if(bytes.size()-p<4||!u32(bytes,p))return false;
            candidate.arguments[i]=native_call::ResourceValue{u32(bytes,p)};p+=4;
        } else if(tag==Tag::text||tag==Tag::utf8) {
            if(bytes.size()-p<2)return false;
            const std::size_t count=bytes[p]|(std::size_t(bytes[p+1])<<8);p+=2;
            if(count>native_call::TextValue::max_size||bytes.size()-p<count)return false;
            std::string text(reinterpret_cast<const char*>(bytes.data()+p),count);
            if(tag==Tag::text){
                native_call::TextValue value{std::move(text)};
                if(!native_call::valid_text(value))return false;
                candidate.arguments[i]=std::move(value);
            }else{
                native_call::Utf8Value value{std::move(text)};
                if(!native_call::valid_utf8(value))return false;
                candidate.arguments[i]=std::move(value);
            }
            p+=count;
        } else if(tag==Tag::i64) {
            if(bytes.size()-p<8)return false;
            std::uint64_t n=0;
            for(std::size_t j=0;j<8;++j)n|=std::uint64_t(bytes[p+j])<<(8*j);
            p+=8;
            candidate.arguments[i]=native_call::Int64Value{std::bit_cast<std::int64_t>(n)};
        } else if(tag==Tag::time) {
            if(bytes.size()-p<16)return false;
            native_call::TimeValue value{f64(bytes,p),f64(bytes,p+8)};
            if(!native_call::valid_time(value))return false;
            candidate.arguments[i]=value;p+=16;
        } else if(tag==Tag::flagged_links) {
            native_call::FlaggedLinks value;
            if(!read_links(bytes,p,value))return false;
            candidate.arguments[i]=value;
        } else if(tag==Tag::resources) {
            if(bytes.size()-p<1)return false;
            native_call::ResourceArray value;
            value.count=bytes[p++];
            if(value.count>value.ids.size()||bytes.size()-p<4*value.count)return false;
            for(std::size_t j=0;j<value.count;++j){value.ids[j]=u32(bytes,p);p+=4;}
            if(!native_call::valid_resources(value))return false;
            candidate.arguments[i]=value;
        } else if(tag==Tag::empty)candidate.arguments[i]=native_call::NullValue{};
        else return false;
    }
    if(p!=bytes.size()||bytes.size()-bulk_bytes>small_request)return false;
    out=std::move(candidate);return true;
}
inline std::uint8_t status_code(native_call::Status status) {
    switch(status) {
    case native_call::Status::ok:return 0;
    case native_call::Status::unknown_signature:return 1;
    case native_call::Status::invalid_receiver:return 2;
    case native_call::Status::invalid_arguments:return 3;
    default:return 4;
    }
}
inline bool encode(std::span<const std::uint8_t> original,native_call::Status status,
                   const native_call::Result& result,Response& response) {
    response={};
    Request validated;
    if(!decode(original,validated))return false;
    Response out{};
    auto bytes=std::span<std::uint8_t>(out.bytes);
    put(bytes,0,0x3330524f,4); // OR03
    std::copy(original.begin()+4,original.begin()+28,bytes.begin()+4);
    bytes[28]=status_code(status);out.size=header_size;
    if(status!=native_call::Status::ok) {response=out;return true;}
    bool valid=std::visit([&](const auto& value) {
        using T=std::decay_t<decltype(value)>;
        if constexpr(std::is_same_v<T,std::monostate>)return false;
        else if constexpr(std::is_same_v<T,std::array<std::int32_t,1>>) {
            bytes[29]=static_cast<std::uint8_t>(Tag::i32);
            put(bytes,header_size,std::bit_cast<std::uint32_t>(value[0]),4);out.size+=4;return true;
        } else if constexpr(std::is_same_v<T,bool>) {
            bytes[29]=static_cast<std::uint8_t>(Tag::boolean);bytes[out.size++]=value?1:0;return true;
        } else if constexpr(std::is_same_v<T,native_call::ResourceValue>) {
            bytes[29]=static_cast<std::uint8_t>(Tag::resource);put(bytes,out.size,value.id,4);out.size+=4;return true;
        } else if constexpr(std::is_same_v<T,native_call::TextValue>||std::is_same_v<T,native_call::Utf8Value>) {
            if constexpr(std::is_same_v<T,native_call::TextValue>) {
                if(!native_call::valid_text(value))return false;
                bytes[29]=static_cast<std::uint8_t>(Tag::text);
            }else{
                if(!native_call::valid_utf8(value))return false;
                bytes[29]=static_cast<std::uint8_t>(Tag::utf8);
            }put(bytes,out.size,value.value.size(),2);out.size+=2;
            for(unsigned char c:value.value)bytes[out.size++]=c;
            return true;
        } else if constexpr(std::is_same_v<T,native_call::Int64Value>) {
            bytes[29]=static_cast<std::uint8_t>(Tag::i64);
            put(bytes,out.size,std::bit_cast<std::uint64_t>(value.value),8);out.size+=8;return true;
        } else if constexpr(std::is_same_v<T,native_call::TimeValue>) {
            if(!native_call::valid_time(value))return false;
            bytes[29]=static_cast<std::uint8_t>(Tag::time);
            put(bytes,out.size,std::bit_cast<std::uint64_t>(value.numerator),8);
            put(bytes,out.size+8,std::bit_cast<std::uint64_t>(value.denominator),8);
            out.size+=16;return true;
        } else if constexpr(std::is_same_v<T,native_call::FlaggedLinks>) {
            if(!native_call::valid_links(value))return false;
            bytes[29]=static_cast<std::uint8_t>(Tag::flagged_links);
            bytes[out.size++]=static_cast<std::uint8_t>(value.count);
            put(bytes,out.size,std::bit_cast<std::uint32_t>(value.flag_count),4);out.size+=4;
            put(bytes,out.size,std::bit_cast<std::uint32_t>(value.default_flags),4);out.size+=4;
            for(std::size_t i=0;i<value.count;++i){
                put(bytes,out.size,value.ids[i],4);out.size+=4;
                put(bytes,out.size,std::bit_cast<std::uint32_t>(value.flags[i]),4);out.size+=4;
            }
            return true;
        } else if constexpr(std::is_same_v<T,native_call::RealBuffer>||std::is_same_v<T,native_call::IndexBuffer>) {
            if(!native_call::valid_buffer(value))return false;
            constexpr bool real=std::is_same_v<T,native_call::RealBuffer>;
            bytes[29]=static_cast<std::uint8_t>(real?Tag::real_buffer:Tag::index_buffer);
            put(bytes,out.size,value.values.size(),4);out.size+=4;
            for(auto v:value.values){
                if constexpr(real){put(bytes,out.size,std::bit_cast<std::uint64_t>(v),8);out.size+=8;}
                else {put(bytes,out.size,std::bit_cast<std::uint32_t>(v),4);out.size+=4;}
            }
            return true;
        } else if constexpr(std::is_same_v<T,native_call::ResourceArray>) {
            if(!native_call::valid_resources(value))return false;
            bytes[29]=static_cast<std::uint8_t>(Tag::resources);
            bytes[out.size++]=static_cast<std::uint8_t>(value.count);
            for(std::size_t i=0;i<value.count;++i){put(bytes,out.size,value.ids[i],4);out.size+=4;}
            return true;
        } else if constexpr(std::is_same_v<T,native_call::VoidValue>) {
            bytes[29]=static_cast<std::uint8_t>(Tag::empty);return true;
        } else {
            constexpr auto n=std::tuple_size_v<T>;
            bytes[29]=static_cast<std::uint8_t>(n==1?Tag::f64:n==3?Tag::vector:Tag::matrix);
            for(auto item:value) {
                if(!std::isfinite(item))return false;
                put(bytes,out.size,std::bit_cast<std::uint64_t>(item),8);out.size+=8;
            }
            return true;
        }
    },result);
    if(!valid)return false;
    if(out.size>small_response&&bytes[29]!=static_cast<std::uint8_t>(Tag::real_buffer)&&bytes[29]!=static_cast<std::uint8_t>(Tag::index_buffer))return false;
    response=std::move(out);return true;
}
inline bool valid_result_payload(std::span<const std::uint8_t> bytes) {
    if(bytes.size()<header_size||bytes.size()>max_response)return false;
    const auto tag=static_cast<Tag>(bytes[29]);
    const auto n=bytes.size()-header_size;
    if(bytes[28])return tag==Tag::none&&n==0;
    if(bytes.size()>small_response&&tag!=Tag::real_buffer&&tag!=Tag::index_buffer)return false;
    switch(tag) {
        case Tag::real_buffer:{
            std::size_t p=header_size;native_call::RealBuffer value;
            return read_buffer(bytes,p,value)&&p==bytes.size();
        }
        case Tag::index_buffer:{
            std::size_t p=header_size;native_call::IndexBuffer value;
            return read_buffer(bytes,p,value)&&p==bytes.size();
        }
        case Tag::i32: case Tag::resource:return n==4;
        case Tag::boolean:return n==1&&bytes[header_size]<=1;
        case Tag::empty:return n==0;
        case Tag::i64:return n==8;
        case Tag::time:return n==16&&native_call::valid_time({f64(bytes,header_size),f64(bytes,header_size+8)});
        case Tag::flagged_links:{
            std::size_t p=header_size;native_call::FlaggedLinks value;
            return read_links(bytes,p,value)&&p==bytes.size();
        }
        case Tag::resources:{
            if(n<1)return false;
            const std::size_t count=bytes[header_size];
            if(count>native_call::ResourceArray::limit||n!=1+4*count)return false;
            for(std::size_t i=0;i<count;++i)if(!u32(bytes,header_size+1+4*i))return false;
            return true;
        }
        case Tag::text: case Tag::utf8:{
            if(n<2)return false;
            const std::size_t count=bytes[header_size]|(std::size_t(bytes[header_size+1])<<8);
            if(count!=n-2||count>native_call::TextValue::max_size)return false;
            if(tag==Tag::utf8)return native_call::valid_utf8({std::string(reinterpret_cast<const char*>(bytes.data()+header_size+2),count)});
            for(std::size_t i=header_size+2;i<bytes.size();++i)if(bytes[i]<32||bytes[i]>126)return false;
            return true;
        }
        case Tag::f64: case Tag::vector: case Tag::matrix:{
            const std::size_t expected=tag==Tag::f64?8:tag==Tag::vector?24:96;
            if(n!=expected)return false;
            for(std::size_t i=header_size;i<bytes.size();i+=8)if(!std::isfinite(f64(bytes,i)))return false;
            return true;
        }
        default:return false;
    }
}
// Trusted owner callback receives the decoded, pointer-free request. It
// must authorize the signature, check sequence/receiver scope and resolve
// receiver before invoking the generated table. No generic remote endpoint.
template<class Owner>
inline bool exchange(std::span<const std::uint8_t> bytes,Owner owner,Response& response) {
    response={};Request request;
    if(!decode(bytes,request))return false;
    native_call::Result result{};
    const auto status=owner(request,result);
    return encode(bytes,status,result,response);
}
}
