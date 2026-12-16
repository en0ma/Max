#pragma once
// One typed owner-list adapter for borrowed SDK families. The public wire
// always carries opaque leases; the owner walks current membership again.
namespace omni::external {
template<class T,T* (*First)(BaseList2D*),std::uint32_t Begin,std::uint32_t End>
class BorrowedList {
    struct Lease {std::uint32_t id,owner;T* value;};
    std::vector<Lease> leases;
    std::uint32_t next=Begin;
public:
    void invalidate(){leases.clear();}
    static bool contains(std::uint32_t id){return id>Begin&&id<End;}
    T* resolve(const Scope& scope,std::uint32_t id,std::uint32_t& owner)const{
        for(const auto& lease:leases)if(lease.id==id){
            const auto* root=scope.get(lease.owner);
            if(!root)return nullptr;
            std::size_t n=0;
            for(auto* p=First(root->node);p&&n++<1024;p=p->GetNext())
                if(p==lease.value){owner=lease.owner;return p;}
            return nullptr;
        }
        return nullptr;
    }
    Status issue(std::uint32_t owner,T* value,Result& out){
        if(!value){out=ResourceValue{0};return Status::ok;}
        if(!owner||leases.size()>=512||next>=End-1)return Status::invalid_arguments;
        const auto id=++next;leases.push_back({id,owner,value});out=ResourceValue{id};return Status::ok;
    }
    static bool snapshot(BaseList2D* root,std::vector<T*>& result){
        result.clear();
        for(auto* p=First(root);p;p=p->GetNext()){
            if(result.size()>=1024||std::find(result.begin(),result.end(),p)!=result.end())return false;
            result.push_back(p);
        }
        return true;
    }
    static bool inserted(BaseList2D* root,T* item,const std::vector<T*>& before){
        std::vector<T*> after;
        if(!snapshot(root,after)||after.size()!=before.size()+1)return false;
        auto found=std::find(after.begin(),after.end(),item);
        if(found==after.end())return false;
        after.erase(found);
        return after==before;
    }
};
inline BaseShader* first_shader(BaseList2D* node){return node->GetFirstShader();}
inline CTrack* first_track(BaseList2D* node){return node->GetFirstCTrack();}
inline void release_shader(BaseShader*& value){BaseShader::Free(value);}
inline void release_track(CTrack*& value){CTrack::Free(value);}
class NestedLists {
    using Shaders=BorrowedList<BaseShader,first_shader,0x30000000u,0x34000000u>;
    using Tracks=BorrowedList<CTrack,first_track,0x34000000u,0x38000000u>;
    Shaders shaders;
    Tracks tracks;
    OwnedResource<BaseShader,release_shader> shader;
    OwnedResource<CTrack,release_track> track;
    std::uint32_t shader_id=0,track_id=0,track_owner=0;
    std::uint32_t next_shader_id=0x60000000u,next_track_id=0x70000000u;
    DescID track_path;
    // Animation leases carry an owner/track/curve chain, not a reusable index
    // or wire pointer. Membership is re-walked before touching a borrowed key.
    struct AnimationLease {
        std::uint32_t id,owner;
        CTrack* track;
        CCurve* curve;
        CKey* key;
    };
    std::vector<AnimationLease> animation;
    std::uint32_t next_curve=0x38000000u,next_key=0x3c000000u;
    static bool curve_id(std::uint32_t id){return id>0x38000000u&&id<0x3c000000u;}
    static bool key_id(std::uint32_t id){return id>0x3c000000u&&id<0x40000000u;}
    static bool member(const Scope& scope,const AnimationLease& a){
        const auto* root=scope.get(a.owner);
        if(!root)return false;
        CTrack* track=nullptr;
        std::size_t visited=0;
        for(auto* p=root->node->GetFirstCTrack();p&&visited++<1024;p=p->GetNext()){
            if(p==a.track){track=p;break;}
        }
        if(!track||track->GetTrackCategory()!=CTRACK_CATEGORY_VALUE||
           track->GetCurve(CCURVE::CURVE,false)!=a.curve||!a.curve)return false;
        const auto count=a.curve->GetKeyCount();
        if(count<0||count>512)return false;
        if(!a.key)return true;
        for(Int32 i=0;i<count;++i)if(a.curve->GetKey(i)==a.key)return true;
        return false;
    }
    bool animation_resolve(const Scope& scope,std::uint32_t id,AnimationLease& out)const{
        for(const auto& a:animation)if(a.id==id&&member(scope,a)){out=a;return true;}
        return false;
    }
    Status animation_issue(AnimationLease a,Result& out){
        auto& next=a.key?next_key:next_curve;
        const auto end=a.key?0x40000000u:0x3c000000u;
        if(animation.size()>=512||next>=end-1)return Status::invalid_arguments;
        a.id=++next;animation.push_back(a);out=ResourceValue{a.id};return Status::ok;
    }
    Status animation_read(const Scope& scope,Method m,const typed_wire::Request& r,Result& out){
        if(m==Method::track_curve){
            std::uint32_t owner=0;
            auto* t=tracks.resolve(scope,r.receiver,owner);
            if(!t)return Status::invalid_receiver;
            if(r.count!=2||!valid_arg<std::int32_t>(r.arguments[0])||std::get<std::int32_t>(r.arguments[0])!=0||
               !valid_arg<bool>(r.arguments[1])||std::get<bool>(r.arguments[1])||
               t->GetTrackCategory()!=CTRACK_CATEGORY_VALUE)return Status::invalid_arguments;
            auto* c=t->GetCurve(CCURVE::CURVE,false);
            if(!c){out=ResourceValue{0};return Status::ok;}
            AnimationLease a{0,owner,t,c,nullptr};
            if(!member(scope,a))return Status::invalid_arguments;
            return animation_issue(a,out);
        }
        AnimationLease a{};
        if(!animation_resolve(scope,r.receiver,a))return Status::invalid_receiver;
        if(m==Method::curve_key){
            if(a.key)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto i=std::get<std::int32_t>(r.arguments[0]);
            if(i<0||i>=a.curve->GetKeyCount())return Status::invalid_arguments;
            a.key=a.curve->GetKey(i);
            if(!a.key)return Status::failed;
            return animation_issue(a,out);
        }
        if(r.count)return Status::invalid_arguments;
        if(m==Method::curve_count){
            if(a.key)return Status::invalid_receiver;
            out=std::array<std::int32_t,1>{a.curve->GetKeyCount()};return Status::ok;
        }
        if(!a.key)return Status::invalid_receiver;
        if(m==Method::key_time){
            const auto& time=a.key->GetTime();
            native_call::TimeValue v{time.GetNumerator(),time.GetDenominator()};
            if(!native_call::valid_time(v))return Status::invalid_arguments;
            out=v;return Status::ok;
        }
        if(m==Method::key_value){
            const double v=a.key->GetValue();
            if(!std::isfinite(v))return Status::invalid_arguments;
            out=std::array<double,1>{v};return Status::ok;
        }
        if(m==Method::key_interpolation){
            out=std::array<std::int32_t,1>{static_cast<Int32>(a.key->GetInterpolation())};return Status::ok;
        }
        return Status::invalid_arguments;
    }

    static bool owned_arg(const native_call::Scalar& v,std::uint32_t id){
        return id&&valid_arg<ResourceValue>(v)&&std::get<ResourceValue>(v).id==id;
    }
    static bool live_scope(const Scope& scope,BaseList2D* root){
        auto* doc=root->GetDocument();Scope actual;
        return doc&&actual.collect(doc,&scope)&&scope.same_members(actual);
    }
public:
    void invalidate(){shaders.invalidate();tracks.invalidate();animation.clear();}
    bool pending()const{return static_cast<bool>(shader)||static_cast<bool>(track);}
    static bool is_nested(std::uint32_t id){return Shaders::contains(id)||Tracks::contains(id)||curve_id(id)||key_id(id);}
    static bool animation_write_method(Method m){return m==Method::curve_add_key||m==Method::key_set_value;}
    static bool animation_read_method(Method m){return m==Method::track_curve||m==Method::curve_count||m==Method::curve_key||m==Method::key_time||m==Method::key_value||m==Method::key_interpolation;}
    static bool factory_method(Method m){
        return m==Method::alloc_shader||m==Method::insert_shader||m==Method::free_shader||
               m==Method::alloc_track||m==Method::insert_track||m==Method::free_track;
    }
    static bool read_method(Method m){
        return m==Method::first_shader||m==Method::next_shader||m==Method::first_track||
               m==Method::next_track||m==Method::track_description;
    }
    Status factory(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,GraphOwner& graphs){
        if(m==Method::alloc_shader){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(pending()||r.count!=1||!valid_arg<std::int32_t>(r.arguments[0])||next_shader_id>=0x6ffffffeu)return Status::invalid_arguments;
            const auto type=std::get<std::int32_t>(r.arguments[0]);
            if(type<=0||!FindPlugin(type,PLUGINTYPE::SHADER))return Status::invalid_arguments;
            graphs.invalidate();invalidate();
            shader=OwnedResource<BaseShader,release_shader>(BaseShader::Alloc(type));
            if(!shader)return Status::invalid_arguments;
            if(shader.get()->GetType()!=type||shader.get()->GetDocument())return Status::failed;
            shader_id=++next_shader_id;out=ResourceValue{shader_id};return Status::ok;
        }
        if(m==Method::free_shader||m==Method::free_track){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!owned_arg(r.arguments[0],m==Method::free_shader?shader_id:track_id))return Status::invalid_arguments;
            graphs.invalidate();invalidate();
            if(m==Method::free_shader){shader.reset();shader_id=0;}
            else {track.reset();track_id=0;track_owner=0;track_path=DescID();}
            out=VoidValue{};return Status::ok;
        }
        const auto* owner=scope.get(r.receiver);
        if(!owner)return Status::invalid_receiver;
        auto* root=owner->node;
        if(m==Method::alloc_track){
            if(pending()||r.count!=1||!valid_arg<TextValue>(r.arguments[0])||next_track_id>=0x7ffffffeu)return Status::invalid_arguments;
            DescID path;
            if(!ParameterOwner::track_description(root,std::get<TextValue>(r.arguments[0]).value,path)||root->FindCTrack(path))return Status::invalid_arguments;
            graphs.invalidate();invalidate();
            track=OwnedResource<CTrack,release_track>(CTrack::Alloc(root,path));
            if(!track)return Status::invalid_arguments;
            if(track.get()->GetDescriptionID()!=path||root->FindCTrack(path))return Status::failed;
            track_path=path;track_owner=owner->id;track_id=++next_track_id;
            out=ResourceValue{track_id};return Status::ok;
        }
        if(m==Method::insert_track){
            if(!track||r.count!=1||!owned_arg(r.arguments[0],track_id)||track_owner!=owner->id||root->FindCTrack(track_path))return Status::invalid_arguments;
            std::vector<CTrack*> before;
            if(!Tracks::snapshot(root,before)||before.size()>=1024)return Status::invalid_arguments;
            auto* item=track.get();
            graphs.invalidate();invalidate();
            auto result=transfer_to_host(track,[&](CTrack* p){root->InsertTrackSorted(p);},[&](CTrack* p){
                return live_scope(scope,root)&&Tracks::inserted(root,p,before)&&root->FindCTrack(track_path)==p&&p->GetDescriptionID()==track_path&&p->GetObject()==root;
            });
            track_id=0;track_owner=0;track_path=DescID();
            if(result!=TransferStatus::verified)return Status::failed;
            return tracks.issue(owner->id,item,out);
        }
        if(m==Method::insert_shader){
            if(!shader||r.count!=2||!owned_arg(r.arguments[0],shader_id))return Status::invalid_arguments;
            BaseShader* predecessor=nullptr;
            if(!valid_arg<native_call::NullValue>(r.arguments[1])){
                if(!valid_arg<ResourceValue>(r.arguments[1]))return Status::invalid_arguments;
                std::uint32_t parent=0;
                predecessor=shaders.resolve(scope,std::get<ResourceValue>(r.arguments[1]).id,parent);
                if(!predecessor||parent!=owner->id)return Status::invalid_receiver;
            }
            std::vector<BaseShader*> before;
            if(!Shaders::snapshot(root,before)||before.size()>=1024)return Status::invalid_arguments;
            auto* item=shader.get();
            graphs.invalidate();invalidate();
            auto result=transfer_to_host(shader,[&](BaseShader* p){root->InsertShader(p,predecessor);},[&](BaseShader* p){
                return live_scope(scope,root)&&Shaders::inserted(root,p,before)&&p->GetPred()==predecessor&&p->GetDocument()==root->GetDocument();
            });
            shader_id=0;
            if(result!=TransferStatus::verified)return Status::failed;
            return shaders.issue(owner->id,item,out);
        }
        return Status::unknown_signature;
    }
    Status write_animation(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,GraphOwner& graphs){
        if(pending())return Status::invalid_arguments;
        AnimationLease a{};
        if(!animation_resolve(scope,r.receiver,a))return Status::invalid_receiver;
        const auto count=a.curve->GetKeyCount();
        if(m==Method::curve_add_key){
            if(a.key)return Status::invalid_receiver;
            if(count>=512||next_key>=0x3fffffffu||r.count!=4||!valid_arg<native_call::TimeValue>(r.arguments[0])||
               !valid_arg<native_call::NullValue>(r.arguments[1])||!valid_arg<bool>(r.arguments[2])||
               !valid_arg<bool>(r.arguments[3])||std::get<bool>(r.arguments[2])||std::get<bool>(r.arguments[3]))return Status::invalid_arguments;
            const auto v=std::get<native_call::TimeValue>(r.arguments[0]);
            if(v.numerator<0||v.numerator/v.denominator>3600)return Status::invalid_arguments;
            const BaseTime time(v.numerator,v.denominator);
            if(a.curve->FindKey(time))return Status::invalid_arguments;
            graphs.invalidate();invalidate();
            // Caller-selected synchronization and SDK undo are intentionally
            // disabled in this isolated authored-copy owner.
            auto* key=a.curve->AddKey(time,nullptr,false,false);
            if(!key||a.curve->GetKeyCount()!=count+1||a.curve->FindKey(time)!=key||key->GetTime()!=time)return Status::failed;
            a.key=key;
            if(!member(scope,a))return Status::failed;
            return animation_issue(a,out);
        }
        if(m==Method::key_set_value){
            if(!a.key)return Status::invalid_receiver;
            if(r.count!=2||!valid_arg<ResourceValue>(r.arguments[0])||!valid_arg<double>(r.arguments[1]))return Status::invalid_arguments;
            AnimationLease c{};
            if(!animation_resolve(scope,std::get<ResourceValue>(r.arguments[0]).id,c)||c.key||c.curve!=a.curve||c.track!=a.track||c.owner!=a.owner)return Status::invalid_receiver;
            const auto v=std::get<double>(r.arguments[1]);
            if(std::abs(v)>1e9)return Status::invalid_arguments;
            const BaseTime time=a.key->GetTime();
            graphs.invalidate();invalidate();
            a.key->SetValue(a.curve,v);
            if(!member(scope,a)||a.curve->GetKeyCount()!=count||a.curve->FindKey(time)!=a.key||
               a.key->GetTime()!=time||!near(a.key->GetValue(),v))return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        return Status::unknown_signature;
    }
    Status read(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,ParameterOwner& parameters,GraphOwner& graphs){
        if(animation_read_method(m))return animation_read(scope,m,r,out);
        if(m==Method::first_shader||m==Method::first_track){
            const auto* root=scope.get(r.receiver);
            if(!root)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return m==Method::first_shader?shaders.issue(root->id,first_shader(root->node),out):tracks.issue(root->id,first_track(root->node),out);
        }
        std::uint32_t owner=0;
        BaseShader* s=Shaders::contains(r.receiver)?shaders.resolve(scope,r.receiver,owner):nullptr;
        CTrack* t=Tracks::contains(r.receiver)?tracks.resolve(scope,r.receiver,owner):nullptr;
        BaseList2D* node=s?static_cast<BaseList2D*>(s):static_cast<BaseList2D*>(t);
        if(!node)return Status::invalid_receiver;
        if(m==Method::next_shader||m==Method::next_track){
            if(r.count)return Status::invalid_arguments;
            if(m==Method::next_shader&&s)return shaders.issue(owner,s->GetNext(),out);
            if(m==Method::next_track&&t)return tracks.issue(owner,t->GetNext(),out);
            return Status::invalid_receiver;
        }
        if(m==Method::track_description){
            if(!t)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            TextValue path{ParameterOwner::description_path(t->GetDescriptionID())};
            if(path.value.empty()||!native_call::valid_text(path))return Status::invalid_arguments;
            out=std::move(path);return Status::ok;
        }
        if(m==Method::get_type){
            if(r.count)return Status::invalid_arguments;
            out=std::array<std::int32_t,1>{node->GetType()};return Status::ok;
        }
        if(m==Method::description_at||m==Method::parameter_get){
            Scope local=scope;
            local.entries.push_back({node,nullptr,nullptr,0,r.receiver});
            return parameters.invoke(local,m,r,out,graphs);
        }
        return Status::invalid_arguments;
    }
};
}
