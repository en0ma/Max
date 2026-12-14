#include "omni_container_snapshot.h"
#include <cassert>
#include <iostream>
#include <vector>
struct Container;
struct Entry { int id; omni::Value value; const Container* child=nullptr; };
struct Container { std::vector<Entry> entries; };
struct Access {
    using Container=::Container;
    const Entry* entry(const Container& c,std::size_t i) { return i<c.entries.size()?&c.entries[i]:nullptr; }
    int id(const Container& c,std::size_t i) { return c.entries[i].id; }
    int type(const Entry& e) { return static_cast<int>(e.value.kind); }
    omni::Value value(const Entry& e) { return e.value; }
    const Container* child(const Entry& e) { return e.child; }
};
int main() {
    using namespace omni;
    const char text[]={'a','\0',static_cast<char>(0xc3),static_cast<char>(0xa9)};
    auto s=text_value(text,sizeof(text));
    assert(s.kind==ValueKind::text && s.text_size==4 && s.text[1]=='\0');
    assert(text_value(nullptr,0).kind==ValueKind::text);
    assert(text_value(nullptr,1).kind==ValueKind::encoding_failed);
    char large[257]{};
    assert(text_value(large,sizeof(large)).kind==ValueKind::text_too_long);
    Value group; group.kind=ValueKind::container;
    Container nested{{{7,integer_value(42,false)}}};
    Container root{{{1,s},{1,group,&nested}}};
    auto snap=observe_container<Access>(&root);
    assert(snap.status==ContainerStatus::complete && snap.count==3);
    assert(snap.rows[0].id==snap.rows[1].id && snap.rows[2].parent==1);
    assert(snap.rows[2].value.integer==42);
    Container cycle;
    cycle.entries.push_back({1,group,&cycle});
    assert(observe_container<Access>(&cycle).status==ContainerStatus::truncated);
    Container many;
    many.entries.resize(65,{1,s});
    snap=observe_container<Access>(&many);
    assert(snap.status==ContainerStatus::truncated && snap.count==64);
    std::cout<<"Container/text fixture passed: explicit length, duplicate IDs, hierarchy, bounded depth and size\n";
}
