#pragma once
// Shared native allocation and ownership transfer for installed plugin types.
// This owner runs only on the isolated external document's SDK thread.
#include "omni_owned_resource.h"
namespace omni::external {
inline void release_object(BaseObject*& object){BaseObject::Free(object);}
inline void release_material(BaseMaterial*& material){BaseMaterial::Free(material);}
class StructureOwner {
    OwnedResource<BaseObject,release_object> object;
    OwnedResource<BaseMaterial,release_material> material;
    std::uint32_t detached_id=0;
    std::uint32_t next=0x40000000u;
    std::size_t detached_count=0;
    std::vector<double> detached_mesh;
    std::vector<double> detached_mesh_tags;
    std::vector<double> detached_topology;
    bool issue(Result& out,std::size_t count){
        if(next>=0x4ffffffeu)return false;
        detached_id=++next;detached_count=count;out=ResourceValue{detached_id};return true;
    }
    void clear_id(){detached_id=0;detached_count=0;detached_mesh.clear();detached_mesh_tags.clear();detached_topology.clear();}
    bool observe_detached_mesh(BaseObject* target){
        std::size_t budget=262144;
        detached_mesh.clear();detached_mesh_tags.clear();detached_topology.clear();
        return target&&target->GetType()==Opolygon&&Observation::observe_mesh(target,detached_mesh,budget)&&Observation::observe_mesh_tags(target,detached_mesh_tags,budget)&&mesh_topology::observe(static_cast<PolygonObject*>(target),detached_topology,budget);
    }
    bool matches_detached_mesh(BaseObject* target)const{
        if(detached_mesh.empty())return true;
        std::vector<double> mesh;
        std::vector<double> tags;
        std::vector<double> topology;
        std::size_t budget=262144;
        if(target->GetType()!=Opolygon||!Observation::observe_mesh(target,mesh,budget)||!Observation::observe_mesh_tags(target,tags,budget)||
           !mesh_topology::observe(static_cast<PolygonObject*>(target),topology,budget)||topology!=detached_topology||
           mesh.size()!=detached_mesh.size()||tags.size()!=detached_mesh_tags.size())return false;
        for(std::size_t i=0;i<mesh.size();++i)if(!near(mesh[i],detached_mesh[i]))return false;
        for(std::size_t i=0;i<tags.size();++i)if(!near(tags[i],detached_mesh_tags[i]))return false;
        return true;
    }
    static bool reference(const Scope& scope,const native_call::Scalar& value,bool want_object,BaseList2D*& out){
        out=nullptr;
        if(valid_arg<native_call::NullValue>(value))return true;
        if(!valid_arg<ResourceValue>(value))return false;
        const auto* e=scope.get(std::get<ResourceValue>(value).id);
        if(!e||(want_object?!e->object:!e->material))return false;
        out=e->node;return true;
    }
    static bool owned_arg(const native_call::Scalar& value,std::uint32_t id){
        return id&&valid_arg<ResourceValue>(value)&&std::get<ResourceValue>(value).id==id;
    }
    static bool flag(const native_call::Scalar& value,bool expected){
        return valid_arg<bool>(value)&&std::get<bool>(value)==expected;
    }
    static Status plugin_at(const typed_wire::Request& r,Result& out){
        if(r.count!=3||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1])||!flag(r.arguments[2],false))return Status::invalid_arguments;
        const auto family=std::get<std::int32_t>(r.arguments[0]);
        const auto index=std::get<std::int32_t>(r.arguments[1]);
        if(family<0||family>3||index<0||index>=65536)return Status::invalid_arguments;
        AutoAlloc<AtomArray> entries;
        const auto type=family==0?PLUGINTYPE::OBJECT:family==1?PLUGINTYPE::MATERIAL:family==2?PLUGINTYPE::TAG:PLUGINTYPE::SHADER;
        if(!entries||!FilterPluginList(*entries,type,false))return Status::failed;
        if(index>=entries->GetCount()){out=VoidValue{};return Status::ok;}
        const auto* atom=entries->GetIndex(index);
        if(!atom)return Status::failed;
        const auto* plugin=static_cast<const BasePlugin*>(atom);
        if(plugin->GetPluginType()!=type||plugin->GetID()<=0||!FindPlugin(plugin->GetID(),type))return Status::failed;
        out=std::array<std::int32_t,1>{plugin->GetID()};return Status::ok;
    }
public:
    bool pending()const{return static_cast<bool>(object)||static_cast<bool>(material);}
    Status adopt_polygon(OwnedResource<BaseObject,release_object>&& candidate,Result& out){
        if(pending()||!candidate||candidate.get()->GetDocument()||candidate.get()->GetUp()||candidate.get()->GetNext()||candidate.get()->GetPred()||candidate.get()->GetDown()||
           !observe_detached_mesh(candidate.get()))return Status::failed;
        object=std::move(candidate);
        return issue(out,1)?Status::ok:Status::failed;
    }
    static bool handles(Method m){
        return m==Method::plugin_at||m==Method::alloc_polygon||m==Method::alloc_object||m==Method::alloc_material||
            m==Method::insert_object||m==Method::insert_material||m==Method::remove_element||
            m==Method::free_object||m==Method::free_material;
    }
    Status invoke(BaseDocument* doc,Scope& owner,const Scope& before,Method m,const typed_wire::Request& r,Result& out,
                  GraphOwner& graphs,ParameterOwner& parameters){
        if(m!=Method::remove_element&&r.receiver!=document_receiver)return Status::invalid_receiver;
        if(m==Method::plugin_at)return plugin_at(r,out);
        if(m==Method::alloc_polygon){
            modeling::MeshInput input;
            if(pending()||!input.parse(r))return Status::invalid_arguments;
            graphs.invalidate();
            auto* mesh=PolygonObject::Alloc(input.points,input.polygons);
            if(!mesh)return Status::invalid_arguments;
            object=OwnedResource<BaseObject,release_object>(mesh);
            if(mesh->GetDocument()||mesh->GetDown()||!input.write(mesh)||!observe_detached_mesh(mesh))return Status::failed;
            return issue(out,1)?Status::ok:Status::failed;
        }
        if(m==Method::alloc_object||m==Method::alloc_material){
            if(pending()||r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto type=std::get<std::int32_t>(r.arguments[0]);
            const bool obj=m==Method::alloc_object;
            if(type<=0||!FindPlugin(type,obj?PLUGINTYPE::OBJECT:PLUGINTYPE::MATERIAL))return Status::invalid_arguments;
            graphs.invalidate();
            if(obj){
                object=OwnedResource<BaseObject,release_object>(BaseObject::Alloc(type));
                if(!object)return Status::invalid_arguments;
                if(object.get()->GetType()!=type||object.get()->GetDocument()||object.get()->GetDown())return Status::failed;
            }else{
                material=OwnedResource<BaseMaterial,release_material>(BaseMaterial::Alloc(type));
                if(!material)return Status::invalid_arguments;
                if(material.get()->GetType()!=type||material.get()->GetDocument())return Status::failed;
            }
            return issue(out,1)?Status::ok:Status::failed;
        }
        if(m==Method::free_object||m==Method::free_material){
            if(r.count!=1||!owned_arg(r.arguments[0],detached_id))return Status::invalid_arguments;
            if(m==Method::free_object&&!object)return Status::invalid_receiver;
            if(m==Method::free_material&&!material)return Status::invalid_receiver;
            graphs.invalidate();object.reset();material.reset();clear_id();
            out=VoidValue{};return Status::ok;
        }
        if(m==Method::remove_element){
            const auto* e=before.get(r.receiver);
            if(!e)return Status::invalid_receiver;
            if(r.count||pending())return Status::invalid_arguments;
            std::vector<std::uint32_t> removed{e->id};
            for(const auto& item:before.entries)
                if(item.parent&&std::find(removed.begin(),removed.end(),item.parent)!=removed.end())removed.push_back(item.id);
            for(auto id:removed)if(graphs.references(id)||parameters.references(id))return Status::invalid_arguments;
            graphs.invalidate();
            e->node->Remove();
            Scope after;
            if(!after.collect(doc,&before)||after.entries.size()+removed.size()!=before.entries.size()||
                !after.preserves(before,removed)||e->node->GetDocument())return Status::failed;
            if(e->object)object=OwnedResource<BaseObject,release_object>(e->object);
            else material=OwnedResource<BaseMaterial,release_material>(e->material);
            owner=std::move(after);
            return issue(out,removed.size())?Status::ok:Status::failed;
        }
        if(m==Method::insert_object){
            if(!object||r.count!=5||!owned_arg(r.arguments[0],detached_id)||!flag(r.arguments[3],false)||!flag(r.arguments[4],true))return Status::invalid_arguments;
            BaseList2D* parent=nullptr;
            BaseList2D* predecessor=nullptr;
            if(!reference(before,r.arguments[1],true,parent)||!reference(before,r.arguments[2],true,predecessor))return Status::invalid_receiver;
            if(parent&&predecessor)return Status::invalid_arguments;
            auto* p=static_cast<BaseObject*>(parent);
            auto* pred=static_cast<BaseObject*>(predecessor);
            auto* target=object.get();
            auto* expected_parent=pred?pred->GetUp():p;
            if(before.entries.size()+detached_count>max_elements||before.high_water+detached_count>max_element_id)return Status::invalid_arguments;
            graphs.invalidate();
            Scope after;
            const auto count=detached_count;
            auto result=transfer_to_host(object,[&](BaseObject* node){doc->InsertObject(node,p,pred,false,true);},[&](BaseObject* node){
                return after.collect(doc,&before)&&after.entries.size()==before.entries.size()+count&&after.preserves(before,{})&&
                    after.identity(node)&&node->GetUp()==expected_parent&&(!pred||node->GetPred()==pred)&&matches_detached_mesh(node);
            });
            clear_id();
            if(result!=TransferStatus::verified)return Status::failed;
            out=ResourceValue{after.identity(target)};owner=std::move(after);return Status::ok;
        }
        if(m==Method::insert_material){
            if(!material||r.count!=3||!owned_arg(r.arguments[0],detached_id)||!flag(r.arguments[2],false))return Status::invalid_arguments;
            BaseList2D* predecessor=nullptr;
            if(!reference(before,r.arguments[1],false,predecessor))return Status::invalid_receiver;
            auto* pred=static_cast<BaseMaterial*>(predecessor);
            auto* target=material.get();
            if(before.entries.size()>=max_elements||before.high_water>=max_element_id)return Status::invalid_arguments;
            graphs.invalidate();
            Scope after;
            auto result=transfer_to_host(material,[&](BaseMaterial* node){doc->InsertMaterial(node,pred,false);},[&](BaseMaterial* node){
                return after.collect(doc,&before)&&after.entries.size()==before.entries.size()+1&&after.preserves(before,{})&&
                    after.identity(node)&&(!pred||node->GetPred()==pred);
            });
            clear_id();
            if(result!=TransferStatus::verified)return Status::failed;
            out=ResourceValue{after.identity(target)};owner=std::move(after);return Status::ok;
        }
        return Status::unknown_signature;
    }
};
}
