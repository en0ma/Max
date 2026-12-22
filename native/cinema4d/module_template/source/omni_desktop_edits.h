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
    if(policy.action==Action::allocate_tag)
        return request.count==1&&valid_arg<TextValue>(request.arguments[0])&&tag_type(std::get<TextValue>(request.arguments[0]).value);
    if(policy.action==Action::mesh){
        if((request.count!=4&&request.count!=6)||!valid_arg<std::int32_t>(request.arguments[0])||
           !valid_arg<std::int32_t>(request.arguments[1]))return false;
        const auto points=std::get<std::int32_t>(request.arguments[0]),faces=std::get<std::int32_t>(request.arguments[1]);
        return points>=3&&points<=4096&&faces>=1&&faces<=4096;
    }
    if(policy.action==Action::allocate_track){
        if((request.count!=1&&request.count!=2)||!valid_arg<TextValue>(request.arguments[0]))return false;
        if(request.count==2&&(!valid_arg<std::int32_t>(request.arguments[1])||std::get<std::int32_t>(request.arguments[1])<0||
           std::get<std::int32_t>(request.arguments[1])>2))return false;
    }
    if(policy.action==Action::allocate_spline){
        if(request.receiver!=0x7fffffffu||request.count<2||request.count>4||
           !valid_arg<RealBuffer>(request.arguments[0])||!valid_arg<TextValue>(request.arguments[1]))return false;
    }
    if(policy.action==Action::modeling){
        if(!request.receiver||request.receiver>9999||request.count!=4||
           !valid_arg<TextValue>(request.arguments[0])||!modeling_command(std::get<TextValue>(request.arguments[0]).value))return false;
    }
    if(policy.action==Action::geometry_change&&(!request.receiver||request.receiver>9999))return false;
    if(policy.action==Action::track_change){
        if(request.receiver<=0x34000000u||request.receiver>=0x38000000u)return false;
    }
    const bool rig_receiver=request.receiver>0x20000000u&&request.receiver<0x30000000u;
    if(policy.action==Action::weight_change)return rig_receiver;
    if(policy.action==Action::weight_maps)return rig_receiver&&
        (request.count==2||(request.count==3&&valid_arg<bool>(request.arguments[2])))&&
        valid_arg<IndexBuffer>(request.arguments[0])&&valid_arg<RealBuffer>(request.arguments[1]);
    if(policy.action==Action::timeline)
        return request.receiver==0x7fffffffu&&request.count==1&&valid_arg<double>(request.arguments[0]);
    if(policy.action==Action::rig_message){
        if(!rig_receiver||(request.count!=3&&request.count!=6)||!valid_arg<TextValue>(request.arguments[0])||
           std::get<TextValue>(request.arguments[0]).value!="MSG_DESCRIPTION_COMMAND"||!valid_arg<TextValue>(request.arguments[1])||
           !valid_arg<std::int32_t>(request.arguments[2]))return false;
        const auto action=std::get<std::int32_t>(request.arguments[2]);
        return request.count==3?(action==1||action==2):action==3&&valid_arg<ResourceArray>(request.arguments[3])&&
            valid_arg<IndexBuffer>(request.arguments[4])&&valid_arg<RealBuffer>(request.arguments[5]);
    }
    if((policy.action==Action::describe||policy.action==Action::parameter_read||policy.action==Action::parameter_change)&&rig_receiver){
        if(policy.action!=Action::parameter_change)return true;
        if(request.count<4||!valid_arg<TextValue>(request.arguments[0])||!valid_arg<std::int32_t>(request.arguments[2])||
           std::get<std::int32_t>(request.arguments[2])!=0)return false;
        if(request.count==5)return valid_arg<ResourceArray>(request.arguments[1])&&valid_arg<IndexBuffer>(request.arguments[3])&&valid_arg<RealBuffer>(request.arguments[4]);
        if(request.count!=4)return false;
        const auto& prior=request.arguments[1];const auto& after=request.arguments[3];
        const bool before_link=valid_arg<ResourceValue>(prior)||valid_arg<NullValue>(prior);
        const bool after_link=valid_arg<ResourceValue>(after)||valid_arg<NullValue>(after);
        if(before_link||after_link)return before_link&&after_link;
        return (valid_arg<bool>(prior)&&valid_arg<bool>(after))||(valid_arg<double>(prior)&&valid_arg<double>(after))||
            (valid_arg<VectorValue>(prior)&&valid_arg<VectorValue>(after))||
            (valid_arg<std::int32_t>(prior)&&(valid_arg<std::int32_t>(after)||valid_arg<TextValue>(after)));
    }
    if(policy.action==Action::track_root||policy.action==Action::allocate_track||policy.action==Action::describe||policy.action==Action::parameter_read||policy.action==Action::parameter_change){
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
// Conversions author detached resources on scratch documents. The attached
// source is independently verified unchanged; insertion owns the NEWOBJ Undo.
inline bool changes_document(const Policy& policy,const typed_wire::Request& request){
    if(policy.action==Action::modeling)
        return !native_call::valid_arg<native_call::TextValue>(request.arguments[0])||
            !detached_modeling_command(std::get<native_call::TextValue>(request.arguments[0]).value);
    return policy.action==Action::weight_change||policy.action==Action::weight_maps||policy.action==Action::change||policy.action==Action::parameter_change||
        policy.action==Action::texture_change||policy.action==Action::track_change||policy.action==Action::geometry_change||policy.action==Action::rig_message;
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
