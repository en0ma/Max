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
struct MultipassObject:BaseList2D {
    MultipassObject* next=nullptr;
    MultipassObject* GetNext(){return next;}
};
struct RenderData:BaseList2D {
    MultipassObject* pass=nullptr;
    MultipassObject* GetFirstMultipass(){return pass;}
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
    MultipassObject x,y,z;
    original.root.pass=&x;x.next=&y;x.doc=y.doc=&original;
    loaded.root.pass=&z;z.doc=&loaded;
    unsigned pass,next;
    assert(leases.issue(&original,settings,pass,true)&&pass!=first);
    assert(leases.resolve(&original,pass)==&x&&leases.resolve(&loaded,pass,true)==&z);
    assert(!leases.resolve(&loaded,pass)&&!leases.issue(&original,pass,next));
    assert(!leases.issue(&original,first,next,true));
    assert(leases.issue(&original,pass,next,true)&&leases.resolve(&original,next)==&y);
    assert(leases.issue(&original,next,end,true)&&!end);
    z.name="changed";
    assert(!leases.resolve(&loaded,pass,true));
    y.next=&x;
    assert(!leases.resolve(&original,pass));
    auto lookup=[](BaseDocument* doc,int take,bool effective,int& source)->RenderData*{
        if(take!=2)return nullptr;
        if(!effective){source=-2;return nullptr;}
        source=doc->root.type;return &doc->root;
    };
    unsigned inherited;
    assert(leases.issue(&original,0,inherited,false,lookup,2,false)&&!inherited);
    assert(!leases.issue(&original,0,inherited,false,lookup,3,false));
    assert(leases.issue(&original,0,inherited,false,lookup,2,true)&&inherited!=settings);
    assert(leases.resolve(&loaded,inherited,true)==&loaded.root);
    unsigned post;
    assert(leases.issue(&original,inherited,post)&&post!=first);
    loaded.root.type=2;
    assert(!leases.resolve(&loaded,post,true));
    loaded.root.type=1;
    c.type=4;
    assert(!leases.resolve(&loaded,first,true));
    original.root.first=&b;
    assert(!leases.resolve(&original,first));
    b.next=&b;
    assert(!leases.issue(&original,settings,end));
}
