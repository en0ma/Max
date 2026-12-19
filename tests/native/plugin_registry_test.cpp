#include "omni_plugin_registry.h"
#include <cassert>
#include <iostream>
struct Node {
    int id,type;
    Node* next=nullptr;
    Node* child=nullptr;
};
struct Access {
    using Node=::Node;
    Node* root=nullptr;
    Node* first() const { return root; }
    Node* next(Node* p) const { return p->next; }
    Node* child(Node* p) const { return p->child; }
    omni::PluginRecord describe(Node* p) const {
        omni::PluginRecord r;
        r.id=p->id; r.type=p->type; r.command=p->type==1;
        r.invocation_enabled=true; // scanner must forcibly clear it
        return r;
    }
};
int main() {
    using namespace omni;
    Node a{10,0}, b{11,1}, c{11,1};
    a.child=&b; a.next=&c;
    auto s=observe_registry(Access{&a});
    assert(s.status==RegistryStatus::complete && s.count==3 && s.commands==2);
    assert(s.rows[1].parent==0 && s.rows[2].parent==-1);
    assert(s.duplicate_keys==1);
    assert(!s.rows[0].invocation_enabled && !s.rows[1].invocation_enabled);
    s=observe_registry(Access{&a},2);
    assert(s.status==RegistryStatus::truncated && s.count==2);
    b.next=&a;
    s=observe_registry(Access{&a});
    assert(s.status==RegistryStatus::repeated_node && s.count==2);
    assert(observe_registry(Access{}).status==RegistryStatus::complete);
    assert(observe_registry(Access{&a},0).status==RegistryStatus::invalid);
    std::cout<<"Plugin registry fixture passed: hierarchy, duplicates, cycles, limits and disabled invocation\n";
}
