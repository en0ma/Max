#include "omni_owned_resource.h"
#include <cassert>
struct Node {};
static int freed=0;
void release_node(Node*& p) { delete p; p=nullptr; ++freed; }
using Owned=omni::OwnedResource<Node,release_node>;
int main() {
    { Owned a(new Node); Owned b(std::move(a)); assert(!a && b); }
    assert(freed==1);
    { Owned a(new Node); a=Owned(new Node); assert(freed==2);
      Node* p=a.release(); assert(!a && p); delete p; }
    assert(freed==2);
    { Owned a; a.reset(); }
    assert(freed==2);
    Node* host=nullptr;
    { Owned a(new Node);
      assert(omni::transfer_to_host(a,[&](Node* p){host=p;},[&](Node* p){return host==p;})==omni::TransferStatus::verified);
      assert(!a && host); }
    assert(freed==2);delete host;host=nullptr;
    { Owned a(new Node);
      assert(omni::transfer_to_host(a,[&](Node* p){host=p;},[](Node*){return false;})==omni::TransferStatus::uncertain);
      assert(!a && host); }
    assert(freed==2);delete host;host=nullptr;
    { Owned a(new Node);
      assert(omni::transfer_to_host(a,[&](Node* p){host=p;throw 1;},[](Node*){return true;})==omni::TransferStatus::uncertain);
      assert(!a&&host); }
    assert(freed==2);delete host;host=nullptr;
    { Owned a;
      assert(omni::transfer_to_host(a,[&](Node* p){host=p;},[](Node*){return true;})==omni::TransferStatus::missing);
      assert(!host); }
}
