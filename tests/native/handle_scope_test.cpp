#include "omni_handle_scope.h"
#include <cassert>
#include <memory>
#include <iostream>
struct Doc {};
struct Obj { Doc* doc; };
struct Policy {
    using Object=Obj;
    using Document=Doc;
    using Link=std::weak_ptr<Obj>*;
    inline static std::shared_ptr<Obj> live;
    inline static int allocations=0;
    bool belongs(Doc* d,Obj* o) { return o->doc==d; }
    Link make(Obj* o) {
        if(live.get()!=o) return nullptr;
        ++allocations;
        return new std::weak_ptr<Obj>(live);
    }
    void free(Link& l) { delete l; l=nullptr; --allocations; }
    Obj* resolve(Doc* d,Link l) {
        auto o=l->lock();
        return o && o->doc==d ? o.get() : nullptr;
    }
};
using omni::Status;
int main() {
    Doc a,b;
    Policy::live=std::make_shared<Obj>(Obj{&a});
    Obj* out=nullptr;
    {
        omni::HandleScope<Policy,1> s,t;
        omni::Handle h,h2;
        assert(s.insert(&b,Policy::live.get(),h)==Status::invalid);
        assert(s.insert(&a,Policy::live.get(),h)==Status::ok);
        assert(s.resolve(&a,h,out)==Status::ok && out==Policy::live.get());
        assert(s.resolve(&b,h,out)==Status::unavailable && !out);
        assert(t.resolve(&a,h,out)==Status::wrong_scope);
        assert(s.insert(&a,Policy::live.get(),h2)==Status::full);
        Status other=Status::ok;
        std::thread worker([&]{ Obj* local=nullptr; other=s.resolve(&a,h,local); });
        worker.join();
        assert(other==Status::wrong_thread);
        assert(s.release(h)==Status::ok);
        assert(s.resolve(&a,h,out)==Status::stale);
        assert(s.insert(&a,Policy::live.get(),h2)==Status::ok && h2.generation!=h.generation);
        assert(s.resolve(&a,h,out)==Status::stale);
        Policy::live.reset();
        assert(s.resolve(&a,h2,out)==Status::unavailable && !out);
    }
    assert(Policy::allocations==0);
    std::cout<<"Handle scope fixture: 13 assertions passed; no host execution\n";
}
