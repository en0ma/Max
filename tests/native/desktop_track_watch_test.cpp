#include <algorithm>
#include <cassert>
#include <cstddef>
#include <vector>
namespace cinema {
using UInt32=unsigned;
namespace DIRTYFLAGS {enum Type {DATA};}
struct BaseDocument{};
struct CTrack;
struct BaseList2D {CTrack* first=nullptr;CTrack* GetFirstCTrack(){return first;}};
struct CTrack {
    CTrack* next=nullptr;BaseList2D* owner=nullptr;unsigned dirty=0;double value=1.;bool valid=true;
    CTrack* GetNext(){return next;}
    BaseList2D* GetObject(){return owner;}
    unsigned GetDirty(DIRTYFLAGS::Type){return dirty;}
};
struct BaseLink {
    void* target=nullptr;static inline unsigned live=0;
    static BaseLink* Alloc(){++live;return new BaseLink;}
    static void Free(BaseLink*& p){if(p){--live;delete p;p=nullptr;}}
    void SetLink(void* p){target=p;}
    void* GetLink(BaseDocument*){return target;}
};
}
namespace omni::curve_observation {
struct Track {double value=0;bool equal(const Track& other)const{return value==other.value;}};
inline bool collect(cinema::CTrack* track,Track& snapshot,std::size_t& budget){
    if(!budget||!track->valid)return false;
    --budget;snapshot.value=track->value;return true;
}
}
namespace omni::desktop {using namespace cinema;}
#include "omni_desktop_track_watch.h"
int main(){
    using namespace cinema;
    BaseDocument doc;BaseList2D root;CTrack a,b;a.owner=b.owner=&root;root.first=&a;a.next=&b;
    omni::desktop::TrackWatch watch;std::size_t count=4,keys=4;
    assert(watch.capture(&root,count,keys)&&count==2&&keys==2);
    keys=4;assert(watch.unchanged(&root,&doc,keys));
    b.value=2;keys=4;assert(!watch.unchanged(&root,&doc,keys));b.value=1;
    ++b.dirty;keys=4;assert(!watch.unchanged(&root,&doc,keys));--b.dirty;
    a.next=nullptr;keys=4;assert(!watch.unchanged(&root,&doc,keys));a.next=&b;
    count=4;keys=1;assert(!watch.capture(&root,count,keys)&&BaseLink::live==0);
    b.next=&a;count=4;keys=4;assert(!watch.capture(&root,count,keys)&&BaseLink::live==0);b.next=nullptr;
    b.valid=false;count=4;keys=4;assert(!watch.capture(&root,count,keys));b.valid=true;
}
