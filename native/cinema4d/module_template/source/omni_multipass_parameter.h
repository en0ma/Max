#pragma once
namespace omni::external::multipass_parameter {
// The SDK documents GetParameter(MULTIPASSOBJECT_TYPE) independently of
// visible description enumeration. Admit exactly this read on a live render
// lease; do not broaden hidden-property discovery or writable parameters.
inline Status read(BaseList2D* node,bool render_lease,const typed_wire::Request& r,Result& out){
    if(!render_lease||!node||node->GetType()!=Zmultipass)return Status::invalid_receiver;
    if(r.count!=2||!valid_arg<TextValue>(r.arguments[0])||
       std::get<TextValue>(r.arguments[0]).value!="MULTIPASSOBJECT_TYPE"||
       !valid_arg<Int32>(r.arguments[1])||std::get<Int32>(r.arguments[1])!=0)return Status::invalid_arguments;
    DescID id;
    id.PushId(DescLevel(MULTIPASSOBJECT_TYPE));
    GeData value;
    if(!node->GetParameter(id,value,DESCFLAGS_GET::NONE)||value.GetType()!=DA_LONG)return Status::failed;
    out=std::array<std::int32_t,1>{value.GetInt32()};
    return Status::ok;
}
}
