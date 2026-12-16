#pragma once
// Typed owner-local resource values. Pointers and SDK reference wrappers
// stay in this table. The wire carries only a non-recycled scoped integer.
#include "omni_native_call.h"
#include "omni_owned_resource.h"
#include <optional>
#include <thread>
#include <exception>

namespace omni::native_call {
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
