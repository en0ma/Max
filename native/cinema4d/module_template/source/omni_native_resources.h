#pragma once
// Typed owner-local resource values. Pointers and SDK reference wrappers
// stay in this table. The wire carries only a non-recycled scoped integer.
#include "omni_native_call.h"
#include "omni_owned_resource.h"
#include <optional>
#include <thread>
#include <exception>

namespace omni::native_call {
// Validate without releasing ownership. Only transfer_to_host may consume
// the allocation, after the remaining arguments have also been checked.
template<class T,void (*Free)(T*&)>
T* owned_argument(const Scalar& arg,std::uint32_t current,const OwnedResource<T,Free>& owned){
    const auto* token=std::get_if<ResourceValue>(&arg);
    return current&&token&&token->id==current?owned.get():nullptr;
}
template<class T,class Resolve,class Member>
Status borrowed_argument(const Scalar& arg,Resolve resolve,Member member,T*& result,bool nullable=false){
    result=nullptr;
    if(nullable&&std::holds_alternative<NullValue>(arg))return Status::ok;
    if(!valid_arg<ResourceValue>(arg))return Status::invalid_arguments;
    auto* candidate=resolve(std::get<ResourceValue>(arg).id);
    if(!candidate||!member(candidate))return Status::invalid_receiver;
    result=candidate;
    return Status::ok;
}
template<class Document,class... Native>
class ResourceLeases {
    using Value=std::variant<Native...>;
    struct Entry {std::uint32_t id=0;std::optional<Value> value;};
    std::array<Entry,256> entries{};
    const Document* doc;
    const std::thread::id owner=std::this_thread::get_id();
    std::uint32_t next=0x80000000u;
    bool context(const Document* current)const{return current&&current==doc&&std::this_thread::get_id()==owner;}
public:
    explicit ResourceLeases(const Document* document):doc(document){}
    ResourceLeases(const ResourceLeases&)=delete;
    ResourceLeases& operator=(const ResourceLeases&)=delete;
    ~ResourceLeases(){if(std::this_thread::get_id()!=owner)std::terminate();}
    template<class T,class Guard>
    Status issue(const Document* current,T value,Guard guard,ResourceValue& out) {
        out={};
        if(!context(current)||!guard(current,value))return Status::invalid_receiver;
        for(auto& e:entries)if(!e.value) {
            if(next==UINT32_MAX)return Status::failed;
            e.id=++next;e.value.emplace(std::in_place_type<T>,std::move(value));out.id=e.id;
            return Status::ok;
        }
        return Status::failed;
    }
    template<class T,class Guard>
    Status resolve(const Document* current,ResourceValue id,Guard guard,T& out)const {
        if(!context(current)||id.id<=0x80000000u)return Status::invalid_receiver;
        for(const auto& e:entries)if(e.id==id.id&&e.value) {
            const auto* value=std::get_if<T>(&*e.value);
            if(!value||!guard(current,*value))return Status::invalid_receiver;
            out=*value;return Status::ok;
        }
        return Status::invalid_receiver;
    }
    // Inspect move-only resources without transferring ownership. Callbacks
    // run synchronously on the owner thread and may not mutate the lease table.
    template<class T,class Guard,class Visit>
    Status inspect(const Document* current,ResourceValue id,Guard guard,Visit visit)const {
        if(!context(current)||id.id<=0x80000000u)return Status::invalid_receiver;
        for(const auto& e:entries)if(e.id==id.id&&e.value) {
            const auto* value=std::get_if<T>(&*e.value);
            if(!value||!guard(current,*value))return Status::invalid_receiver;
            return visit(*value)?Status::ok:Status::failed;
        }
        return Status::invalid_receiver;
    }
    template<class T,class Guard>
    Status take(const Document* current,ResourceValue id,Guard guard,std::optional<T>& out) {
        static_assert(std::is_nothrow_move_constructible_v<T>);
        if(out||!context(current)||id.id<=0x80000000u)return Status::invalid_receiver;
        for(auto& e:entries)if(e.id==id.id&&e.value) {
            auto* value=std::get_if<T>(&*e.value);
            if(!value||!guard(current,*value))return Status::invalid_receiver;
            out.emplace(std::move(*value));e.value.reset();e.id=0;return Status::ok;
        }
        return Status::invalid_receiver;
    }
    template<class T>
    bool holds(const Document* current)const {
        if(!context(current))return false;
        for(const auto& e:entries)if(e.value&&std::holds_alternative<T>(*e.value))return true;
        return false;
    }
    Status invalidate(const Document* current) {
        if(!context(current))return Status::invalid_receiver;
        for(auto& e:entries){e.value.reset();e.id=0;}
        return Status::ok;
    }
};
// Exact typed static allocator and matching release. Policy is supplied by
// reviewed native owner code, never by wire data. It guards before allocation,
// adopts once, independently verifies membership and issues the scoped ID.
template<class T,auto Factory,void (*Free)(T*&)> struct FactoryBinding {
    template<class... Args>
    static OwnedResource<T,Free> allocate(Args&&... args) {
        return OwnedResource<T,Free>(Factory(std::forward<Args>(args)...));
    }
    template<class Guard,class Adopt,class Verify,class... Args>
    static Status invoke(Guard guard,Adopt adopt,Verify verify,ResourceValue& out,Args&&... args) {
        out={};
        if(!guard(args...))return Status::invalid_arguments;
        auto owned=allocate(std::forward<Args>(args)...);
        if(!owned)return Status::invalid_arguments;
        ResourceValue actual{};
        auto transfer=transfer_to_host(owned,adopt,[&](T* node){return verify(node,actual)&&actual.id;});
        if(transfer!=TransferStatus::verified)return Status::failed;
        out=actual;return Status::ok;
    }
};
}
