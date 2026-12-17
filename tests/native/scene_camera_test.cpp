#include "omni_native_call.h"
#include <cassert>
constexpr int Ocamera=5;
struct BaseDocument;
struct Object {
    BaseDocument* doc;
    int kind;
    BaseDocument* GetDocument()const{return doc;}
    int GetType()const{return kind;}
};
using BaseObject=Object;
struct Draw {
    Object* editor=nullptr;
    Object* GetEditorCamera(){return editor;}
    Object* current=nullptr;
    bool accept=true;
    Object* GetSceneCamera(BaseDocument*){return current;}
    void SetSceneCamera(Object* camera){if(accept)current=camera;}
};
struct TakeData;
struct BaseTake {
    Object* camera=nullptr;
    BaseTake* child=nullptr;
    BaseTake* next=nullptr;
    BaseTake* parent=nullptr;
    BaseTake* GetUp(){return parent;}
    Object* GetEffectiveCamera(TakeData*,BaseTake*& origin){
        origin=camera?this:parent;
        return origin?origin->camera:nullptr;
    }
    BaseTake* GetDown(){return child;}
    BaseTake* GetNext(){return next;}
    Object* GetCamera(TakeData*){return camera;}
    void SetCamera(TakeData*,Object* value){camera=value;}
};
struct TakeData {
    BaseTake main;
    BaseTake* GetMainTake(){return &main;}
};
struct BaseDocument {
    TakeData data;
    TakeData* GetTakeData(){return &data;}
    Draw draw;
    Draw* GetRenderBaseDraw(){return &draw;}
};
namespace omni::external {
using native_call::Status;
struct Scope {
    bool collect(BaseDocument*,const Scope* prior){*this=*prior;return true;}
    bool same_members(const Scope&)const{return true;}
    struct Element {Object* object;};
    Element entries[3];
    const Element* get(unsigned id)const{return id&&id<=3?&entries[id-1]:nullptr;}
    unsigned identity(Object* object)const{
        for(unsigned i=0;i<3;++i)if(entries[i].object==object)return i+1;
        return 0;
    }
};
}
#include "omni_take_camera.h"
#include "omni_scene_camera.h"
int main(){
    using namespace omni::external;
    BaseDocument first,second;
    Object a{&first,Ocamera},b{&first,Ocamera},light{&first,2},clone{&second,Ocamera};
    Scope scope{{{&a},{&b},{&light}}},loaded{{{&a},{&clone},{&light}}};
    BaseTake child,sibling;
    first.data.main.child=&child;
    child.next=&sibling;
    TakeCameras takes;
    assert(takes.set(&first,scope,2,1)==Status::ok&&sibling.camera==&a);
    assert(takes.set(&first,scope,1,2)==Status::ok&&child.camera==&b&&takes.verify(&first,scope));
    assert(takes.set(&first,scope,1,3)==Status::invalid_arguments);
    assert(takes.set(&first,scope,3,1)==Status::invalid_arguments);
    assert(takes.set(&first,scope,1,0)==Status::ok&&!child.camera);
    child.parent=&first.data.main;
    first.draw.editor=&clone;
    assert(takes.set(&first,scope,0,TakeCameras::editor)==Status::ok);
    int source=-1;unsigned id=0;
    assert(TakeCameras::effective(&first,scope,1,source,id)&&source==0&&id==TakeCameras::editor);
    assert(TakeCameras::effective(&first,scope,2,source,id)&&source==2&&id==1);
    sibling.camera=&b;
    assert(!takes.verify(&first,scope));
    sibling.next=&child;
    assert(!TakeCameras::find(&first.data,1));
    SceneCamera camera;
    assert(camera.set(&first,scope,1)==Status::ok&&first.draw.current==&a);
    assert(camera.set(&first,scope,3)==Status::invalid_arguments);
    assert(camera.set(&first,scope,99)==Status::invalid_arguments);
    assert(camera.set(&second,loaded,1)==Status::invalid_arguments);
    assert(camera.set(&first,scope,2)==Status::ok&&camera.verify(&first,scope));
    assert(!camera.verify(&second,loaded));
    second.draw.current=&clone;
    assert(camera.verify(&second,loaded));
    assert(camera.set(&first,scope,0)==Status::ok&&!first.draw.current);
    first.draw.accept=false;
    assert(camera.set(&first,scope,2)==Status::failed);
}
