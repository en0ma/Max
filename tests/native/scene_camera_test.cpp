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
struct Draw {
    Object* current=nullptr;
    bool accept=true;
    Object* GetSceneCamera(BaseDocument*){return current;}
    void SetSceneCamera(Object* camera){if(accept)current=camera;}
};
struct BaseDocument {
    Draw draw;
    Draw* GetRenderBaseDraw(){return &draw;}
};
namespace omni::external {
using native_call::Status;
struct Scope {
    struct Element {Object* object;};
    Element entries[3];
    const Element* get(unsigned id)const{return id&&id<=3?&entries[id-1]:nullptr;}
    unsigned identity(Object* object)const{
        for(unsigned i=0;i<3;++i)if(entries[i].object==object)return i+1;
        return 0;
    }
};
}
#include "omni_scene_camera.h"
int main(){
    using namespace omni::external;
    BaseDocument first,second;
    Object a{&first,Ocamera},b{&first,Ocamera},light{&first,2},clone{&second,Ocamera};
    Scope scope{{{&a},{&b},{&light}}},loaded{{{&a},{&clone},{&light}}};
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
