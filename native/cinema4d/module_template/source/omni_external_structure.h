#pragma once
// Shared native allocation and ownership transfer for installed plugin types.
// This owner runs only on the isolated external document's SDK thread.
#include "omni_owned_resource.h"
#include "omni_spline_profile.h"
#if __has_include("description/ospline.h")
#include "description/ospline.h"
#else
#include "c4d_objects/description/ospline.h"
#endif
#include "omni_detached_geometry.h"
namespace omni::external {
inline void release_object(BaseObject*& object){BaseObject::Free(object);}
inline void release_material(BaseMaterial*& material){BaseMaterial::Free(material);}
class StructureOwner {
    OwnedResource<BaseObject,release_object> object;
    OwnedResource<BaseMaterial,release_material> material;
    std::uint32_t detached_id=0;
    std::uint32_t next=0x40000000u;
    std::size_t detached_count=0;
    DetachedGeometry detached_geometry;
    const char* mesh_diagnostic_=nullptr;
    bool issue(Result& out,std::size_t count){
        if(next>=0x4ffffffeu)return false;
        detached_id=++next;detached_count=count;out=ResourceValue{detached_id};return true;
    }
    void clear_id(){detached_id=0;detached_count=0;detached_geometry.clear();}
    static bool reference(const Scope& scope,const native_call::Scalar& value,bool want_object,BaseList2D*& out){
        out=nullptr;
        if(valid_arg<native_call::NullValue>(value))return true;
        if(!valid_arg<ResourceValue>(value))return false;
        const auto* e=scope.get(std::get<ResourceValue>(value).id);
        if(!e||(want_object?!e->object:!e->material))return false;
        out=e->node;return true;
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
    void reset_diagnostic(){mesh_diagnostic_=nullptr;}
    const char* diagnostic()const{return mesh_diagnostic_;}
    bool pending()const{return static_cast<bool>(object)||static_cast<bool>(material);}
    Status adopt_geometry(OwnedResource<BaseObject,release_object>&& candidate,Result& out){
        if(pending()||!candidate||candidate.get()->GetDocument()||candidate.get()->GetUp()||candidate.get()->GetNext()||candidate.get()->GetPred()||
           !detached_geometry.capture(candidate.get()))return Status::failed;
        object=std::move(candidate);
        return issue(out,detached_geometry.size())?Status::ok:Status::failed;
    }
    Status allocate_mesh(const modeling::MeshInput& input,Result& out){
        if(pending())return Status::invalid_arguments;
        auto* mesh=PolygonObject::Alloc(input.points,input.polygons);
        if(!mesh)return Status::invalid_arguments;
        OwnedResource<BaseObject,release_object> candidate(mesh);
        if(mesh->GetDocument()||mesh->GetDown()){mesh_diagnostic_="mesh_allocation_membership";return Status::failed;}
        if(!input.write(mesh,&mesh_diagnostic_))return Status::failed;
        const auto status=adopt_geometry(std::move(candidate),out);
        if(status==Status::failed)mesh_diagnostic_=detached_geometry.diagnostic()?detached_geometry.diagnostic():"mesh_adoption";
        return status;
    }
    static bool handles(Method m){
        return m==Method::alloc_spline||m==Method::plugin_at||m==Method::alloc_object||m==Method::alloc_material||
            m==Method::insert_object||m==Method::insert_material||m==Method::remove_element||
            m==Method::free_object||m==Method::free_material;
    }
    Status invoke(BaseDocument* doc,Scope& owner,const Scope& before,Method m,const typed_wire::Request& r,Result& out,
                  GraphOwner& graphs,ParameterOwner& parameters){
        if(m!=Method::remove_element&&r.receiver!=document_receiver)return Status::invalid_receiver;
        if(m==Method::plugin_at)return plugin_at(r,out);
        if(m==Method::alloc_spline){
            if(pending()||r.count<2||r.count>4||
               (r.count>=3&&!valid_arg<native_call::IndexBuffer>(r.arguments[2]))||
               (r.count==4&&!valid_arg<native_call::RealBuffer>(r.arguments[3]))||
               !valid_arg<native_call::RealBuffer>(r.arguments[0])||
               !valid_arg<TextValue>(r.arguments[1]))return Status::invalid_arguments;
            const auto& xyz=std::get<native_call::RealBuffer>(r.arguments[0]).values;
            const auto& name=std::get<TextValue>(r.arguments[1]).value;
            if(xyz.size()<6||xyz.size()%3)return Status::invalid_arguments;
            for(double x:xyz)if(!std::isfinite(x)||std::abs(x)>1e7)return Status::invalid_arguments;
            SPLINETYPE kind=SPLINETYPE::LINEAR;
            if(name=="CUBIC")kind=SPLINETYPE::CUBIC;
            else if(name=="AKIMA")kind=SPLINETYPE::AKIMA;
            else if(name=="BSPLINE")kind=SPLINETYPE::BSPLINE;
            else if(name=="BEZIER")kind=SPLINETYPE::BEZIER;
            else if(name!="LINEAR")return Status::invalid_arguments;
            const auto count=static_cast<Int32>(xyz.size()/3);
            const std::vector<std::int32_t> open={count,0};
            const SplineProfile profile{r.count>=3?std::get<native_call::IndexBuffer>(r.arguments[2]).values:open,
                r.count==4?&std::get<native_call::RealBuffer>(r.arguments[3]).values:nullptr};
            if(!profile.valid(xyz.size()/3,kind==SPLINETYPE::BEZIER))return Status::invalid_arguments;
            graphs.invalidate();
            auto* spline=SplineObject::Alloc(count,kind);
            if(!spline)return Status::failed;
            OwnedResource<BaseObject,release_object> candidate(spline);
            if(profile.layout.size()==2&&profile.layout[1])
                spline->GetDataInstanceRef().SetBool(SPLINEOBJECT_CLOSED,true);
            if(!profile.write(spline))return Status::failed;
            auto* points=spline->GetPointW();
            if(!points)return Status::failed;
            for(Int32 i=0;i<count;++i)points[i]=Vector(xyz[3*i],xyz[3*i+1],xyz[3*i+2]);
            spline->Message(MSG_UPDATE);
            const auto* actual=spline->GetPointR();
            if(!actual||spline->GetPointCount()!=count||spline->GetInterpolationType()!=kind||!profile.verify(spline))return Status::failed;
            for(Int32 i=0;i<count;++i)
                if(!equal_vector(copied(actual[i]),{xyz[3*i],xyz[3*i+1],xyz[3*i+2]}))return Status::failed;
            return adopt_geometry(std::move(candidate),out);
        }
        if(m==Method::alloc_object||m==Method::alloc_material){
            if(pending()||r.count!=1)return Status::invalid_arguments;
            const bool obj=m==Method::alloc_object;
            Int32 type=0;
            if(valid_arg<std::int32_t>(r.arguments[0]))type=std::get<std::int32_t>(r.arguments[0]);
            else if(!obj&&valid_arg<TextValue>(r.arguments[0])&&std::get<TextValue>(r.arguments[0]).value=="Mmaterial")type=Mmaterial;
            else if(obj&&valid_arg<TextValue>(r.arguments[0])){
                const auto& symbol=std::get<TextValue>(r.arguments[0]).value;
#define OMNI_RESOLVE_OBJECT(id) if(symbol==#id)type=id;
                OMNI_MODELING_OBJECT_TYPES(OMNI_RESOLVE_OBJECT)
#undef OMNI_RESOLVE_OBJECT
            }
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
            if(r.count!=1||(m==Method::free_object?
                !native_call::owned_argument(r.arguments[0],detached_id,object):
                !native_call::owned_argument(r.arguments[0],detached_id,material)))return Status::invalid_arguments;
            if(m==Method::free_object&&!object)return Status::invalid_receiver;
            if(m==Method::free_material&&!material)return Status::invalid_receiver;
            graphs.invalidate();object.reset();material.reset();clear_id();
            out=VoidValue{};return Status::ok;
        }
        if(m==Method::remove_element){
            const auto* e=before.get(r.receiver);
            if(!e)return Status::invalid_receiver;
            if(r.count||pending())return Status::invalid_arguments;
            if(e->material)for(const auto& item:before.entries)if(item.object){
                int count=0;
                for(auto* tag=item.object->GetFirstTag();tag;tag=tag->GetNext()){
                    if(++count>1024)return Status::invalid_arguments;
                    if(tag->GetType()==Ttexture&&static_cast<TextureTag*>(tag)->GetMaterial()==e->material)
                        return Status::invalid_arguments;
                }
            }
            std::vector<std::uint32_t> removed{e->id};
            for(const auto& item:before.entries)
                if(item.parent&&std::find(removed.begin(),removed.end(),item.parent)!=removed.end())removed.push_back(item.id);
            std::uint32_t active_camera=0;
            for(auto id:removed){
                const auto* candidate=before.get(id);
                if(candidate&&candidate->object&&candidate->object->GetType()==Ocamera){
                    if(!SceneCamera::read(doc,before,active_camera))return Status::failed;
                    break;
                }
            }
            if(!before.preserves_procedural_links(removed))return Status::invalid_arguments;
            for(auto id:removed)if(id==active_camera||graphs.references(id)||parameters.references(id))return Status::invalid_arguments;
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
            if(r.count!=5||!native_call::owned_argument(r.arguments[0],detached_id,object)||!flag(r.arguments[3],false)||!flag(r.arguments[4],true))return Status::invalid_arguments;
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
            bool prepared=true;
            auto result=transfer_to_host(object,[&](BaseObject* node){
                doc->InsertObject(node,p,pred,false,true);
                // Public MoGraph initialization switches a newly allocated
                // Plain Effector from legacy falloff mode to Fields.
                if(node->GetType()==Omgplain)prepared=node->Message(MSG_MENUPREPARE,doc);
            },[&](BaseObject* node){
                return prepared&&after.collect(doc,&before)&&after.entries.size()==before.entries.size()+count&&after.preserves(before,{})&&
                    after.identity(node)&&node->GetUp()==expected_parent&&(!pred||node->GetPred()==pred)&&detached_geometry.matches(node);
            });
            clear_id();
            if(result!=TransferStatus::verified)return Status::failed;
            out=ResourceValue{after.identity(target)};owner=std::move(after);return Status::ok;
        }
        if(m==Method::insert_material){
            if(r.count!=3||!native_call::owned_argument(r.arguments[0],detached_id,material)||!flag(r.arguments[2],false))return Status::invalid_arguments;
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
