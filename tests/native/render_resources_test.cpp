#include <cassert>
#include <string>
namespace maxon {using String=std::string;}
struct BaseDocument;
struct BaseList2D {
    BaseDocument* doc=nullptr;
    int type=1;
    std::string name;
    int GetType(){return type;}
    std::string GetName(){return name;}
    BaseDocument* GetDocument(){return doc;}
};
struct BaseVideoPost:BaseList2D {
    BaseVideoPost* next=nullptr;
    BaseVideoPost* GetNext(){return next;}
};
struct RenderData:BaseList2D {
    BaseVideoPost* first=nullptr;
    BaseVideoPost* GetFirstVideoPost(){return first;}
};
struct BaseDocument {
    RenderData root;
    BaseDocument(){root.doc=this;}
    RenderData* GetActiveRenderData(){return &root;}
};
#include "omni_render_resources.h"
int main(){
    omni::external::RenderResources leases;
    BaseDocument original,loaded;
    BaseVideoPost a,b,c;
    original.root.first=&a;
    a.next=&b;
    a.doc=b.doc=&original;
    loaded.root.first=&c;
    c.doc=&loaded;
    unsigned settings,first,second,end;
    assert(leases.issue(&original,0,settings)&&leases.settings(settings));
    assert(leases.issue(&original,settings,first)&&leases.resolve(&original,first)==&a);
    assert(leases.issue(&original,first,second)&&leases.resolve(&original,second)==&b);
    assert(leases.issue(&original,second,end)&&end==0);
    assert(!leases.resolve(&loaded,first)&&leases.resolve(&loaded,first,true)==&c);
    c.type=4;
    assert(!leases.resolve(&loaded,first,true));
    original.root.first=&b;
    assert(!leases.resolve(&original,first));
    b.next=&b;
    assert(!leases.issue(&original,settings,end));
}
