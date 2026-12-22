#include "omni_native_resources.h"
#include "omni_resource_path.h"
#include "omni_typed_mailbox.h"
#include <cassert>
using namespace omni::native_call;
struct Doc {};
struct Node {static inline int live=0;int value;static Node* Alloc(int value){++live;return new Node{value};} static void Free(Node*& ptr){delete ptr;ptr=nullptr;--live;}};
struct GraphValue {int id=0;};
using Factory=FactoryBinding<Node,&Node::Alloc,&Node::Free>;
int main(){
    {
        omni::OwnedResource<Node,Node::Free> owned(Node::Alloc(3));
        assert(owned_argument(ResourceValue{4},4,owned)==owned.get());
        assert(!owned_argument(ResourceValue{5},4,owned)&&!owned_argument(std::int32_t{4},4,owned));
        Node* value=nullptr;
        auto resolve=[&](unsigned id){return id==4?owned.get():nullptr;};
        auto member=[](Node* n){return n->value==3;};
        assert(borrowed_argument(ResourceValue{4},resolve,member,value)==Status::ok&&value==owned.get());
        assert(borrowed_argument(ResourceValue{5},resolve,member,value)==Status::invalid_receiver&&!value);
        assert(borrowed_argument(NullValue{},resolve,member,value,true)==Status::ok&&!value);
        owned.reset();
        assert(!owned_argument(ResourceValue{4},4,owned));
        assert(borrowed_argument(ResourceValue{4},resolve,member,value)==Status::invalid_receiver&&!value);
    }
    Doc a,b;ResourceLeases<Doc,Node*,GraphValue> leases(&a);
    Node* node=nullptr;ResourceValue id{};
    auto valid=[](const Doc*,Node* p){return p!=nullptr;};
    auto adopt=[&](Node* p){node=p;};
    auto verify=[&](Node* p,ResourceValue& result){return leases.issue(&a,p,valid,result)==Status::ok;};
    assert(Factory::invoke([](int v){return v>0;},adopt,verify,id,-1)==Status::invalid_arguments&&Node::live==0);
    assert(Factory::invoke([](int v){return v>0;},adopt,verify,id,7)==Status::ok&&Node::live==1);
    Node* resolved=nullptr;
    assert(leases.resolve(&a,id,valid,resolved)==Status::ok&&resolved==node);
    assert(leases.resolve(&b,id,valid,resolved)==Status::invalid_receiver);
    GraphValue graph{};auto graph_guard=[](const Doc*,const GraphValue& g){return g.id==2;};
    assert(leases.resolve(&a,id,graph_guard,graph)==Status::invalid_receiver);
    ResourceValue graph_id{};
    assert(leases.issue(&a,GraphValue{2},graph_guard,graph_id)==Status::ok);
    assert(leases.resolve(&a,graph_id,graph_guard,graph)==Status::ok&&graph.id==2);
    std::thread other([&]{assert(leases.invalidate(&a)==Status::invalid_receiver);});other.join();
    assert(leases.invalidate(&a)==Status::ok);
    assert(leases.resolve(&a,id,valid,resolved)==Status::invalid_receiver);
    ResourceValue newer{};
    assert(leases.issue(&a,node,valid,newer)==Status::ok&&newer.id>graph_id.id);
    assert(leases.invalidate(&a)==Status::ok);Node::Free(node);
    // Uncertain adoption must not double-free host-owned resource.
    assert(Factory::invoke([](int){return true;},adopt,[](Node*,ResourceValue&){return false;},id,1)==Status::failed);
    assert(!id.id&&Node::live==1);Node::Free(node);
    using Owned=omni::OwnedResource<Node,&Node::Free>;
    ResourceLeases<Doc,Owned,GraphValue> mixed(&a);
    const auto detached=[](const Doc*,const Owned& v){return bool(v);};
    ResourceValue own;
    assert(mixed.issue(&a,Factory::allocate(9),detached,own)==Status::ok&&mixed.holds<Owned>(&a));
    assert(mixed.inspect<Owned>(&a,own,detached,[](const Owned& v){return v.get()->value==9;})==Status::ok);
    std::optional<Owned> extracted;
    assert(mixed.take(&b,own,detached,extracted)==Status::invalid_receiver&&!extracted);
    assert(mixed.take(&a,own,detached,extracted)==Status::ok&&extracted&&*extracted);
    assert(mixed.take(&a,own,detached,extracted)==Status::invalid_receiver&&!mixed.holds<Owned>(&a));
    assert(mixed.invalidate(&a)==Status::ok&&Node::live==1);
    extracted.reset();assert(Node::live==0);
    assert(mixed.issue(&a,Factory::allocate(3),detached,own)==Status::ok);
    assert(mixed.invalidate(&a)==Status::ok&&Node::live==0);
    struct Tree {Tree* next=nullptr;Tree* child=nullptr;};
    Tree first,second,child,foreign;first.next=&second;second.child=&child;
    auto next=[](Tree* n){return n->next;};auto down=[](Tree* n){return n->child;};
    MembershipPath<Tree> path;
    assert(MembershipPath<Tree>::locate(&first,&child,next,down,path));
    assert(path.resolve(&first,next,down)==&child);
    second.child=&foreign;foreign.child=&child;
    assert(!path.resolve(&first,next,down));
    second.child=&child;first.next=&foreign;foreign.next=&second;
    assert(!path.resolve(&first,next,down));
    assert(MembershipPath<Tree>::locate(&first,&child,next,down,path));
    assert(path.resolve(&first,next,down)==&child);
    // Invalid traversals cannot be mistaken for an absent branch.
    first.child=&first;
    assert(!MembershipPath<Tree>::locate(&first,&child,next,down,path)&&path.indexes.empty());
    using namespace omni::typed_wire;
    std::array<std::uint8_t,44> raw{};put(raw,0,0x3330424f,4);put(raw,4,1,4);put(raw,24,42,4);
    raw[28]=3;raw[32]=5;raw[33]=1;raw[34]=6;put(raw,35,0x80000001,4);raw[39]=7;put(raw,40,2,2);raw[42]='i';raw[43]='d';
    Request request;assert(decode(raw,request));
    assert(std::get<bool>(request.arguments[0])&&std::get<ResourceValue>(request.arguments[1]).id==0x80000001);
    assert(std::get<TextValue>(request.arguments[2]).value=="id");
    Response out;
    assert(owner_exchange(raw,[](const Request&,Result& result){result=TextValue{"node.path"};return Status::ok;},out));
    assert(out.bytes[29]==7&&out.size==43);
    assert(owner_exchange(raw,[](const Request&,Result& result){result=VoidValue{};return Status::ok;},out));
    assert(out.bytes[29]==8&&out.size==32);
    omni::native_call::FlaggedLinks links;links.count=2;links.flag_count=3;links.default_flags=1;
    links.ids[0]=2;links.ids[1]=3;links.flags[0]=5;links.flags[1]=-1;
    assert(omni::native_call::valid_links(links));
    assert(owner_exchange(raw,[&](const Request&,Result& result){result=links;return Status::ok;},out));
    assert(out.bytes[29]==13&&valid_result_payload(std::span<const std::uint8_t>(out.bytes.data(),out.size)));
    std::size_t offset=32;omni::native_call::FlaggedLinks roundtrip;
    assert(read_links(std::span<const std::uint8_t>(out.bytes.data(),out.size),offset,roundtrip)&&omni::native_call::same_links(links,roundtrip));
    roundtrip.ids[1]=2;assert(!omni::native_call::valid_links(roundtrip));
    raw[33]=2;assert(!decode(raw,request));
}
