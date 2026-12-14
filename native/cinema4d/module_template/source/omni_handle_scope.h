#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <limits>
#include <thread>
#include <exception>

namespace omni {
// Process-local, non-secret identifier; no transport or auth implied.
// A scope must remain on its construction thread and inside a single live
// host document command. No document pointer is retained by the table.
inline std::atomic<std::uint64_t> next_scope{1};
inline std::uint64_t scope_id() noexcept {
    auto old=next_scope.load(std::memory_order_relaxed);
    while(old!=std::numeric_limits<std::uint64_t>::max()) {
        if(next_scope.compare_exchange_weak(old,old+1,std::memory_order_relaxed)) return old;
    }
    return 0;
}
struct Handle {
    std::uint64_t scope=0, generation=0;
    std::uint32_t slot=0;
    explicit operator bool() const noexcept { return scope && generation; }
};
enum class Status { ok, invalid, stale, wrong_scope, wrong_thread, full, allocation_failed, unavailable };
template<class Policy, std::size_t Capacity=64>
class HandleScope {
    using Link=typename Policy::Link;
    using Object=typename Policy::Object;
    using Document=typename Policy::Document;
    struct Entry { Link link{}; std::uint64_t generation=0; };
    std::array<Entry,Capacity> entries{};
    std::uint64_t id=scope_id();
    std::thread::id owner=std::this_thread::get_id();
    Policy policy;
    bool same_thread() const noexcept { return owner==std::this_thread::get_id(); }
    Status locate(Handle h, Entry*& entry) noexcept {
        if(!same_thread()) return Status::wrong_thread;
        if(!h || h.slot>=Capacity) return Status::invalid;
        if(h.scope!=id) return Status::wrong_scope;
        auto& e=entries[h.slot];
        if(!e.link || e.generation!=h.generation) return Status::stale;
        entry=&e;
        return Status::ok;
    }
public:
    HandleScope()=default;
    HandleScope(const HandleScope&)=delete;
    HandleScope& operator=(const HandleScope&)=delete;
    HandleScope(HandleScope&&)=delete;
    HandleScope& operator=(HandleScope&&)=delete;
    ~HandleScope() {
        // Do not silently free host resources from the wrong thread.
        if(!same_thread()) std::terminate();
        for(auto& e:entries) if(e.link) policy.free(e.link);
    }
    Status insert(Document* doc,Object* obj,Handle& out) {
        out={};
        if(!same_thread()) return Status::wrong_thread;
        if(!id || !doc || !obj || !policy.belongs(doc,obj)) return Status::invalid;
        for(std::size_t i=0;i<Capacity;++i) {
            auto& e=entries[i];
            if(e.link || e.generation==std::numeric_limits<std::uint64_t>::max()) continue;
            auto link=policy.make(obj);
            if(!link) return Status::allocation_failed;
            e.link=link;
            ++e.generation;
            out={id,e.generation,static_cast<std::uint32_t>(i)};
            return Status::ok;
        }
        return Status::full;
    }
    Status resolve(Document* doc,Handle h,Object*& out) {
        out=nullptr;
        Entry* e=nullptr;
        auto status=locate(h,e);
        if(status!=Status::ok) return status;
        if(!doc) return Status::invalid;
        auto* obj=policy.resolve(doc,e->link);
        if(!obj || !policy.belongs(doc,obj)) return Status::unavailable;
        out=obj;
        return Status::ok;
    }
    Status release(Handle h) {
        Entry* e=nullptr;
        auto status=locate(h,e);
        if(status!=Status::ok) return status;
        policy.free(e->link);
        e->link={};
        return Status::ok;
    }
};
}
