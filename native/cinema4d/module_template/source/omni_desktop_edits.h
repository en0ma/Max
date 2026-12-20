#pragma once
#include "omni_generated_desktop.h"
#include "omni_typed_wire.h"
namespace omni::desktop {
// Narrow desktop admission layered over the existing native owner's full
// argument, metadata, receiver, membership and independent value checks.
inline bool edit_arguments(const Policy& policy,const typed_wire::Request& request){
    using namespace native_call;
    const auto symbol=[&](std::string_view name){
        return request.count==1&&valid_arg<TextValue>(request.arguments[0])&&
            std::get<TextValue>(request.arguments[0]).value==name;
    };
    if(policy.action==Action::allocate)
        return request.count==1&&valid_arg<TextValue>(request.arguments[0])&&object_type(std::get<TextValue>(request.arguments[0]).value);
    if(policy.action==Action::allocate_material)return symbol("Mmaterial");
    if(policy.action==Action::allocate_tag)return symbol("Ttexture");
    if(policy.action==Action::describe||policy.action==Action::parameter_read||policy.action==Action::parameter_change){
        if(!request.receiver||request.receiver>9999)return false; // document-scoped objects/materials only
    }
    if(policy.action==Action::parameter_change){
        if(request.count!=3||!valid_arg<TextValue>(request.arguments[0])||
           !valid_arg<std::int32_t>(request.arguments[2])||std::get<std::int32_t>(request.arguments[2])!=0)return false;
        const auto& value=request.arguments[1];
        return valid_arg<bool>(value)||valid_arg<std::int32_t>(value)||valid_arg<double>(value)||
            valid_arg<VectorValue>(value)||valid_arg<TextValue>(value)||valid_arg<Utf8Value>(value);
    }
    return true;
}
// NEWOBJ Undo entries must follow verified insertion; CHANGE must precede
// invocation. Every successful StartUndo is paired, including failure paths.
template<class Undo,class Invoke>
native_call::Status undo_edit(Undo& undo,bool change,Invoke invoke,native_call::Result& out){
    using native_call::Status;
    if(!undo.begin())return Status::failed;
    Status result=Status::failed;
    try{
        if(!change||undo.before())result=invoke();
        if(result==Status::ok&&!change&&!undo.after(out))result=Status::failed;
    }catch(...){result=Status::failed;}
    try{if(!undo.end())result=Status::failed;}catch(...){result=Status::failed;}
    if(result==Status::ok){try{undo.publish();}catch(...){result=Status::failed;}}
    return result;
}
}
