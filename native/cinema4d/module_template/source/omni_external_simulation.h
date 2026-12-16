#pragma once
// A tag is a borrowed, epoch-limited resource, not an attached element ID.
// The owner verifies current membership on every access. No pointer crosses OB03.
namespace omni::external {
inline void release_tag(BaseTag*& tag){BaseTag::Free(tag);}
class TagOwner {
    OwnedResource<BaseTag,release_tag> detached;
    std::uint32_t detached_id=0;
    std::uint32_t next_owned=0x50000000u;
    struct Lease {std::uint32_t id,owner;BaseTag* tag;};
    std::vector<Lease> leases;
    std::uint32_t next=0x20000000u;
    BaseTag* resolve(const Scope& scope,std::uint32_t id)const{
        for(const auto& lease:leases)if(lease.id==id){
            const auto* e=scope.get(lease.owner);
            if(!e||!e->object)return nullptr;
            std::size_t visited=0;
            for(auto* tag=e->object->GetFirstTag();tag&&visited++<1024;tag=tag->GetNext())
                if(tag==lease.tag)return tag;
            return nullptr;
        }
        return nullptr;
    }
    Status issue(const Scope& scope,BaseTag* tag,Result& out){
        if(!tag){out=ResourceValue{0};return Status::ok;}
        const auto owner=scope.identity(tag->GetObject());
        if(!owner||leases.size()>=256||next>=0x2ffffffeu)return Status::invalid_arguments;
        const auto id=++next;leases.push_back({id,owner,tag});out=ResourceValue{id};return Status::ok;
    }
    static bool cache_mode(BaseTag* tag,bool& enabled){
        GeData v;
        if(!tag->GetParameter(DescID(DescLevel(RIGIDBODY_PBD_CACHE_ENABLE)),v,DESCFLAGS_GET::NONE)||v.GetType()!=DA_LONG)return false;
        enabled=v.GetInt32()!=0;return true;
    }
public:
    bool pending()const{return static_cast<bool>(detached);}
    static bool factory_method(Method m){return m==Method::alloc_tag||m==Method::free_tag||m==Method::insert_tag;}
    Status factory(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,GraphOwner& graphs){
        if(m!=Method::insert_tag&&r.receiver!=document_receiver)return Status::invalid_receiver;
        if(m==Method::alloc_tag){
            if(detached||r.count!=1||!valid_arg<std::int32_t>(r.arguments[0])||next_owned>=0x5ffffffeu)return Status::invalid_arguments;
            const auto type=std::get<std::int32_t>(r.arguments[0]);
            if(type<=0||!FindPlugin(type,PLUGINTYPE::TAG))return Status::invalid_arguments;
            graphs.invalidate();invalidate();
            detached=OwnedResource<BaseTag,release_tag>(BaseTag::Alloc(type));
            if(!detached)return Status::invalid_arguments;
            if(detached.get()->GetType()!=type||detached.get()->GetDocument()||detached.get()->GetObject())return Status::failed;
            detached_id=++next_owned;out=ResourceValue{detached_id};return Status::ok;
        }
        if(!detached||!r.count||!valid_arg<ResourceValue>(r.arguments[0])||
            std::get<ResourceValue>(r.arguments[0]).id!=detached_id)return Status::invalid_arguments;
        if(m==Method::free_tag){
            if(r.count!=1)return Status::invalid_arguments;
            graphs.invalidate();invalidate();detached.reset();detached_id=0;out=VoidValue{};return Status::ok;
        }
        const auto* owner=scope.get(r.receiver);
        if(!owner||!owner->object)return Status::invalid_receiver;
        if(r.count!=2)return Status::invalid_arguments;
        BaseTag* pred=nullptr;
        if(!valid_arg<native_call::NullValue>(r.arguments[1])){
            if(!valid_arg<ResourceValue>(r.arguments[1]))return Status::invalid_arguments;
            pred=resolve(scope,std::get<ResourceValue>(r.arguments[1]).id);
            if(!pred||pred->GetObject()!=owner->object)return Status::invalid_receiver;
        }
        auto* object=owner->object;
        auto* doc=object->GetDocument();
        if(!doc)return Status::invalid_receiver;
        std::vector<const BaseTag*> prior;
        for(auto* tag=object->GetFirstTag();tag;tag=tag->GetNext()){
            if(prior.size()>=1023)return Status::invalid_arguments;
            prior.push_back(tag);
        }
        auto* inserted=detached.get();
        graphs.invalidate();invalidate();
        const auto result=transfer_to_host(detached,[&](BaseTag* tag){object->InsertTag(tag,pred);},[&](BaseTag* tag){
            Scope live;
            if(!live.collect(doc,&scope)||!live.same_members(scope))return false;
            std::size_t i=0;
            bool found=false;
            for(auto* actual=object->GetFirstTag();actual;actual=actual->GetNext()){
                if(actual==tag){if(found)return false;found=true;continue;}
                if(i>=prior.size()||prior[i++]!=actual)return false;
            }
            return found&&i==prior.size()&&tag->GetObject()==object&&tag->GetDocument()==doc&&(!pred||tag->GetPred()==pred);
        });
        detached_id=0;
        if(result!=TransferStatus::verified)return Status::failed;
        return issue(scope,inserted,out);
    }
    void invalidate(){leases.clear();}
    static bool is_tag(std::uint32_t id){return id>0x20000000u&&id<0x30000000u;}
    Status read(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,ParameterOwner& params,GraphOwner& graphs){
        if(m==Method::first_tag){
            const auto* e=scope.get(r.receiver);
            if(!e||!e->object)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return issue(scope,e->object->GetFirstTag(),out);
        }
        auto* tag=resolve(scope,r.receiver);
        if(!tag)return Status::invalid_receiver;
        if(m==Method::next_tag){
            if(r.count)return Status::invalid_arguments;
            return issue(scope,tag->GetNext(),out);
        }
        if(m==Method::get_type){
            if(r.count)return Status::invalid_arguments;
            out=std::array<std::int32_t,1>{tag->GetType()};return Status::ok;
        }
        if(m==Method::description_at)return ParameterOwner::describe_tag(tag,r,out);
        if(m==Method::parameter_get){
            Scope local;
            local.entries.push_back({tag,nullptr,nullptr,0,r.receiver});
            return params.invoke(local,m,r,out,graphs);
        }
        return Status::invalid_arguments;
    }
    Status message(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,GraphOwner& graphs,bool& changed){
        auto* tag=resolve(scope,r.receiver);
        if(!tag||tag->GetType()!=Trigidbody)return Status::invalid_receiver;
        if(r.count!=2||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<TextValue>(r.arguments[1])||
            std::get<TextValue>(r.arguments[0]).value!="MSG_DESCRIPTION_COMMAND")return Status::invalid_arguments;
        const auto fps=doc->GetFps();
        if(fps<1||fps>240||doc->GetMinTime().GetFrame(fps)!=0||doc->GetMaxTime().GetFrame(fps)>240||
            doc->GetMaxTime().GetFrame(fps)<1)return Status::invalid_arguments;
        const auto path=std::get<TextValue>(r.arguments[1]).value;
        DescID button;
        {
            omni::DescriptionGuard guard;
            if(!guard.desc||!tag->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))return Status::failed;
            guard.cursor=guard.desc->BrowseInit();
            if(!guard.cursor)return Status::failed;
            const BaseContainer* info=nullptr;DescID id;DescID group;
            bool matched=false;std::size_t visited=0;
            while(guard.desc->GetNext(guard.cursor,&info,id,group)){
                if(visited++>=512)return Status::failed;
                if(id.GetDepth()!=1||id[0].dtype!=DTYPE_BUTTON||
                    (id[0].id!=RIGIDBODY_PBD_DO_CALCULATE&&id[0].id!=RIGIDBODY_PBD_DELCACHE))continue;
                const auto key=std::to_string(id[0].id)+":"+std::to_string(id[0].dtype)+":"+std::to_string(id[0].creator);
                if(key!=path)continue;
                if(matched||!info||info->GetBool(DESC_HIDE))return Status::invalid_arguments;
                GeData unused;
                if(!tag->GetEnabling(id,unused,DESCFLAGS_ENABLE::NONE,info))return Status::invalid_arguments;
                button=id;matched=true;
            }
            if(!matched)return Status::invalid_arguments;
        }
        const bool expected=button[0].id==RIGIDBODY_PBD_DO_CALCULATE;
        bool before=false;
        if(!cache_mode(tag,before))return Status::failed;
        const auto owner=scope.identity(tag->GetObject());
        graphs.invalidate();invalidate();changed=true;
        DescriptionCommand command{};command._descId=button;
        if(!tag->Message(MSG_DESCRIPTION_COMMAND,&command))return Status::failed;
        Scope live;
        if(!live.collect(doc,&scope)||!scope.same_members(live))return Status::failed;
        const auto* object=live.get(owner);
        if(!object||!object->object)return Status::failed;
        std::size_t visited=0;bool found=false;
        for(auto* item=object->object->GetFirstTag();item&&visited++<1024;item=item->GetNext())if(item==tag){found=true;break;}
        bool actual=false;
        if(!found||!cache_mode(tag,actual)||actual!=expected)return Status::failed;
        // This verifies the native cache-mode transition, not solver bytes or
        // multi-frame replay equivalence. Authored save remains barred.
        out=true;return Status::ok;
    }
};
}
