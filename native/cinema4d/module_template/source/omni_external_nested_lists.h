#pragma once
// One typed owner-list adapter for borrowed SDK families. The public wire
// always carries opaque leases; the owner walks current membership again.
#include "omni_track_parent.h"
#include "omni_curve_values.h"
namespace omni::external {
template<class T,T* (*First)(BaseList2D*),std::uint32_t Begin,std::uint32_t End,T* (*Child)(T*)=nullptr>
class BorrowedList {
    using Path=native_call::MembershipPath<T>;
    struct Lease {std::uint32_t id,owner;Path path;};
    static T* next_node(T* node){return node->GetNext();}
    static T* child_node(T* node){if constexpr(Child!=nullptr)return Child(node);else return nullptr;}
    std::vector<Lease> leases;
    std::uint32_t next=Begin;
public:
    void invalidate(){leases.clear();}
    std::uint32_t parent_id(std::uint32_t id)const{
        for(const auto& lease:leases)if(lease.id==id)return lease.owner;
        return 0;
    }
    static bool contains(std::uint32_t id){return id>Begin&&id<End;}
    T* resolve(const Scope& scope,std::uint32_t id,std::uint32_t& owner)const{
        for(const auto& lease:leases)if(lease.id==id){
            const auto* root=scope.get(lease.owner);
            if(!root)return nullptr;
            auto* p=lease.path.resolve(First(root->node),next_node,child_node);
            if(p)owner=lease.owner;
            return p;
        }
        return nullptr;
    }
    Status issue(const Scope& scope,std::uint32_t owner,T* value,Result& out){
        if(!value){out=ResourceValue{0};return Status::ok;}
        const auto* root=scope.get(owner);
        Path path;
        if(!root||!Path::locate(First(root->node),value,next_node,child_node,path))return Status::failed;
        for(const auto& lease:leases)if(lease.owner==owner&&lease.path.ancestors==path.ancestors&&lease.path.indexes==path.indexes){
            out=ResourceValue{lease.id};return Status::ok;
        }
        if(leases.size()>=512||next>=End-1)return Status::invalid_arguments;
        const auto id=++next;leases.push_back({id,owner,std::move(path)});out=ResourceValue{id};return Status::ok;
    }
    static bool top_level(BaseList2D* root,T* value){
        std::vector<T*> items;return snapshot(root,items)&&std::find(items.begin(),items.end(),value)!=items.end();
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
inline BaseShader* child_shader(BaseShader* node){return node->GetDown();}
inline CTrack* first_track(BaseList2D* node){return node->GetFirstCTrack();}
inline void release_shader(BaseShader*& value){BaseShader::Free(value);}
inline void release_track(CTrack*& value){CTrack::Free(value);}
class NestedLists {
    using Shaders=BorrowedList<BaseShader,first_shader,0x30000000u,0x34000000u,child_shader>;
    using Tracks=BorrowedList<CTrack,first_track,0x34000000u,0x38000000u>;
    using Parent=TrackParent;
    std::vector<Parent> parents;
    Shaders shaders;
    Tracks tracks;
    OwnedResource<BaseShader,release_shader> shader;
    OwnedResource<CTrack,release_track> track;
    std::uint32_t shader_id=0,track_id=0,track_owner=0;
    std::uint32_t next_shader_id=0x60000000u,next_track_id=0x70000000u;
    DescID track_path;
    static bool owned_arg(const native_call::Scalar& v,std::uint32_t id){
        return id&&valid_arg<ResourceValue>(v)&&std::get<ResourceValue>(v).id==id;
    }
    bool live_scope(const Scope& scope,BaseDocument* doc)const{
        Scope actual;
        if(!doc||!actual.collect(doc,&scope))return false;
        if(!scope.entries.empty()&&scope.entries.back().id>max_element_id){
            for(const auto& p:parents)if(p.id==scope.entries.back().id&&!p.append(actual))return false;
        }
        return scope.same_members(actual);
    }
public:
    void invalidate(std::uint32_t keep=0){
        shaders.invalidate();tracks.invalidate();
        parents.erase(std::remove_if(parents.begin(),parents.end(),[&](const Parent& p){return p.id!=keep;}),parents.end());
    }
    bool track_scope(Scope& scope,const TagOwner& tags,Method method,std::uint32_t receiver){
        const bool borrowed=Tracks::contains(receiver);
        if(!borrowed&&method!=Method::first_track&&method!=Method::alloc_track&&method!=Method::insert_track)return true;
        const auto id=borrowed?tracks.parent_id(receiver):receiver;
        if(scope.get(id))return true;
        if(borrowed||method==Method::insert_track){
            if(!borrowed&&(!track||track_owner!=id))return false;
            for(const auto& p:parents)if(p.id==id)return p.append(scope);
            return false;
        }
        Parent parent;
        parent.id=id;
        if(Shaders::contains(id)){
            auto* shader_node=shaders.resolve(scope,id,parent.root);
            const auto* root=scope.get(parent.root);
            if(!root||!shader_node||!native_call::MembershipPath<BaseShader>::locate(first_shader(root->node),
               shader_node,Parent::next_shader,child_shader,parent.shader))return false;
        }else if(TagOwner::is_tag(id)){
            auto* tag=tags.track_parent(scope,id);
            if(!tag||!tag->GetObject())return false;
            parent.root=scope.identity(tag->GetObject());
            if(!parent.root||!native_call::MembershipPath<BaseTag>::locate(tag->GetObject()->GetFirstTag(),
               tag,Parent::next_tag,Parent::no_child,parent.tag))return false;
        }else return false;
        for(const auto& existing:parents)if(existing.id==id)return existing.append(scope);
        if(parents.size()>=768||!parent.append(scope))return false;
        parents.push_back(std::move(parent));
        return true;
    }
    bool pending()const{return static_cast<bool>(shader)||static_cast<bool>(track);}
    static bool is_nested(std::uint32_t id){return Shaders::contains(id)||Tracks::contains(id);}
    static bool factory_method(Method m){
        return m==Method::alloc_shader||m==Method::insert_shader||m==Method::free_shader||
               m==Method::alloc_track||m==Method::insert_track||m==Method::free_track||m==Method::insert_under;
    }
    static bool read_method(Method m){
        return m==Method::first_shader||m==Method::next_shader||m==Method::first_track||
               m==Method::next_track||m==Method::track_curve||m==Method::track_description||m==Method::shader_down;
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
        if(m==Method::insert_under){
            if(!shader||r.receiver!=shader_id)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<ResourceValue>(r.arguments[0]))return Status::invalid_arguments;
            std::uint32_t owner_id=0;
            auto* parent=shaders.resolve(scope,std::get<ResourceValue>(r.arguments[0]).id,owner_id);
            const auto* root=scope.get(owner_id);
            if(!parent||!root)return Status::invalid_receiver;
            // Only SDK-documented direct-child shader owner conventions are reviewed.
            if(parent->GetType()!=Xfusion&&parent->GetType()!=Xlayer)return Status::invalid_arguments;
            auto* doc=root->node->GetDocument();
            native_call::MembershipPath<BaseShader> parent_path;
            const auto next=[](BaseShader* p){return p->GetNext();};
            const auto child=[](BaseShader* p){return p->GetDown();};
            if(!doc||!native_call::MembershipPath<BaseShader>::locate(first_shader(root->node),parent,next,child,parent_path))return Status::failed;
            std::vector<BaseShader*> before;
            for(auto* p=parent->GetDown();p;p=p->GetNext()){
                if(before.size()>=1023||std::find(before.begin(),before.end(),p)!=before.end())return Status::invalid_arguments;
                before.push_back(p);
            }
            auto* item=shader.get();
            graphs.invalidate();invalidate();
            auto result=transfer_to_host(shader,[&](BaseShader* p){p->InsertUnder(parent);},[&](BaseShader* p){
                if(!live_scope(scope,doc)||parent_path.resolve(first_shader(root->node),next,child)!=parent)return false;
                std::vector<BaseShader*> after;
                for(auto* child=parent->GetDown();child;child=child->GetNext()){
                    if(after.size()>=1024||std::find(after.begin(),after.end(),child)!=after.end())return false;
                    after.push_back(child);
                }
                if(after.size()!=before.size()+1||after.front()!=p)return false;
                after.erase(after.begin());
                return before==after&&p->GetDocument()==doc;
            });
            shader_id=0;
            if(result!=TransferStatus::verified)return Status::failed;
            return shaders.issue(scope,owner_id,item,out);
        }
        const auto* owner=scope.get(r.receiver);
        if(!owner)return Status::invalid_receiver;
        auto* root=owner->node;
        auto* document=root->GetDocument();
        if(!document)return Status::invalid_receiver;
        if(m==Method::alloc_track){
            if(pending()||(r.count!=1&&r.count!=2)||!valid_arg<TextValue>(r.arguments[0])||next_track_id>=0x7ffffffeu)return Status::invalid_arguments;
            DescID path;
            const auto& requested=std::get<TextValue>(r.arguments[0]).value;
            if(r.count==2){
                if(!valid_arg<Int32>(r.arguments[1])||
                   !ParameterOwner::component_track(root,requested,std::get<Int32>(r.arguments[1]),path))return Status::invalid_arguments;
            }else if(!ParameterOwner::track_description(root,requested,path))return Status::invalid_arguments;
            if(root->FindCTrack(path))return Status::invalid_arguments;
            graphs.invalidate();invalidate(owner->id);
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
            graphs.invalidate();invalidate(owner->id);
            auto result=transfer_to_host(track,[&](CTrack* p){root->InsertTrackSorted(p);},[&](CTrack* p){
                return live_scope(scope,document)&&Tracks::inserted(root,p,before)&&root->FindCTrack(track_path)==p&&p->GetDescriptionID()==track_path&&p->GetObject()==root;
            });
            track_id=0;track_owner=0;track_path=DescID();
            if(result!=TransferStatus::verified)return Status::failed;
            return tracks.issue(scope,owner->id,item,out);
        }
        if(m==Method::insert_shader){
            if(!shader||r.count!=2||!owned_arg(r.arguments[0],shader_id))return Status::invalid_arguments;
            BaseShader* predecessor=nullptr;
            if(!valid_arg<native_call::NullValue>(r.arguments[1])){
                if(!valid_arg<ResourceValue>(r.arguments[1]))return Status::invalid_arguments;
                std::uint32_t parent=0;
                predecessor=shaders.resolve(scope,std::get<ResourceValue>(r.arguments[1]).id,parent);
                if(!predecessor||parent!=owner->id||!Shaders::top_level(root,predecessor))return Status::invalid_receiver;
            }
            std::vector<BaseShader*> before;
            if(!Shaders::snapshot(root,before)||before.size()>=1024)return Status::invalid_arguments;
            auto* item=shader.get();
            graphs.invalidate();invalidate();
            auto result=transfer_to_host(shader,[&](BaseShader* p){root->InsertShader(p,predecessor);},[&](BaseShader* p){
                return live_scope(scope,document)&&Shaders::inserted(root,p,before)&&p->GetPred()==predecessor&&p->GetDocument()==document;
            });
            shader_id=0;
            if(result!=TransferStatus::verified)return Status::failed;
            return shaders.issue(scope,owner->id,item,out);
        }
        return Status::unknown_signature;
    }
    Status edit_key(const Scope& scope,const typed_wire::Request& r,Result& out,GraphOwner& graphs,Method method){
        if(pending())return Status::invalid_arguments;
        std::uint32_t owner=0;
        auto* target=tracks.resolve(scope,r.receiver,owner);
        const auto* entry=scope.get(owner);
        if(!target||!entry||target->GetObject()!=entry->node)return Status::invalid_receiver;
        const auto id=target->GetDescriptionID();
        auto* document=entry->node->GetDocument();
        curve_observation::Insertion edit;
        curve_observation::Track prior,live;
        if(!document||!ParameterOwner::real_track(entry->node,id)||
           !curve_observation::numeric_snapshot(target,prior))return Status::invalid_arguments;
        if(method==Method::track_move_key||method==Method::track_delete_key){
            using native_call::RealBuffer;
            const bool moving=method==Method::track_move_key;
            if(r.count!=(moving?2u:1u)||!valid_arg<RealBuffer>(r.arguments[0])||
               (moving&&!valid_arg<native_call::TimeValue>(r.arguments[1])))return Status::invalid_arguments;
            const auto& input=std::get<RealBuffer>(r.arguments[0]);
            const auto* destination=moving?std::get_if<native_call::TimeValue>(&r.arguments[1]):nullptr;
            curve_observation::Replacement patch;
            curve_observation::Track expected;
            Int32 position=-1;
            if(!patch.locate(prior,input)||!patch.timeline(prior,destination,document->GetFps(),expected,position))
                return Status::invalid_arguments;
            auto* curve=target->GetCurve(CCURVE::CURVE,false);
            if(!curve)return Status::invalid_arguments;
            const auto index=static_cast<Int32>(patch.index);
            graphs.invalidate();invalidate(owner);
            if(moving){
                if(curve->MoveKey(expected.keys[position].time,index,nullptr,false,false)!=position)return Status::failed;
            }else if(!curve->DelKey(index,false,false))return Status::failed;
            if(!live_scope(scope,document)||entry->node->FindCTrack(id)!=target||
               target->GetCurve(CCURVE::CURVE,false)!=curve||!curve_observation::numeric_snapshot(target,live)||
               !expected.equal(live))return Status::failed;
            if(!moving){out=true;return Status::ok;}
            RealBuffer moved,receipt=input;
            if(!curve_observation::page(live,position,1,moved)||
               !std::equal(input.values.begin()+2,input.values.end(),moved.values.begin()+8))return Status::failed;
            receipt.values.insert(receipt.values.end(),moved.values.begin()+6,moved.values.end());
            out=std::move(receipt);return Status::ok;
        }
        if(method==Method::track_set_key){
            using native_call::RealBuffer;
            curve_observation::Replacement patch;
            if(r.count!=2||!valid_arg<RealBuffer>(r.arguments[0])||!valid_arg<RealBuffer>(r.arguments[1])||
               !patch.prepare(prior,std::get<RealBuffer>(r.arguments[0]),std::get<RealBuffer>(r.arguments[1])))
                return Status::invalid_arguments;
            auto* current=target->GetCurve(CCURVE::CURVE,false);
            const auto& desired=patch.desired;
            auto* key=current?current->GetKey(static_cast<Int32>(patch.index)):nullptr;
            if(!key||!(key->GetTime()==desired.time))return Status::invalid_arguments;
            const auto& before=prior.keys[patch.index];
            graphs.invalidate();
            invalidate(owner);
            if(desired.value!=before.value)key->SetValue(current,static_cast<Float>(desired.value));
            if(desired.interpolation!=before.interpolation)
                key->SetInterpolation(current,static_cast<CINTERPOLATION>(desired.interpolation));
            if(!(desired.left==before.left))key->SetTimeLeft(current,desired.left);
            if(!(desired.right==before.right))key->SetTimeRight(current,desired.right);
            if(desired.left_value!=before.left_value)key->SetValueLeft(current,desired.left_value);
            if(desired.right_value!=before.right_value)key->SetValueRight(current,desired.right_value);
            RealBuffer receipt;
            if(!live_scope(scope,document)||entry->node->FindCTrack(id)!=target||
               target->GetCurve(CCURVE::CURVE,false)!=current||!curve_observation::numeric_snapshot(target,live)||
               !patch.verify(prior,live,receipt))return Status::failed;
            out=std::move(receipt);
            return Status::ok;
        }
        if(!edit.parse(r,document->GetFps()))return Status::invalid_arguments;
        const auto& time=edit.time;
        auto* curve=target->GetCurve();
        if(!curve||curve->GetKeyCount()>=512||curve->FindKey(time,nullptr,FINDANIM::EXACT))return Status::invalid_arguments;
        const auto count=curve->GetKeyCount();
        graphs.invalidate();
        invalidate(owner);
        auto* key=curve->AddKey(time);
        if(!key)return Status::failed;
        key->SetValue(curve,static_cast<Float>(edit.value));
        if(edit.explicit_mode)key->SetInterpolation(curve,edit.interpolation);
        if(edit.handles){
            key->SetTimeLeft(curve,edit.left);key->SetTimeRight(curve,edit.right);
            key->SetValueLeft(curve,edit.left_value);key->SetValueRight(curve,edit.right_value);
        }
        if(!live_scope(scope,document)||entry->node->FindCTrack(id)!=target||target->GetCurve()!=curve||
           curve->GetKeyCount()!=count+1)return Status::failed;
        const auto* actual=curve->FindKey(time,nullptr,FINDANIM::EXACT);
        if(!actual||!curve_observation::numeric_snapshot(target,live)||!edit.verified(prior,live))return Status::failed;
        out=std::array<double,1>{actual->GetValue()};
        return Status::ok;
    }
    Status read(const Scope& scope,Method m,const typed_wire::Request& r,Result& out,ParameterOwner& parameters,GraphOwner& graphs){
        if(m==Method::first_shader||m==Method::first_track){
            const auto* root=scope.get(r.receiver);
            if(!root)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return m==Method::first_shader?shaders.issue(scope,root->id,first_shader(root->node),out):tracks.issue(scope,root->id,first_track(root->node),out);
        }
        std::uint32_t owner=0;
        BaseShader* s=Shaders::contains(r.receiver)?shaders.resolve(scope,r.receiver,owner):nullptr;
        CTrack* t=Tracks::contains(r.receiver)?tracks.resolve(scope,r.receiver,owner):nullptr;
        BaseList2D* node=s?static_cast<BaseList2D*>(s):static_cast<BaseList2D*>(t);
        if(!node)return Status::invalid_receiver;
        if(m==Method::shader_down){
            if(!s)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return shaders.issue(scope,owner,s->GetDown(),out);
        }
        if(m==Method::next_shader||m==Method::next_track){
            if(r.count)return Status::invalid_arguments;
            if(m==Method::next_shader&&s)return shaders.issue(scope,owner,s->GetNext(),out);
            if(m==Method::next_track&&t)return tracks.issue(scope,owner,t->GetNext(),out);
            return Status::invalid_receiver;
        }
        if(m==Method::track_curve){
            if(!t)return Status::invalid_receiver;
            if(r.count!=2||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            curve_observation::Track snapshot;
            native_call::RealBuffer buffer;
            if(!curve_observation::numeric_snapshot(t,snapshot)||!curve_observation::page(snapshot,
                std::get<Int32>(r.arguments[0]),std::get<Int32>(r.arguments[1]),buffer))return Status::invalid_arguments;
            out=std::move(buffer);
            return Status::ok;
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
