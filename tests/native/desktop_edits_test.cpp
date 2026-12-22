#include "omni_desktop_edits.h"
#include <cassert>
#include <vector>
using namespace omni;
struct Undo {
    std::vector<int> events;
    int failure=0;
    bool begin(){events.push_back(1);return failure!=1;}
    bool before(){events.push_back(2);return failure!=2;}
    bool after(const native_call::Result&){events.push_back(4);return failure!=4;}
    bool end(){events.push_back(5);return failure!=5;}
    void publish(){events.push_back(6);}
};
int main(){
    using namespace desktop;using namespace native_call;
    Result out=ResourceValue{1};
    for(bool change:{false,true}){
        Undo undo;
        assert(undo_edit(undo,change,[&]{undo.events.push_back(3);return Status::ok;},out)==Status::ok);
        assert(undo.events==(change?std::vector<int>{1,2,3,5,6}:std::vector<int>{1,3,4,5,6}));
        for(int fail:{1,2,3,4,5}){
            if((fail==2&&!change)||(fail==4&&change))continue;
            Undo broken;broken.failure=fail;
            const auto status=undo_edit(broken,change,[&]{broken.events.push_back(3);return fail==3?Status::failed:Status::ok;},out);
            assert(status==Status::failed&&broken.events.back()!=6);
            if(fail!=1)assert(broken.events.back()==5);
            if(fail==2)assert(broken.events==std::vector<int>({1,2,5}));
        }
    }
    Undo thrown;
    assert(undo_edit(thrown,true,[&]() -> Status {thrown.events.push_back(3);throw 1;},out)==Status::failed);
    assert(thrown.events==std::vector<int>({1,2,3,5}));
    typed_wire::Request request{};request.count=1;request.receiver=1;
    const Policy material{"",Action::allocate_material},tag{"",Action::allocate_tag},parameter{"",Action::parameter_change};
    request.arguments[0]=TextValue{"Mmaterial"};assert(edit_arguments(material,request));
    request.arguments[0]=std::int32_t{5703};assert(!edit_arguments(material,request));
    request.arguments[0]=TextValue{"Ttexture"};assert(edit_arguments(tag,request));
    request.arguments[0]=TextValue{"Tweights"};assert(edit_arguments(tag,request));
    request.arguments[0]=TextValue{"Trigidbody"};assert(!edit_arguments(tag,request));
    const Policy weights{"",Action::weight_change},maps{"",Action::weight_maps};
    assert(!edit_arguments(weights,request));
    request.receiver=0x20000001;
    assert(edit_arguments(weights,request)&&changes_document(weights,request));
    assert(!edit_arguments(maps,request));
    request.count=2;request.arguments[0]=IndexBuffer{{1,2,3,0,0}};request.arguments[1]=RealBuffer{{0.,0.,0.,1.,0.,1.}};
    assert(edit_arguments(maps,request)&&changes_document(maps,request));
    request.count=3;request.arguments[2]=true;assert(edit_arguments(maps,request));
    request.arguments[2]=std::int32_t{1};assert(!edit_arguments(maps,request));
    request.receiver=1;
    request.count=3;request.arguments[0]=TextValue{"1000:19:0"};request.arguments[2]=std::int32_t{0};
    for(const Scalar& value:{Scalar{true},Scalar{std::int32_t{2}},Scalar{1.25},Scalar{VectorValue{1.,.5,0.}},Scalar{Utf8Value{"color"}}}){
        request.arguments[1]=value;assert(edit_arguments(parameter,request));
    }
    request.arguments[1]=ResourceValue{2};assert(!edit_arguments(parameter,request));
    request.arguments[1]=1.;request.receiver=0x20000001;assert(!edit_arguments(parameter,request));
    request.receiver=1;request.arguments[2]=std::int32_t{1};assert(!edit_arguments(parameter,request));
    request.count=1;request.arguments[0]=TextValue{"Tcaconstraint"};assert(edit_arguments(tag,request));
    request.arguments[0]=TextValue{"Tcaik"};assert(edit_arguments(tag,request));
    request.receiver=0x20000001;request.count=4;request.arguments[0]=TextValue{"7777:133:0"};request.arguments[1]=NullValue{};
    request.arguments[2]=std::int32_t{0};request.arguments[3]=ResourceValue{2};assert(edit_arguments(parameter,request));
    request.count=3;assert(!edit_arguments(parameter,request));
    request.count=4;request.arguments[1]=true;request.arguments[3]=false;assert(edit_arguments(parameter,request));
    request.arguments[3]=1.;assert(!edit_arguments(parameter,request));
    const Policy message{"",Action::rig_message},timeline{"",Action::timeline};
    request.count=3;request.arguments[0]=TextValue{"MSG_DESCRIPTION_COMMAND"};request.arguments[1]=TextValue{"123:8:0"};
    request.arguments[2]=std::int32_t{1};assert(edit_arguments(message,request)&&changes_document(message,request));
    request.count=2;assert(!edit_arguments(message,request));request.count=3;request.arguments[2]=std::int32_t{3};assert(!edit_arguments(message,request));
    request.receiver=1;request.count=1;request.arguments[0]=.5;assert(!edit_arguments(timeline,request));
    request.receiver=0x7fffffffu;assert(edit_arguments(timeline,request)&&!changes_document(timeline,request));
    assert(read_action(Action::read)&&read_action(Action::parameter_read)&&!read_action(Action::timeline)&&!read_action(Action::rig_message));
    const Policy mesh{"",Action::mesh},track{"",Action::allocate_track},key{"",Action::track_change};
    request.count=4;request.receiver=1;
    request.arguments[0]=std::int32_t{768};request.arguments[1]=std::int32_t{768};
    assert(edit_arguments(mesh,request));
    request.arguments[0]=std::int32_t{4097};assert(!edit_arguments(mesh,request));
    request.arguments[0]=std::int32_t{2};assert(!edit_arguments(mesh,request));
    request.count=2;request.arguments[0]=TextValue{"903:23:0"};request.arguments[1]=std::int32_t{2};
    assert(edit_arguments(track,request));
    request.arguments[1]=std::int32_t{3};assert(!edit_arguments(track,request));
    request.arguments[1]=std::int32_t{0};request.receiver=0x20000001;assert(!edit_arguments(track,request));
    request.receiver=0x34000001;assert(edit_arguments(key,request));
    request.receiver=0x34000000;assert(!edit_arguments(key,request));
    request.receiver=0x38000000;assert(!edit_arguments(key,request));
    request.count=1;request.arguments[0]=TextValue{"Tphong"};assert(edit_arguments(tag,request));

    const Policy modeling{"",Action::modeling},geometry{"",Action::geometry_change};
    request.receiver=1;request.count=4;request.arguments[0]=TextValue{"MCOMMAND_TRIANGULATE"};
    assert(edit_arguments(modeling,request));
    assert(changes_document(modeling,request));
    for(const auto name:{"MCOMMAND_MAKEEDITABLE","MCOMMAND_CURRENTSTATETOOBJECT","MCOMMAND_JOIN","MCOMMAND_SPLIT"}){
        request.arguments[0]=TextValue{name};assert(edit_arguments(modeling,request));
        assert(!changes_document(modeling,request));
    }
    request.arguments[0]=TextValue{"MCOMMAND_JOIN"};assert(edit_arguments(modeling,request));
    request.arguments[0]=TextValue{"MCOMMAND_UNKNOWN"};assert(!edit_arguments(modeling,request));
    assert(edit_arguments(geometry,request));request.receiver=0x20000001;
    assert(!edit_arguments(geometry,request));

}
