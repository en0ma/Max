#pragma once
// A tag is a borrowed, epoch-limited resource, not an attached element ID.
// The owner verifies current membership on every access. No pointer crosses OB03.
namespace omni::external {
class TagOwner {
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
        if(!tag->GetParameter(DescID(DescLevel(SIMULATION_CACHE_ENABLED)),v,DESCFLAGS_GET::NONE)||v.GetType()!=DA_LONG)return false;
        enabled=v.GetInt32()!=0;return true;
    }
    static bool internal_cache(BaseTag* tag){
        GeData v;
        return tag->GetParameter(DescID(DescLevel(SIMULATION_CACHE_LOCATION)),v,DESCFLAGS_GET::NONE)&&
            v.GetType()==DA_LONG&&v.GetInt32()==SIMULATION_CACHE_INTERNAL;
    }
public:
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
            std::get<TextValue>(r.arguments[0]).value!="MSG_DESCRIPTION_COMMAND"||!internal_cache(tag))return Status::invalid_arguments;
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
                    (id[0].id!=SIMULATION_DO_CALCULATE&&id[0].id!=SIMULATION_DELCACHE))continue;
                const auto key=std::to_string(id[0].id)+":"+std::to_string(id[0].dtype)+":"+std::to_string(id[0].creator);
                if(key!=path)continue;
                if(matched||!info||info->GetBool(DESC_HIDE))return Status::invalid_arguments;
                GeData unused;
                if(!tag->GetEnabling(id,unused,DESCFLAGS_ENABLE::NONE,info))return Status::invalid_arguments;
                button=id;matched=true;
            }
            if(!matched)return Status::invalid_arguments;
        }
        const bool expected=button[0].id==SIMULATION_DO_CALCULATE;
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
        if(!found||!internal_cache(tag)||!cache_mode(tag,actual)||actual!=expected)return Status::failed;
        // This verifies the native cache-mode transition, not solver bytes or
        // multi-frame replay equivalence. Authored save remains barred.
        out=true;return Status::ok;
    }
};
}
