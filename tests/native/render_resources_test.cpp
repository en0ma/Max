#include <cassert>
#include <string>
namespace maxon {using String=std::string;}
struct BaseDocument;
constexpr int Zmultipass=1,VPBUFFER_BLEND=90,MULTIPASSOBJECT_DIFFUSE=91,MULTIPASSOBJECT_SHADOW=92,DA_LONG=15;
struct BaseList2D {
    BaseDocument* doc=nullptr;
    BaseList2D* child=nullptr;
    BaseList2D* GetDown(){return child;}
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
    struct Flag {
        int type=DA_LONG,value=0;
        int GetType()const{return type;}
        int GetInt32()const{return value;}
    } diffuse,shadow;
    const Flag* GetDataPointer(int id)const{return id==MULTIPASSOBJECT_DIFFUSE?&diffuse:&shadow;}
    bool GetBool(int id,bool)const{return GetDataPointer(id)->value!=0;}
    int kind=0;
    MultipassObject& GetDataInstanceRef(){return *this;}
    int GetInt32(int){return kind;}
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
constexpr int MULTIPASSOBJECT_TYPE=42;
#include "omni_pass_order.h"
void output_test(){
    omni::external::PassOrder order;
    BaseDocument doc,reopen;
    MultipassObject first,second,copy,other;
    first.doc=second.doc=&doc;copy.doc=other.doc=&reopen;
    first.kind=copy.kind=1;second.kind=other.kind=2;
    doc.root.pass=&first;reopen.root.pass=&copy;
    MultipassObject* tail=nullptr;
    assert(!order.prepare(&doc.root,tail,false,0));
    assert(!order.prepare(&doc.root,tail,true,1));
    assert(order.prepare(&doc.root,tail,true,2)&&tail==&first);
    first.next=&second;
    assert(order.finish(&doc.root,&second,2)&&!order.verify(&reopen.root));
    copy.next=&other;
    assert(order.verify(&reopen.root));
    other.kind=3;assert(!order.verify(&reopen.root));
    first.child=&second;assert(!order.verify(&doc.root));first.child=nullptr;
    assert(order.prepare(&doc.root,tail,false,0)&&tail==&second);
    first.next=nullptr;
    assert(order.finish(&doc.root,nullptr,0)&&!order.prepare(&doc.root,tail,false,0));
}
void nested_output_test(){
    omni::external::PassOrder order;
    BaseDocument doc,reopened;
    MultipassObject folder,existing,newLayer,top,copyFolder,copyExisting,copyLayer,copyTop;
    for(auto* p:{&folder,&existing,&newLayer,&top})p->doc=&doc;
    for(auto* p:{&copyFolder,&copyExisting,&copyLayer,&copyTop})p->doc=&reopened;
    folder.kind=copyFolder.kind=10;existing.kind=copyExisting.kind=11;
    newLayer.kind=copyLayer.kind=12;top.kind=copyTop.kind=13;
    doc.root.pass=&folder;folder.child=&existing;folder.next=&top;
    reopened.root.pass=&copyFolder;copyFolder.child=&copyExisting;copyFolder.next=&copyTop;
    MultipassObject* tail=nullptr;
    assert(!order.prepare(&doc.root,tail,true,11,&folder));
    assert(!order.prepare(&doc.root,tail,true,12,&copyFolder));
    assert(order.prepare(&doc.root,tail,true,12,&folder)&&tail==&existing);
    existing.next=&newLayer;
    assert(order.finish(&doc.root,&newLayer,12)&&!order.verify(&reopened.root));
    copyExisting.next=&copyLayer;
    assert(order.verify(&reopened.root));
    // Altering a distant sibling or moving a child is detected.
    top.kind=14;assert(!order.verify(&doc.root));top.kind=13;
    copyFolder.child=&copyLayer;assert(!order.verify(&reopened.root));copyFolder.child=&copyExisting;
    newLayer.child=&top;assert(!order.prepare(&doc.root,tail,false,0));newLayer.child=nullptr;
    assert(order.prepare(&doc.root,tail,false,0)&&tail==&newLayer);
    existing.next=nullptr;
    assert(order.finish(&doc.root,nullptr,0)&&!order.prepare(&doc.root,tail,false,0));
    MultipassObject appended;appended.doc=&doc;appended.kind=15;
    assert(order.prepare(&doc.root,tail,true,15)&&tail==&top);
    top.next=&appended;assert(order.finish(&doc.root,&appended,15));
}
void created_folder_test(){
    omni::external::PassOrder order;
    BaseDocument doc;
    MultipassObject folder,layer;
    folder.doc=layer.doc=&doc;folder.kind=20;layer.kind=21;
    MultipassObject* tail=nullptr;
    assert(order.prepare(&doc.root,tail,true,20)&&!tail);
    doc.root.pass=&folder;
    assert(order.finish(&doc.root,&folder,20));
    assert(order.prepare(&doc.root,tail,true,21,&folder)&&!tail);
    folder.child=&layer;
    assert(order.finish(&doc.root,&layer,21));
    assert(order.prepare(&doc.root,tail,false,0)&&tail==&layer);
    folder.child=nullptr;
    assert(order.finish(&doc.root,nullptr,0));
    assert(order.prepare(&doc.root,tail,false,0)&&tail==&folder);
    doc.root.pass=nullptr;
    assert(order.finish(&doc.root,nullptr,0));
}
void blend_test(){
    using namespace omni::external;
    BaseDocument doc,loaded;
    MultipassObject pass,other,copy,sibling;
    pass.doc=other.doc=&doc;copy.doc=sibling.doc=&loaded;
    pass.kind=copy.kind=VPBUFFER_BLEND;pass.diffuse.value=copy.diffuse.value=1;
    doc.root.pass=&pass;loaded.root.pass=&copy;
    pass.next=&other;copy.next=&sibling;
    PassOrder order;PassOrder::Item state{};
    assert(!order.blend(&doc.root,&copy,state,true));
    assert(!order.blend(&doc.root,&other,state,true));
    other.kind=VPBUFFER_BLEND;assert(!order.blend(&doc.root,&pass,state,true));other.kind=0;
    pass.shadow.type=99;assert(!order.blend(&doc.root,&pass,state,true));pass.shadow.type=DA_LONG;
    pass.shadow.value=2;assert(!order.blend(&doc.root,&pass,state,true));pass.shadow.value=0;
    assert(order.blend(&doc.root,&pass,state,true)&&state.diffuse&&!state.shadow);
    pass.shadow.value=1;
    assert(order.finish_blend(&doc.root,&pass,MULTIPASSOBJECT_SHADOW,true));
    assert(!order.verify(&loaded.root));copy.shadow.value=1;assert(order.verify(&loaded.root));
    copy.diffuse.value=0;assert(!order.verify(&loaded.root));
    pass.shadow.value=0;assert(!order.blend(&doc.root,&pass,state,true));
    pass.shadow.value=1;assert(order.blend(&doc.root,&pass,state,true));
    pass.diffuse.value=0;other.name="modified";
    assert(!order.finish_blend(&doc.root,&pass,MULTIPASSOBJECT_DIFFUSE,false));
    PassOrder appended;MultipassObject* tail=nullptr;
    doc.root.pass=nullptr;pass.next=nullptr;
    assert(appended.prepare(&doc.root,tail,true,VPBUFFER_BLEND));
    doc.root.pass=&pass;
    assert(!appended.finish(&doc.root,&pass,VPBUFFER_BLEND));
}
int main(){
    blend_test();
    output_test();
    nested_output_test();
    created_folder_test();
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
    assert(leases.active_pass(pass)&&!leases.active_pass(first)&&!leases.active_pass(settings));
    assert(leases.resolve(&original,pass)==&x&&leases.resolve(&loaded,pass,true)==&z);
    assert(!leases.resolve(&loaded,pass)&&!leases.issue(&original,pass,next));
    assert(!leases.issue(&original,first,next,true));
    assert(leases.issue(&original,pass,next,true)&&leases.resolve(&original,next)==&y);
    assert(leases.issue(&original,next,end,true)&&!end);
    MultipassObject nested,peer,reopened;
    nested.doc=peer.doc=&original;reopened.doc=&loaded;
    x.child=&nested;nested.next=&peer;z.child=&reopened;
    unsigned sub;
    assert(leases.issue(&original,pass,sub,true,nullptr,-1,false,true));
    assert(!leases.active_pass(sub));
    assert(leases.resolve(&original,sub)==&nested&&leases.resolve(&loaded,sub,true)==&reopened);
    assert(leases.issue(&original,sub,end,true)&&leases.resolve(&original,end)==&peer);
    nested.child=&x;
    assert(!leases.issue(&original,sub,end,true,nullptr,-1,false,true));
    z.child=nullptr;
    assert(!leases.resolve(&loaded,sub,true));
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
    y.next=nullptr;
    unsigned via_take;
    assert(leases.issue(&original,inherited,via_take,true)&&!leases.active_pass(via_take));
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
