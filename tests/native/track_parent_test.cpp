#include <cassert>
#include <cstdint>
#include <vector>
struct BaseShader;
struct BaseList2D {
    int document=1;
    BaseShader* first=nullptr;
    int GetDocument(){return document;}
    BaseShader* GetFirstShader(){return first;}
};
struct BaseShader:BaseList2D {
    BaseShader* child=nullptr;
    BaseShader* GetDown(){return child;}
    BaseShader* GetNext(){return nullptr;}
};
struct BaseTag:BaseList2D {
    BaseTag* next=nullptr;
    BaseTag* GetNext(){return next;}
};
struct Object:BaseList2D {
    BaseTag* tag=nullptr;
    BaseTag* GetFirstTag(){return tag;}
};
struct Scope {
    struct Entry {BaseList2D* node;Object* object;void* material;unsigned parent,id;};
    std::vector<Entry> entries;
    const Entry* get(unsigned id)const{
        for(const auto& e:entries)if(e.id==id)return &e;
        return nullptr;
    }
};
#include "omni_track_parent.h"
int main(){
    using omni::external::TrackParent;
    Object root;
    BaseShader a,b,replacement;
    root.first=&a;
    a.child=replacement.child=&b;
    Scope scene{{{&root,&root,nullptr,0,1}}};
    TrackParent p;
    p.root=1;p.id=10;
    assert(p.shader.locate(&a,&b,p.next_shader,p.child_shader,p.shader));
    auto live=scene;
    assert(p.append(live)&&live.get(10)->node==&b&&!p.append(live));
    root.first=&replacement;
    assert(!p.append(scene));
    root.first=&a;b.document=2;
    assert(!p.append(scene));
    BaseTag first,second;
    first.next=&second;
    root.tag=&first;
    TrackParent t;
    t.root=1;t.id=11;
    assert(t.tag.locate(root.tag,&second,t.next_tag,t.no_child,t.tag));
    live=scene;
    assert(t.append(live)&&live.get(11)->node==&second);
    root.tag=&second;
    assert(!t.append(scene));
}
