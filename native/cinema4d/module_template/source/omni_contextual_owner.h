#pragma once
// Included after SceneNodes is defined. Every lease is local to this worker.
#include "omni_native_resources.h"
#include "omni_generated_contextual.h"
namespace omni::contextual {
using namespace native_call;
using native_call::Status;
constexpr std::uint32_t document_receiver=0x7fffffffu,root_receiver=0x7ffffffeu;
struct CacheLease {
    std::uint32_t source=0;
    const BaseObject* pointer=nullptr;
    bool deformed=false;
};
struct DetachedLease { BaseObject* pointer=nullptr; };
struct DetachedMaterial { BaseMaterial* pointer=nullptr; };
inline BaseObject* allocate_native_object(Int32 type){return BaseObject::Alloc(type);}
inline void free_native_object(BaseObject*& object){BaseObject::Free(object);}
using ObjectFactory=FactoryBinding<BaseObject,allocate_native_object,free_native_object>;
inline BaseObject* allocate_native_mesh(Int32 points,Int32 faces){return PolygonObject::Alloc(points,faces);}
inline BaseObject* allocate_native_spline(Int32 points,SPLINETYPE kind){return SplineObject::Alloc(points,kind);}
inline BaseMaterial* allocate_native_material(Int32 kind){return BaseMaterial::Alloc(kind);}
inline void free_native_material(BaseMaterial*& material){BaseMaterial::Free(material);}
using MeshFactory=FactoryBinding<BaseObject,allocate_native_mesh,free_native_object>;
using SplineFactory=FactoryBinding<BaseObject,allocate_native_spline,free_native_object>;
using MaterialFactory=FactoryBinding<BaseMaterial,allocate_native_material,free_native_material>;
class Owner {
    BaseDocument* doc;
    ResourceLeases<BaseDocument,CacheLease,DetachedLease,DetachedMaterial> leases;
    OwnedResource<BaseObject,free_native_object> detached;
    OwnedResource<BaseMaterial,free_native_material> detached_material;
    bool durable=true;
public:
    explicit Owner(BaseDocument* document):doc(document),leases(document){}
    void invalidate(){leases.invalidate(doc);detached.reset();detached_material.reset();}
    bool checkpointable()const{return durable;}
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
            durable=false;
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
        case Method::get_first_object:
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            if(doc->GetFirstObject()!=root)return Status::failed;
            out=ResourceValue{root_receiver};return Status::ok;
        case Method::alloc_object:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0]))return Status::invalid_arguments;
            const auto type=std::get<std::int32_t>(r.arguments[0]);
            // Allocation policy is restricted to the currently observed object
            // families, not arbitrary plugin IDs with unreviewed constructors.
            if(type!=Onull&&type!=Ocube&&type!=Osphere&&type!=Ocamera&&type!=Olight&&type!=Oextrude&&type!=Obend)
                return Status::invalid_arguments;
            invalidate();
            detached=ObjectFactory::allocate(type);
            if(!detached||detached.get()->GetType()!=type||detached.get()->GetDocument())return Status::failed;
            ResourceValue id;
            if(leases.issue(doc,DetachedLease{detached.get()},[&](const BaseDocument*,const DetachedLease& v){return v.pointer==detached.get();},id)!=Status::ok)return Status::failed;
            out=id;return Status::ok;
        }
        case Method::alloc_mesh:
        case Method::alloc_spline:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=2||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1]))return Status::invalid_arguments;
            const auto points=std::get<std::int32_t>(r.arguments[0]),second=std::get<std::int32_t>(r.arguments[1]);
            const bool mesh=policy.method==Method::alloc_mesh;
            if(points<(mesh?3:2)||points>16||(mesh?(second<1||second>points-2):second!=0))return Status::invalid_arguments;
            invalidate();
            detached=mesh?MeshFactory::allocate(points,second):SplineFactory::allocate(points,SPLINETYPE::LINEAR);
            if(!detached||detached.get()->GetDocument()||scene_kind(detached.get())!=(mesh?7u:8u))return Status::failed;
            auto* shape=static_cast<PointObject*>(detached.get());
            if(shape->GetPointCount()!=points)return Status::failed;
            auto* coordinates=shape->GetPointW();if(!coordinates)return Status::failed;
            for(Int32 i=0;i<points;++i)coordinates[i]=Vector(10*i,i*i,0);
            if(mesh){
                auto* polygon=static_cast<PolygonObject*>(shape);
                if(polygon->GetPolygonCount()!=second)return Status::failed;
                auto* faces=polygon->GetPolygonW();if(!faces)return Status::failed;
                for(Int32 i=0;i<second;++i)faces[i]=CPolygon(0,i+1,i+2,i+2);
            }
            shape->Message(MSG_UPDATE);
            ResourceValue id;
            if(leases.issue(doc,DetachedLease{detached.get()},[&](const BaseDocument*,const DetachedLease& v){return v.pointer==detached.get();},id)!=Status::ok)return Status::failed;
            out=id;return Status::ok;
        }
        case Method::alloc_material:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<std::int32_t>(r.arguments[0])||std::get<std::int32_t>(r.arguments[0])!=Mmaterial)return Status::invalid_arguments;
            invalidate();
            detached_material=MaterialFactory::allocate(Mmaterial);
            if(!detached_material||detached_material.get()->GetDocument()||detached_material.get()->GetType()!=Mmaterial)return Status::failed;
            std::array<std::uint32_t,3> color{};
            if(!read_material_color(detached_material.get(),color))return Status::failed;
            ResourceValue id;
            if(leases.issue(doc,DetachedMaterial{detached_material.get()},[&](const BaseDocument*,const DetachedMaterial& v){return v.pointer==detached_material.get();},id)!=Status::ok)return Status::failed;
            out=id;return Status::ok;
        }
        case Method::insert_material:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=3||!valid_arg<ResourceValue>(r.arguments[0])||!valid_arg<NullValue>(r.arguments[1])||
               !valid_arg<bool>(r.arguments[2])||std::get<bool>(r.arguments[2]))return Status::invalid_arguments;
            DetachedMaterial owned;
            if(!detached_material||leases.resolve(doc,std::get<ResourceValue>(r.arguments[0]),
                [&](const BaseDocument*,const DetachedMaterial& v){return v.pointer==detached_material.get();},owned)!=Status::ok)return Status::invalid_receiver;
            if(r.sequence>=tree.nodes.size()||tree.contains(r.sequence)||materials.find(r.sequence))return Status::invalid_arguments;
            auto resource=std::move(detached_material);invalidate();
            resource.get()->SetName(maxon::String("Material ")+maxon::String::IntToString(static_cast<Int32>(r.sequence)));
            const auto transferred=transfer_to_host(resource,[&](BaseMaterial* node){doc->InsertMaterial(node,nullptr,false);},
                [&](BaseMaterial* node){
                    SceneNodes after;SceneMaterials am;std::array<std::uint32_t,3> color{};
                    if(!after.visit(root->GetDown(),0,0)||after.nodes!=tree.nodes||after.parents!=tree.parents||
                       !am.collect(doc,r.sequence+1,after)||am.find(r.sequence)!=node||!read_material_color(node,color))return false;
                    for(std::size_t i=0;i<materials.nodes.size();++i)if(i+1!=r.sequence&&am.nodes[i]!=materials.nodes[i])return false;
                    return true;
                });
            if(transferred!=TransferStatus::verified)return Status::failed;
            out=ResourceValue{r.sequence};return Status::ok;
        }
        case Method::insert_object:{
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=5||!valid_arg<ResourceValue>(r.arguments[0])||!valid_arg<ResourceValue>(r.arguments[1])||
               !valid_arg<NullValue>(r.arguments[2])||!valid_arg<bool>(r.arguments[3])||!valid_arg<bool>(r.arguments[4])||
               std::get<bool>(r.arguments[3])||!std::get<bool>(r.arguments[4]))return Status::invalid_arguments;
            DetachedLease owned;
            if(!detached||leases.resolve(doc,std::get<ResourceValue>(r.arguments[0]),
                [&](const BaseDocument*,const DetachedLease& v){return v.pointer==detached.get();},owned)!=Status::ok)return Status::invalid_receiver;
            const auto parent_id=std::get<ResourceValue>(r.arguments[1]).id;
            auto* parent=parent_id==root_receiver?root:tree.contains(parent_id)?tree.nodes[parent_id-1]:nullptr;
            if(!parent||r.sequence>=tree.nodes.size()||tree.contains(r.sequence))return Status::invalid_arguments;
            // Resolve all dependencies before invalidating old leases. Move
            // detached ownership out so invalidation cannot free the allocation.
            auto resource=std::move(detached);
            invalidate();
            resource.get()->SetName(maxon::String("Object ")+maxon::String::IntToString(static_cast<Int32>(r.sequence)));
            auto* pointer=resource.get();
            const auto kind=scene_kind(pointer);
            if(!kind)return Status::failed;
            const auto transferred=transfer_to_host(resource,[&](BaseObject* node){doc->InsertObject(node,parent,nullptr,false,true);},
                [&](BaseObject* node){
                    SceneNodes after;SceneMaterials am;
                    if(node->GetUp()!=parent||scene_kind(node)!=kind||!after.visit(root->GetDown(),0,0)||
                        !after.precedes(r.sequence+1)||after.count!=tree.count+1||after.identity(node)!=r.sequence||
                        !am.collect(doc,r.sequence+1,after)||am.nodes!=materials.nodes)return false;
                    for(std::size_t i=0;i<tree.nodes.size();++i)if(tree.nodes[i]&&(after.nodes[i]!=tree.nodes[i]||after.parents[i]!=tree.parents[i]))return false;
                    return true;
                });
            if(transferred!=TransferStatus::verified)return Status::failed;
            // SDK return is void. The resource result is a verified ownership
            // transfer receipt, not the native function return value.
            out=ResourceValue{r.sequence};return Status::ok;
        }
        case Method::get_type:{
            if(r.count)return Status::invalid_arguments;
            const BaseObject* target=nullptr;
            if(auto* material=materials.find(r.receiver)){out=std::array<std::int32_t,1>{material->GetType()};return Status::ok;}
            if(r.receiver==root_receiver)target=root;
            else if(tree.contains(r.receiver))target=tree.nodes[r.receiver-1];
            else {
                CacheLease value{};
                if(leases.resolve(doc,ResourceValue{r.receiver},current,value)==Status::ok)target=value.pointer;
                else {
                    DetachedLease owned;
                    if(detached&&leases.resolve(doc,ResourceValue{r.receiver},[&](const BaseDocument*,const DetachedLease& v){return v.pointer==detached.get();},owned)==Status::ok)target=owned.pointer;
                    else {
                        DetachedMaterial material;
                        if(!detached_material||leases.resolve(doc,ResourceValue{r.receiver},[&](const BaseDocument*,const DetachedMaterial& v){return v.pointer==detached_material.get();},material)!=Status::ok)return Status::invalid_receiver;
                        out=std::array<std::int32_t,1>{material.pointer->GetType()};return Status::ok;
                    }
                }
            }
            out=std::array<std::int32_t,1>{target->GetType()};return Status::ok;
        }
        }
        return Status::unknown_signature;
    }
};
}
