#pragma once
// Shared command/message invocation contract. The caller resolves the exact
// SDK function, document, payload and independent observation. A failed or
// uncertain mutation is never represented as a safe argument rejection.
#include "omni_native_call.h"
namespace omni::native_command {
// MSG_UPDATE has message-specific return semantics. Success belongs to the
// independent readback, not the notification receiver's Boolean result.
template<class Node,class Message> void notify_updated(Node* node,Message message){node->Message(message);}

template<class Validate,class Invalidate,class Execute,class Observe>
native_call::Status execute_checked(Validate validate,Invalidate invalidate,Execute execute,Observe observe){
    using native_call::Status;
    if(!validate())return Status::invalid_arguments;
    invalidate();
    try {
        if(!execute()||!observe())return Status::failed;
    }catch(...){return Status::failed;}
    return Status::ok;
}
}
