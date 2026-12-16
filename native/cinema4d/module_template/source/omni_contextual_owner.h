#pragma once
// Included after SceneNodes is defined. Every lease is local to this worker.
#include "omni_native_resources.h"
#include "omni_generated_contextual.h"
namespace omni::contextual {
using namespace native_call;
constexpr std::uint32_t document_receiver=0x7fffffffu;
struct CacheLease {
    std::uint32_t source=0;
    const BaseObject* pointer=nullptr;
    bool deformed=false;
};
class Owner {
    BaseDocument* doc;
    ResourceLeases<BaseDocument,CacheLease> leases;
public:
    explicit Owner(BaseDocument* document):doc(document),leases(document){}
    void invalidate(){leases.invalidate(doc);}
    Status invoke(BaseObject* root,const Policy& policy,const typed_wire::Request& r,Result& out) {
        if(!doc||!root||!GeIsMainThread())return Status::failed;
        SceneNodes tree;SceneMaterials materials;
        if(!tree.visit(root->GetDown(),0,0)||!tree.precedes(r.sequence)||!materials.collect(doc,r.sequence,tree))
            return Status::failed;
        auto current=[&](const BaseDocument*,const CacheLease& value) {
            if(!tree.contains(value.source)||!value.pointer)return false;
            const BaseObject* source=tree.nodes[value.source-1];
            return (value.deformed?source->GetDeformCache():source->GetCache())==value.pointer;
        };
        switch(policy.method) {
        case Method::get_time:
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            out=std::array<double,1>{doc->GetTime().Get()};return Status::ok;
        case Method::set_time:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<double>(r.arguments[0]))return Status::invalid_arguments;
            const double seconds=std::get<double>(r.arguments[0]);
            if(seconds<0||seconds>3600)return Status::invalid_arguments;
            invalidate();
            doc->SetTime(BaseTime(seconds));
            if(std::abs(doc->GetTime().Get()-seconds)>1e-7)return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        case Method::execute_passes:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=5||!valid_arg<NullValue>(r.arguments[0])||
               !valid_arg<bool>(r.arguments[1])||!valid_arg<bool>(r.arguments[2])||
               !valid_arg<bool>(r.arguments[3])||!valid_arg<std::int32_t>(r.arguments[4])||
               std::get<std::int32_t>(r.arguments[4])!=0)return Status::invalid_arguments;
            invalidate();
            const auto before=doc->GetTime();
            if(!doc->ExecutePasses(nullptr,std::get<bool>(r.arguments[1]),std::get<bool>(r.arguments[2]),
                std::get<bool>(r.arguments[3]),BUILDFLAGS::NONE))return Status::failed;
            SceneNodes after;SceneMaterials am;
            if(doc->GetTime()!=before||!after.visit(root->GetDown(),0,0)||!after.precedes(r.sequence)||
                after.nodes!=tree.nodes||after.parents!=tree.parents||
                !am.collect(doc,r.sequence,after)||am.nodes!=materials.nodes)return Status::failed;
            out=true;return Status::ok;
        }
        case Method::get_cache:
        case Method::get_deform_cache:{
            if(!tree.contains(r.receiver))return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            const BaseObject* source=tree.nodes[r.receiver-1];
            const bool deform=policy.method==Method::get_deform_cache;
            const BaseObject* cache=deform?source->GetDeformCache():source->GetCache();
            ResourceValue id{};
            if(cache&&leases.issue(doc,CacheLease{r.receiver,cache,deform},current,id)!=Status::ok)return Status::failed;
            out=id;return Status::ok;
        }
        case Method::get_type:{
            if(r.count)return Status::invalid_arguments;
            const BaseObject* target=nullptr;
            if(tree.contains(r.receiver))target=tree.nodes[r.receiver-1];
            else {
                CacheLease value{};
                if(leases.resolve(doc,ResourceValue{r.receiver},current,value)!=Status::ok)return Status::invalid_receiver;
                target=value.pointer;
            }
            out=std::array<std::int32_t,1>{target->GetType()};return Status::ok;
        }
        }
        return Status::unknown_signature;
    }
};
}
