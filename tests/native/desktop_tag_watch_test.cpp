#include <algorithm>
#include <cassert>
#include <cstddef>
#include <vector>
namespace cinema {
using UInt32=unsigned;
namespace DIRTYFLAGS {enum Type {DATA};}
struct BaseDocument{};
struct BaseObject;
struct BaseTag {
    BaseTag* next=nullptr;BaseObject* owner=nullptr;unsigned dirty=0;double parameter=0.;
    BaseTag* GetNext(){return next;}
    BaseObject* GetObject(){return owner;}
    unsigned GetDirty(DIRTYFLAGS::Type){return dirty;}
};
struct BaseObject {BaseTag* first=nullptr;BaseTag* GetFirstTag(){return first;}};
struct BaseLink {
    BaseTag* target=nullptr;
    static inline bool fail=false;static inline unsigned live=0;
    static BaseLink* Alloc(){if(fail)return nullptr;++live;return new BaseLink;}
    static void Free(BaseLink*& p){if(p){--live;delete p;p=nullptr;}}
    void SetLink(BaseTag* p){target=p;}
    BaseTag* GetLink(BaseDocument*){return target;}
};
}
namespace omni::desktop {using namespace cinema;}
#define GetObject GetObjectW // reproduce the Windows SDK include order
#include "omni_desktop_tag_watch.h"
int main(){
    using namespace cinema;
    BaseDocument doc;BaseObject object;BaseTag a,b;
    a.owner=b.owner=&object;a.next=&b;object.first=&a;
    omni::desktop::TagWatch watch;std::size_t budget=2;
    assert(watch.capture(&object,budget)&&budget==0&&watch.unchanged(&object,&doc));
    ++b.dirty;assert(!watch.unchanged(&object,&doc));--b.dirty;
    a.next=nullptr;assert(!watch.unchanged(&object,&doc));a.next=&b;
    BaseTag replacement;replacement.owner=&object;a.next=&replacement;
    assert(!watch.unchanged(&object,&doc));a.next=&b;
    budget=1;assert(!watch.capture(&object,budget)&&BaseLink::live==0);
    b.next=&a;budget=4;assert(!watch.capture(&object,budget)&&BaseLink::live==0);b.next=nullptr;
    BaseLink::fail=true;budget=4;assert(!watch.capture(&object,budget));BaseLink::fail=false;
    budget=4;assert(watch.capture(&object,budget));watch.clear();assert(BaseLink::live==0);
    auto observe=[](BaseTag* tag,auto& out){out.push_back(tag->parameter);return true;};
    budget=4;assert(watch.capture(&object,budget,observe)&&watch.unchanged(&object,&doc,observe));
    b.parameter=1.;assert(!watch.unchanged(&object,&doc,observe));b.parameter=0.;
    assert(watch.unchanged(&object,&doc,observe));
    assert(!watch.unchanged(&object,&doc,[](BaseTag*,auto&){return false;}));
    assert(!watch.unchanged(&object,&doc,[](BaseTag* tag,auto& out){out.push_back(tag->parameter);++tag->dirty;return true;}));
    budget=4;assert(!watch.capture(&object,budget,[](BaseTag*,auto&){return false;})&&BaseLink::live==0);
}
