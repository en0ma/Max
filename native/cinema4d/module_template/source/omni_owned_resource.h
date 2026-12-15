#pragma once
#include <utility>
namespace omni {
// Own only detached SDK allocations. Transfer exactly once after insertion;
// never free a resource while the host owns it. This is not a remote handle.
template<class T, void (*Free)(T*&)> class OwnedResource {
    T* ptr=nullptr;
public:
    OwnedResource()=default;
    explicit OwnedResource(T* p):ptr(p) {}
    OwnedResource(const OwnedResource&)=delete;
    OwnedResource& operator=(const OwnedResource&)=delete;
    OwnedResource(OwnedResource&& other) noexcept:ptr(other.release()) {}
    OwnedResource& operator=(OwnedResource&& other) noexcept {
        if(this!=&other) { reset(); ptr=other.release(); }
        return *this;
    }
    ~OwnedResource() { reset(); }
    T* get() const { return ptr; }
    explicit operator bool() const { return ptr!=nullptr; }
    T* release() { return std::exchange(ptr,nullptr); }
    void reset() { if(ptr) { Free(ptr); ptr=nullptr; } }
};
}
