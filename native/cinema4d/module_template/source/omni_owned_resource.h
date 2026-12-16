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
// The insertion callback is a reviewed, non-throwing SDK ownership transfer.
// After calling it, the detached allocator must never free the pointer,
// including when membership verification fails. An uncertain host owns the
// recovery decision; returning a detached owner would risk double-free.
enum class TransferStatus { verified, missing, uncertain };
template<class T,void (*Free)(T*&),class Insert,class Verify>
TransferStatus transfer_to_host(OwnedResource<T,Free>& resource,Insert insert,Verify verify) {
    auto* pointer=resource.get();
    if(!pointer)return TransferStatus::missing;
    // Ownership is uncertain as soon as the host callback begins. Even a
    // throwing SDK adapter may have transferred the pointer before throwing.
    resource.release();
    try {
        insert(pointer);
        return verify(pointer)?TransferStatus::verified:TransferStatus::uncertain;
    } catch(...) {return TransferStatus::uncertain;}
}

}
