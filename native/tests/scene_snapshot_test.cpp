#include "omni_scene_snapshot.h"
#include <cassert>
#include <iostream>

struct Obj;
struct Doc { Obj* root=nullptr; };
struct Obj { Doc* doc; int type; Obj* next=nullptr; Obj* child=nullptr; };
struct Policy {
    using Object=Obj; using Document=Doc; using Link=Obj*;
    bool belongs(Doc* d,Obj* o) { return o->doc==d; }
    Link make(Obj* o) { return o; }
    void free(Link& l) { l=nullptr; }
    Obj* resolve(Doc* d,Link l) { return l && l->doc==d ? l : nullptr; }
};
struct Access {
    using Object=Obj; using Document=Doc;
    Obj* first(Doc* d) { return d->root; }
    Obj* next(Obj* o) { return o->next; }
    Obj* child(Obj* o) { return o->child; }
    std::int32_t type(Obj* o) { return o->type; }
};
using omni::SnapshotStatus;
using Scope=omni::HandleScope<Policy,4>;
int main() {
    Doc d,foreign;
    Obj a{&d,10}, b{&d,20}, c{&d,30}, x{&foreign,40};
    d.root=&a; a.child=&b; a.next=&c;
    {
        Scope scope;
        auto s=omni::observe_scene<Access,Scope,4>(&d,scope);
        assert(s.status==SnapshotStatus::complete && s.count==3);
        assert(s.rows[0].type==10 && s.rows[0].parent==-1 && s.rows[0].depth==0);
        assert(s.rows[1].type==20 && s.rows[1].parent==0 && s.rows[1].depth==1);
        assert(s.rows[2].type==30 && s.rows[2].parent==-1 && s.rows[2].depth==0);
        Obj* o=nullptr;
        assert(scope.resolve(&d,s.rows[1].handle,o)==omni::Status::ok && o==&b);
    }
    {
        Scope scope;
        auto s=omni::observe_scene<Access,Scope,4>(&d,scope,Access{},2);
        assert(s.status==SnapshotStatus::truncated && s.count==2);
    }
    {
        Scope scope;
        b.next=&a;
        auto s=omni::observe_scene<Access,Scope,4>(&d,scope);
        assert(s.status==SnapshotStatus::repeated_node && s.count==0);
        omni::Handle h;
        assert(scope.insert(&d,&a,h)==omni::Status::ok);
        b.next=nullptr;
    }
    {
        Scope scope;
        a.child=&x;
        auto s=omni::observe_scene<Access,Scope,4>(&d,scope);
        assert(s.status==SnapshotStatus::handle_failure && s.count==0);
        a.child=&b;
    }
    {
        Scope scope;
        Doc empty;
        auto s=omni::observe_scene<Access,Scope,4>(&empty,scope);
        assert(s.status==SnapshotStatus::complete && s.count==0);
        assert((omni::observe_scene<Access,Scope,4>(nullptr,scope).status==SnapshotStatus::invalid));
    }
    std::cout<<"Scene snapshot fixture passed: preorder, parent, depth, truncation, cycles, foreign objects, empty document\n";
}
