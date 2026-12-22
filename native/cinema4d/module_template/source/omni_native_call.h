#pragma once
// SDK-independent typed native reader ABI. Receiver pointers are resolved
// by a trusted owner before invocation; the wire never carries a pointer.
#include <array>
#include <vector>
#include <cmath>
#include <limits>
#include <cstdint>
#include <span>
#include <string_view>
#include <string>
#include <variant>
#include <algorithm>
#include <cstddef>
#include <type_traits>
#include <utility>
#include <initializer_list>

namespace omni::native_call {
using VectorValue = std::array<double,3>;
using MatrixValue = std::array<double,12>;
// Distinct types prevent implicit integer-to-resource/Boolean conversion.
struct ResourceValue { std::uint32_t id=0; };
struct Int64Value { std::int64_t value=0; };
struct TimeValue { double numerator=0,denominator=1; };
inline bool valid_time(const TimeValue& t){
    constexpr double limit=9007199254740991.0;
    return std::isfinite(t.numerator)&&std::isfinite(t.denominator)&&
        std::abs(t.numerator)<=limit&&t.denominator>=1&&t.denominator<=limit&&
        std::floor(t.numerator)==t.numerator&&std::floor(t.denominator)==t.denominator;
}
struct ResourceArray {
    static constexpr std::size_t limit=16;
    std::array<std::uint32_t,limit> ids{};
    std::size_t count=0;
};
inline bool valid_resources(const ResourceArray& value) {
    if(value.count>value.ids.size())return false;
    for(std::size_t i=0;i<value.count;++i)if(!value.ids[i])return false;
    return true;
}
// Ordered linked-resource data, with exact integer metadata. No native
// pointer or generic opaque custom-data blob crosses the transport.
struct FlaggedLinks {
    static constexpr std::size_t limit=8;
    std::size_t count=0;
    std::int32_t flag_count=0,default_flags=0;
    std::array<std::uint32_t,limit> ids{};
    std::array<std::int32_t,limit> flags{};
};
inline bool valid_links(const FlaggedLinks& v) {
    if(v.count>v.ids.size()||v.flag_count<0||v.flag_count>32)return false;
    for(std::size_t i=0;i<v.count;++i){
        if(!v.ids[i])return false;
        for(std::size_t j=0;j<i;++j)if(v.ids[i]==v.ids[j])return false;
    }
    return true;
}
inline bool same_links(const FlaggedLinks& a,const FlaggedLinks& b) {
    if(!valid_links(a)||!valid_links(b)||a.count!=b.count||a.flag_count!=b.flag_count||a.default_flags!=b.default_flags)return false;
    for(std::size_t i=0;i<a.count;++i)if(a.ids[i]!=b.ids[i]||a.flags[i]!=b.flags[i])return false;
    return true;
}
struct NullValue {};
struct VoidValue {};
struct TextValue {
    static constexpr std::size_t max_size=94;
    std::string value;
};
inline bool valid_text(const TextValue& text) {
    if(text.value.size()>TextValue::max_size)return false;
    for(unsigned char c:text.value)if(c<32||c>126)return false;
    return true;
}
// Authored text is distinct from ASCII SDK identifiers and paths.
struct Utf8Value { std::string value; };
inline bool valid_utf8(const Utf8Value& text) {
    if(text.value.size()>TextValue::max_size)return false;
    const auto& s=text.value;
    for(std::size_t i=0;i<s.size();) {
        auto a=static_cast<unsigned char>(s[i++]);
        std::uint32_t code=0,minimum=0;
        unsigned extra=0;
        if(a<0x80)code=a;
        else if(a>=0xc2&&a<=0xdf){code=a&31;extra=1;minimum=0x80;}
        else if(a>=0xe0&&a<=0xef){code=a&15;extra=2;minimum=0x800;}
        else if(a>=0xf0&&a<=0xf4){code=a&7;extra=3;minimum=0x10000;}
        else return false;
        if(extra>s.size()-i)return false;
        for(unsigned j=0;j<extra;++j) {
            auto b=static_cast<unsigned char>(s[i++]);if((b&0xc0)!=0x80)return false;
            code=(code<<6)|(b&63);
        }
        if(code<minimum||code>0x10ffff||(code>=0xd800&&code<=0xdfff)||code<32||(code>=127&&code<=159))return false;
    }
    return true;
}
// Flat bulk value buffers, never addresses. Shape belongs to the reviewed
// signature's adapter, not the sender's choice of a native pointer.
constexpr std::size_t bulk_limit=4096;
struct RealBuffer {std::vector<double> values;};
struct IndexBuffer {std::vector<std::int32_t> values;};
inline bool valid_buffer(const RealBuffer& b){
    if(b.values.size()>bulk_limit)return false;
    for(auto v:b.values)if(!std::isfinite(v))return false;
    return true;
}
inline bool valid_buffer(const IndexBuffer& b){return b.values.size()<=bulk_limit;}
using Scalar = std::variant<std::int32_t,double,VectorValue,MatrixValue,bool,ResourceValue,TextValue,NullValue,Int64Value,ResourceArray,TimeValue,Utf8Value,FlaggedLinks,RealBuffer,IndexBuffer>;
using Result = std::variant<std::monostate,std::array<std::int32_t,1>,
    std::array<double,1>,std::array<double,3>,std::array<double,12>,bool,ResourceValue,TextValue,VoidValue,Int64Value,ResourceArray,TimeValue,Utf8Value,FlaggedLinks,RealBuffer,IndexBuffer>;
template<class T> inline constexpr bool numeric_result =
    std::is_same_v<T,std::array<std::int32_t,1>> || std::is_same_v<T,std::array<double,1>> ||
    std::is_same_v<T,VectorValue> || std::is_same_v<T,MatrixValue>;
enum class Status { ok, unknown_signature, invalid_receiver, invalid_arguments, failed };

// The trusted owner checks the count relation and resolves the receiver
// before invoking a getter. No pointer survives the synchronous copy.
template<auto Borrow,auto Copy,class Receiver,class Buffer,std::size_t Width>
struct CountedBufferBinding {
    template<class Receivers>
    static Status invoke(const Receivers& receiver,std::span<const Scalar> args,std::int32_t live_count,Result& result){
        result=std::monostate{};
        const auto* object=std::get_if<const Receiver*>(&receiver);
        if(!object||!*object)return Status::invalid_receiver;
        if(args.size()!=2||!std::holds_alternative<std::int32_t>(args[0])||!std::holds_alternative<std::int32_t>(args[1]))return Status::invalid_arguments;
        const auto offset=std::get<std::int32_t>(args[0]);
        const auto count=std::get<std::int32_t>(args[1]);
        if(offset<0||count<1||live_count<0||offset>live_count||count>live_count-offset||
           static_cast<std::size_t>(count)>bulk_limit/Width)return Status::invalid_arguments;
        const auto* pointer=Borrow(*object);
        if(!pointer)return Status::failed;
        Buffer out;
        out.values.reserve(static_cast<std::size_t>(count)*Width);
        for(std::int32_t i=0;i<count;++i){
            const auto values=Copy(pointer[offset+i]);
            out.values.insert(out.values.end(),values.begin(),values.end());
        }
        if(!valid_buffer(out))return Status::failed;
        result=std::move(out);return Status::ok;
    }
};
template<class Receivers>
struct Route {
    std::string_view signature;
    Status (*invoke)(const Receivers&,std::span<const Scalar>,Result&);
};
template<class T>
inline bool valid_arg(const Scalar& value) {
    const auto* item=std::get_if<T>(&value);
    if(!item) return false;
    if constexpr (std::is_same_v<T,double>) return std::isfinite(*item);
    if constexpr (std::is_same_v<T,ResourceValue>) return item->id!=0;
    if constexpr (std::is_same_v<T,TextValue>) return valid_text(*item);
    if constexpr (std::is_same_v<T,Utf8Value>) return valid_utf8(*item);
    if constexpr (std::is_same_v<T,ResourceArray>) return valid_resources(*item);
    if constexpr (std::is_same_v<T,TimeValue>) return valid_time(*item);
    if constexpr (std::is_same_v<T,FlaggedLinks>) return valid_links(*item);
    if constexpr (std::is_same_v<T,RealBuffer>||std::is_same_v<T,IndexBuffer>) return valid_buffer(*item);
    if constexpr (std::is_same_v<T,VectorValue> || std::is_same_v<T,MatrixValue>)
        for(const auto component:*item) if(!std::isfinite(component)) return false;
    return true;
}
// OB03 carries binary64. Validate before narrowing so the SDK observes
// the exact reviewed value, including for copied const-reference arguments.
template<>
inline bool valid_arg<float>(const Scalar& value){
    const auto* item=std::get_if<double>(&value);
    return item&&std::isfinite(*item)&&std::abs(*item)<=(std::numeric_limits<float>::max)()&&
           static_cast<double>(static_cast<float>(*item))==*item;
}
template<class T>
inline decltype(auto) reader_argument(const Scalar& value){
    if constexpr(std::is_same_v<T,float>)return static_cast<float>(std::get<double>(value));
    else return std::get<T>(value);
}
template<auto Function,class Receiver,class Out,std::size_t Count,class... Args>
struct Binding {
    template<class Receivers,std::size_t... I>
    static Status run(const Receivers& receiver,std::span<const Scalar> args,Result& result,
                      std::index_sequence<I...>) {
        const auto* object=std::get_if<const Receiver*>(&receiver);
        if(!object || !*object) return Status::invalid_receiver;
        if(args.size()!=sizeof...(Args) || !(valid_arg<Args>(args[I]) && ...))
            return Status::invalid_arguments;
        std::array<Out,Count> value{};
        if(!Function(*object,reader_argument<Args>(args[I])...,value.data(),static_cast<std::uint32_t>(Count)))
            return Status::failed;
        if constexpr (std::is_same_v<Out,std::uint8_t>) {
            static_assert(Count==1);
            if(value[0]>1)return Status::failed;
            result=static_cast<bool>(value[0]);
        } else if constexpr (std::is_same_v<Out,std::int64_t>) {
            static_assert(Count==1);
            result=Int64Value{value[0]};
        } else if constexpr (std::is_same_v<Out,float>) {
            static_assert(Count==1);
            if(!std::isfinite(value[0]))return Status::failed;
            result=std::array<double,1>{static_cast<double>(value[0])};
        } else {
            if constexpr (std::is_same_v<Out,double>)
                for(const auto item:value) if(!std::isfinite(item)) return Status::failed;
            result=value;
        }
        return Status::ok;
    }
    template<class Receivers>
    static Status invoke(const Receivers& receiver,std::span<const Scalar> args,Result& result) {
        return run(receiver,args,result,std::index_sequence_for<Args...>{});
    }
};
template<class Receivers>
inline Status dispatch(std::span<const Route<Receivers>> routes,std::string_view signature,
                       const Receivers& receiver,std::span<const Scalar> args,Result& result) {
    result=std::monostate{};
    const Route<Receivers>* found=nullptr;
    for(const auto& route:routes) if(route.signature==signature) {
        if(found) return Status::failed; // ambiguous manifests fail closed
        found=&route;
    }
    return found?found->invoke(receiver,args,result):Status::unknown_signature;
}
// Mutations have an intentionally separate dispatch entry point and mutable
// receiver set. The owner must authorize effect, record undo and independently
// verify readback before treating an ok result as a committed edit.
template<class Receivers>
struct WriteRoute {
    std::string_view signature;
    Status (*invoke)(const Receivers&,std::span<const Scalar>);
};
template<auto Function,class Receiver,class... Args>
struct WriteBinding {
    template<class Receivers,std::size_t... I>
    static Status run(const Receivers& receiver,std::span<const Scalar> args,std::index_sequence<I...>) {
        const auto* object=std::get_if<Receiver*>(&receiver);
        if(!object || !*object) return Status::invalid_receiver;
        if(args.size()!=sizeof...(Args) || !(valid_arg<Args>(args[I]) && ...))
            return Status::invalid_arguments;
        return Function(*object,std::get<Args>(args[I])...)?Status::ok:Status::failed;
    }
    template<class Receivers>
    static Status invoke(const Receivers& receiver,std::span<const Scalar> args) {
        return run(receiver,args,std::index_sequence_for<Args...>{});
    }
};
template<class Receivers>
inline Status dispatch_write(std::span<const WriteRoute<Receivers>> routes,std::string_view signature,
                             const Receivers& receiver,std::span<const Scalar> args) {
    const WriteRoute<Receivers>* found=nullptr;
    for(const auto& route:routes) if(route.signature==signature) {
        if(found) return Status::failed;
        found=&route;
    }
    return found?found->invoke(receiver,args):Status::unknown_signature;
}
// A borrowed result is translated by the trusted document owner before
// returning an identity. It is never exported as a native address.
template<class Receivers,class Target>
struct BorrowedRoute {
    std::string_view signature;
    Status (*invoke)(const Receivers&,const Target*&);
};
template<auto Method,class Receiver,class Target>
struct BorrowedBinding {
    template<class Receivers>
    static Status invoke(const Receivers& receiver,const Target*& result) {
        const auto* object=std::get_if<const Receiver*>(&receiver);
        if(!object || !*object) return Status::invalid_receiver;
        result=((*object)->*Method)();
        return Status::ok;
    }
};
template<class Receivers,class Target,class Resolver>
inline Status dispatch_borrowed(std::span<const BorrowedRoute<Receivers,Target>> routes,
                                std::string_view signature,const Receivers& receiver,
                                Resolver resolve,std::uint32_t& result) {
    result=0;
    const BorrowedRoute<Receivers,Target>* found=nullptr;
    for(const auto& route:routes) if(route.signature==signature) {
        if(found) return Status::failed;
        found=&route;
    }
    if(!found) return Status::unknown_signature;
    const Target* target=nullptr;
    auto status=found->invoke(receiver,target);
    if(status!=Status::ok) return status;
    if(!target) return Status::ok;
    std::uint32_t scoped=0;
    if(!resolve(target,scoped)) return Status::failed;
    result=scoped;
    return Status::ok;
}
// Parameterized generated borrowed bindings share the same strict typed
// argument ABI. The resolver alone can issue a scoped identity.
template<auto Function,class Receiver,class Target,class... Args>
struct ScopedBorrowedBinding {
    template<class Receivers,class Resolver,std::size_t... I>
    static Status run(const Receivers& receiver,std::span<const Scalar> args,Resolver resolve,Result& result,std::index_sequence<I...>) {
        result=std::monostate{};
        const auto* object=std::get_if<const Receiver*>(&receiver);
        if(!object||!*object)return Status::invalid_receiver;
        if(args.size()!=sizeof...(Args)||!(valid_arg<Args>(args[I])&&...))return Status::invalid_arguments;
        const Target* target=Function(*object,std::get<Args>(args[I])...);
        ResourceValue scoped{};
        if(target&&(!resolve(target,scoped)||!scoped.id))return Status::failed;
        result=scoped;return Status::ok;
    }
    template<class Receivers,class Resolver>
    static Status invoke(const Receivers& receiver,std::span<const Scalar> args,Resolver resolve,Result& result) {
        return run(receiver,args,resolve,result,std::index_sequence_for<Args...>{});
    }
};
template<class Out,std::size_t Count,class Receivers>
inline bool copy_read(std::span<const Route<Receivers>> routes,std::string_view signature,
                      const Receivers& receiver,std::initializer_list<Scalar> args,
                      Out* out,std::size_t capacity) {
    if(!out || capacity<Count) return false;
    Result result{};
    if(dispatch(routes,signature,receiver,std::span<const Scalar>(args.begin(),args.size()),result)!=Status::ok)
        return false;
    const auto* value=std::get_if<std::array<Out,Count>>(&result);
    if(!value) return false;
    std::copy(value->begin(),value->end(),out);
    return true;
}
}
