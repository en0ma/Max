#pragma once
// External document owner: no synthetic names, root or managed-kind requirement.
// IDs are session-local monotonic element identities, never pointers or persisted claims.
#include "omni_generated_external.h"
#include "omni_desktop_timeline.h"
#include "omni_generated_desktop.h"
#include "customgui_pla.h"
#if __has_include("description/ckpla.h")
#include "description/ckpla.h"
#else
#include "c4d_base/description/ckpla.h"
#endif
#if __has_include("description/zmultipass.h")
#include "description/zmultipass.h"
#else
#include "c4d_base/description/zmultipass.h"
#endif
#include "omni_pass_order.h"
#if __has_include("description/olight.h")
#include "description/olight.h"
#else
#include "c4d_objects/description/olight.h"
#endif
#include "lib_ca.h"
#include "customgui_field.h"
#if __has_include("description/flbase.h")
#include "description/flbase.h"
#else
#include "c4dplugin/description/flbase.h"
#endif
#include "c4d_fielddata.h"
#include "omni_field_tree.h"
#include "omni_constraint_targets.h"
#if __has_include("description/tcaconstraint.h")
#include "description/tcaconstraint.h"
#include "description/tcaik.h"
#else
#include "ca/description/tcaconstraint.h"
#include "ca/description/tcaik.h"
#endif
#include "c4d_baseeffectordata.h"
#include "omni_motion_page.h"
#include "lib_instanceobject.h"
#include "omni_weight_snapshot.h"
#include "omni_snapshot_pages.h"
#include "omni_pla_upload.h"
#include "omni_pla_keys.h"
#include "omni_native_artifacts.h"
#include "omni_cinema_parameters.h"
#include "omni_native_command.h"
#include "omni_native_resources.h"
#include <vector>
#include "description/trigidbody.h"
#if __has_include("description/tphong.h")
#include "description/tphong.h"
#else
#include "c4d_base/description/tphong.h"
#endif
#if __has_include("omni_graph_build_config.h")
#include "omni_graph_build_config.h"
#endif
#ifndef OMNI_GRAPH_AVAILABLE
#define OMNI_GRAPH_AVAILABLE 0
#endif
#if OMNI_GRAPH_AVAILABLE
#include "maxon/nodesgraph.h"
#include "maxon/assets.h"
#endif
#include "omni_mesh_topology.h"
namespace omni::external {
using native_call::Status;
using native_call::Result;
using native_call::ResourceValue;
using native_call::VectorValue;
using native_call::VoidValue;
using native_call::TextValue;
using native_call::valid_arg;
namespace fs=std::filesystem;
constexpr std::uint32_t document_receiver=0x7fffffffu;
constexpr std::size_t max_elements=1024;
constexpr std::uint32_t max_element_id=9999;
struct Element {
    BaseList2D* node=nullptr;
    BaseObject* object=nullptr;
    BaseMaterial* material=nullptr;
    std::uint32_t parent=0;
    std::uint32_t id=0;
};
// Use the public head/child/mask accessors; never issue a layer pointer lease.
inline bool field_values(const GeData& data,const BaseDocument* doc,auto resolve,std::vector<double>& out,bool strict=false){
    if(data.GetType()!=CUSTOMDATATYPE_FIELDLIST||!doc)return false;
    const auto* fields=data.GetCustomDataType<FieldList>();
    if(!fields)return false;
    auto first=[](const GeListHead* h)->const FieldLayer*{
        return h?static_cast<const FieldLayer*>(h->GetFirst()):nullptr;
    };
    return field_tree<FieldList,const FieldLayer>(*fields,first,doc,resolve,out,strict,DA_NIL);
}
template<class Resolve>
bool constraint_links(const BaseTag* tag,const BaseDocument* doc,Resolve resolve,std::vector<std::pair<Int32,unsigned>>& out){
    out.clear();
    if(!tag||(tag->GetType()!=Tcaconstraint&&tag->GetType()!=Tcaik)||!doc)return false;
    const auto& data=tag->GetDataInstanceRef();
    for(Int32 i=0;i<=4096;++i){
        const auto key=data.GetIndexId(i);
        if(key==NOTOK)return true;
        const auto* value=data.GetIndexData(i);
        if(!value)return false;
        if(value->GetType()!=DA_ALIASLINK)continue;
        const auto* target=value->GetLink(doc);
        const auto id=resolve(target);
        if((target&&!id)||std::any_of(out.begin(),out.end(),[&](auto row){return row.first==key;}))return false;
        out.emplace_back(key,id);
    }
    return false;
}
struct Scope {
    BaseDocument* document=nullptr;
    std::vector<Element> entries;
    std::uint32_t high_water=0;
    bool add(Element item,const Scope* prior) {
        if(entries.size()>=max_elements||identity(item.node))return false;
        item.id=prior?prior->identity(item.node):0;
        if(!item.id){if(high_water>=max_element_id)return false;item.id=++high_water;}
        entries.push_back(item);return true;
    }
    bool objects(BaseObject* first,std::uint32_t parent,unsigned depth,const Scope* prior) {
        if(depth>64)return false;
        for(auto* p=first;p;p=p->GetNext()) {
            if(!add({p,p,nullptr,parent,0},prior))return false;
            const auto id=entries.back().id;
            if(p->GetDown()&&!objects(p->GetDown(),id,depth+1,prior))return false;
        }
        return true;
    }
    bool collect(BaseDocument* doc,const Scope* prior=nullptr) {
        document=doc;entries.clear();high_water=prior?prior->high_water:0;
        if(!doc||!objects(doc->GetFirstObject(),0,0,prior))return false;
        for(auto* p=doc->GetFirstMaterial();p;p=p->GetNext())
            if(!add({p,nullptr,p,0,0},prior))return false;
        return true;
    }
    std::uint32_t identity(const BaseList2D* p)const {
        if(p)for(const auto& entry:entries)if(entry.node==p)return entry.id;
        return 0;
    }
    const Element* get(std::uint32_t id)const{
        if(id)for(const auto& entry:entries)if(entry.id==id)return &entry;
        return nullptr;
    }
    bool permits_instance(std::uint32_t owner,std::uint32_t target)const{
        return safe_dependencies(entries,owner,target,[&](const Element& entry,auto push){
            if(!entry.object)return false;
            if(entry.object->GetType()==Oinstance){
                const auto* link=static_cast<const InstanceObject*>(entry.object)->GetReferenceObject(document);
                if(link&&!push(identity(link)))return false;
            }
            int tags=0;
            for(auto* tag=entry.object->GetFirstTag();tag;tag=tag->GetNext()){
                if(++tags>1024)return false;
                if(tag->GetType()==Tcaconstraint||tag->GetType()==Tcaik){
                    std::vector<std::pair<Int32,unsigned>> links;
                    if(!constraint_links(tag,document,[&](const BaseList2D* p){return identity(p);},links))return false;
                    for(const auto& link:links)if(link.second&&!push(link.second))return false;
                    continue;
                }
                if(tag->GetType()!=Tweights)continue;
                auto* rig=static_cast<CAWeightTag*>(tag);
                const int count=rig->GetJointCount();
                if(count<0||count>1024)return false;
                for(int i=0;i<count;++i)if(!push(identity(rig->GetJoint(i,document))))return false;
            }
            // A light's inclusion mask filters illumination, not evaluation.
            if(entry.object->GetType()==Olight)return true;
            const auto& data=entry.object->GetDataInstanceRef();
            for(Int32 i=0;i<=4096;++i){
                if(data.GetIndexId(i)==NOTOK)return true;
                const auto* value=data.GetIndexData(i);
                if(!value)return false;
                if(value->GetType()==CUSTOMDATATYPE_FIELDLIST){
                    std::vector<double> field;
                    if(!field_values(*value,document,[&](const BaseList2D* target){return identity(target);},field,true))return false;
                    for(std::size_t i=10;i<field.size();i+=11)if(field[i]&&!push(static_cast<unsigned>(field[i])))return false;
                    continue;
                }
                if(value->GetType()!=CUSTOMDATATYPE_INEXCLUDE_LIST)continue;
                const auto* list=value->GetCustomDataType<InExcludeData>();
                if(!list||list->GetObjectCount()<0||list->GetObjectCount()>4096)return false;
                for(Int32 j=0;j<list->GetObjectCount();++j)
                    if(!push(identity(list->ObjectFromIndex(document,j))))return false;
            }
            return false;
        });
    }
    bool preserves_procedural_links(const std::vector<std::uint32_t>& removed)const{
        auto gone=[&](unsigned id){return std::find(removed.begin(),removed.end(),id)!=removed.end();};
        for(const auto& entry:entries){
            if(!entry.object||gone(entry.id))continue;
            int n=0;
            for(auto* tag=entry.object->GetFirstTag();tag;tag=tag->GetNext()){
                if(++n>1024)return false;
                if(tag->GetType()!=Tcaconstraint&&tag->GetType()!=Tcaik)continue;
                std::vector<std::pair<Int32,unsigned>> links;
                if(!constraint_links(tag,document,[&](const BaseList2D* p){return identity(p);},links))return false;
                for(const auto& link:links)if(gone(link.second))return false;
            }
            const auto& data=entry.object->GetDataInstanceRef();
            for(Int32 i=0;i<=4096;++i){
                if(data.GetIndexId(i)==NOTOK)break;
                if(i==4096)return false;
                const auto* value=data.GetIndexData(i);
                if(!value)return false;
                if(value->GetType()!=CUSTOMDATATYPE_FIELDLIST)continue;
                std::vector<double> fields;
                if(!field_values(*value,document,[&](const BaseList2D* p){return identity(p);},fields,true))return false;
                for(std::size_t j=10;j<fields.size();j+=11)if(gone(static_cast<unsigned>(fields[j])))return false;
            }
        }
        return true;
    }
    bool same_members(const Scope& other)const {
        if(entries.size()!=other.entries.size())return false;
        for(std::size_t i=0;i<entries.size();++i)
            if(entries[i].node!=other.entries[i].node||entries[i].parent!=other.entries[i].parent||entries[i].id!=other.entries[i].id)return false;
        return true;
    }
    // Reopened SDK pointers are different. Align only after independently
    // observing matching traversal order, family and parent positions.
    bool align(const Scope& source) {
        if(entries.size()!=source.entries.size())return false;
        for(std::size_t i=0;i<entries.size();++i){
            const auto& a=entries[i];
            const auto& b=source.entries[i];
            if((a.object!=nullptr)!=(b.object!=nullptr)||a.node->GetType()!=b.node->GetType()||a.node->GetName()!=b.node->GetName())return false;
            std::uint32_t parent=0;
            if(a.parent){
                if(a.parent>i)return false;
                parent=source.entries[a.parent-1].id;
            }
            if(parent!=b.parent)return false;
        }
        for(std::size_t i=0;i<entries.size();++i){
            entries[i].id=source.entries[i].id;
            entries[i].parent=source.entries[i].parent;
        }
        high_water=source.high_water;return true;
    }
    bool preserves(const Scope& before,const std::vector<std::uint32_t>& removed)const {
        std::size_t index=0;
        for(const auto& old:before.entries){
            if(std::find(removed.begin(),removed.end(),old.id)!=removed.end()){
                if(get(old.id))return false;
                continue;
            }
            while(index<entries.size()&&!before.get(entries[index].id))++index;
            if(index==entries.size())return false;
            const auto& actual=entries[index++];
            if(actual.id!=old.id||actual.node!=old.node||actual.parent!=old.parent)return false;
        }
        for(;index<entries.size();++index)if(before.get(entries[index].id))return false;
        return true;
    }
};
inline VectorValue copied(const Vector& v){return {v.x,v.y,v.z};}
inline bool near(double a,double b){return std::isfinite(a)&&std::isfinite(b)&&std::abs(a-b)<=1e-7+1e-12*std::abs(a);}
inline bool equal_vector(const VectorValue& a,const VectorValue& b){
    for(std::size_t i=0;i<3;++i)if(!near(a[i],b[i]))return false;
    return true;
}
inline constexpr Int32 material_channels[]={CHANNEL_COLOR,CHANNEL_DIFFUSION,CHANNEL_LUMINANCE,CHANNEL_TRANSPARENCY,CHANNEL_REFLECTION,CHANNEL_ENVIRONMENT,CHANNEL_FOG,CHANNEL_BUMP,CHANNEL_NORMAL,CHANNEL_ALPHA,CHANNEL_GLOW,CHANNEL_DISPLACEMENT};
inline unsigned channel_mask(Material* material){
    unsigned mask=0;
    for(auto channel:material_channels)mask=mask*2+unsigned(material->GetChannelState(channel));
    return mask;
}
struct Observation {
    struct Row {
        maxon::String name;
        Int32 type=0;
        bool multi_instance=false;
        unsigned channels=0;
        std::vector<unsigned> assignments;
        std::vector<WeightSnapshot> rigs;
        std::vector<double> optics;
        std::vector<double> light;
        std::vector<double> fields;
        std::vector<double> constraints;
        std::vector<double> instance_colors;
        std::vector<double> instance_matrices;
        std::uint32_t instance_target=0;
        std::uint32_t parent=0;
        bool object=false;
        VectorValue pos{};
        VectorValue rot{};
        VectorValue scale{};
        std::vector<Int32> tag_types;
        std::vector<maxon::String> tag_names;
        std::vector<Int32> shader_types;
        std::vector<std::size_t> shader_parents;
        std::vector<double> mesh;
        std::vector<double> mesh_tags;
        std::vector<double> topology;
        VectorValue frozen_pos{};
        VectorValue frozen_rot{};
        VectorValue frozen_scale{};
        std::vector<maxon::String> shader_names;
        std::vector<std::size_t> track_parents;
        std::vector<DescID> track_ids;
        std::vector<curve_observation::Track> tracks;
    };
    std::vector<Row> rows;
    Int32 fps=0;double seconds=0;
    static bool observe_shaders(BaseShader* first,std::size_t parent,Row& row,std::vector<BaseShader*>& seen,unsigned depth=0){
        if(depth>=32)return false;
        for(auto* shader=first;shader;shader=shader->GetNext()){
            if(seen.size()>=1024||std::find(seen.begin(),seen.end(),shader)!=seen.end())return false;
            seen.push_back(shader);
            row.shader_types.push_back(shader->GetType());row.shader_names.push_back(shader->GetName());row.shader_parents.push_back(parent);
            auto* child=shader->GetDown();
            if(child&&!observe_shaders(child,seen.size(),row,seen,depth+1))return false;
        }
        return true;
    }
    static bool observe_mesh(BaseObject* object,std::vector<double>& out,std::size_t& budget){
        if(object->GetType()==Ospline){
            const auto* spline=static_cast<const SplineObject*>(object);
            const auto count=spline->GetPointCount();
            const auto segments=spline->GetSegmentCount();
            const auto tangents=spline->GetTangentCount();
            if(count<0||segments<0||tangents<0)return false;
            const std::size_t size=5+3ull*count+2ull*segments+6ull*tangents;
            if(size>budget)return false;
            const auto* points=spline->GetPointR();
            const auto* segment=spline->GetSegmentR();
            const auto* tangent=spline->GetTangentR();
            if((count&&!points)||(segments&&!segment)||(tangents&&!tangent))return false;
            budget-=size;
            out.insert(out.end(),{static_cast<double>(count),static_cast<double>(segments),static_cast<double>(tangents),
                static_cast<double>(spline->GetInterpolationType()),spline->IsClosed()?1.0:0.0});
            for(Int32 i=0;i<count;++i)for(auto v:copied(points[i])){if(!std::isfinite(v))return false;out.push_back(v);}
            std::size_t total=0;
            for(Int32 i=0;i<segments;++i){
                if(segment[i].cnt<0)return false;
                total+=static_cast<std::size_t>(segment[i].cnt);
                if(total>static_cast<std::size_t>(count))return false;
                out.push_back(segment[i].cnt);out.push_back(segment[i].closed?1.0:0.0);
            }
            if(segments&&total!=static_cast<std::size_t>(count))return false;
            for(Int32 i=0;i<tangents;++i)for(const auto& v:{tangent[i].vl,tangent[i].vr})
                for(auto x:copied(v)){if(!std::isfinite(x))return false;out.push_back(x);}
            return true;
        }
        if(object->GetType()!=Opolygon)return true;
        const auto* mesh=static_cast<const PolygonObject*>(object);
        const auto count=mesh->GetPointCount();
        const auto faces=mesh->GetPolygonCount();
        if(count<0||faces<0)return false;
        const std::size_t size=2+3ull*count+4ull*faces;
        if(size>budget)return false;
        budget-=size;
        const auto* points=mesh->GetPointR();const auto* polygons=mesh->GetPolygonR();
        if((count&&!points)||(faces&&!polygons))return false;
        out.push_back(count);out.push_back(faces);
        for(Int32 i=0;i<count;++i)for(auto x:copied(points[i])){if(!std::isfinite(x))return false;out.push_back(x);}
        for(Int32 i=0;i<faces;++i)for(auto index:{polygons[i].a,polygons[i].b,polygons[i].c,polygons[i].d}){
            if(index<0||index>=count)return false;
            out.push_back(index);
        }
        return true;
    }
    // Copy only documented public UVW corner data and Phong settings.
    // Unknown tag payloads remain outside this observation contract.
    static bool observe_mesh_tags(BaseObject* object,std::vector<double>& out,std::size_t& budget,const BaseTag* selected=nullptr,std::size_t* start=nullptr){
        if(object->GetType()!=Opolygon)return true;
        const auto* mesh=static_cast<const PolygonObject*>(object);
        std::size_t seen=0;
        for(auto* tag=object->GetFirstTag();tag;tag=tag->GetNext()){
            if(++seen>1024)return false;
            if(selected==tag&&start)*start=out.size()+2;
            if(tag->GetType()==Tuvw){
                auto* uvw=static_cast<UVWTag*>(tag);
                const auto count=uvw->GetDataCount();
                if(count<0||count!=mesh->GetPolygonCount()||2+12ull*count>budget)return false;
                budget-=2+12ull*count;
                out.push_back(Tuvw);out.push_back(count);
                const auto handle=uvw->GetDataAddressR();
                if(count&&!handle)return false;
                for(Int32 i=0;i<count;++i){
                    UVWStruct corners;
                    UVWTag::Get(handle,i,corners);
                    for(const auto& v:{corners.a,corners.b,corners.c,corners.d})
                        for(auto x:copied(v)){if(!std::isfinite(x))return false;out.push_back(x);}
                }
                if(!mesh_topology::selection(&uvw->GetPinSelection(),4*count,out,budget))return false;
            }else if(tag->GetType()==Tnormal){
                const auto* normal=static_cast<const NormalTag*>(tag);
                const auto count=normal->GetDataCount();
                if(count<0||count!=mesh->GetPolygonCount()||2+12ull*count>budget)return false;
                budget-=2+12ull*count;
                out.push_back(Tnormal);out.push_back(count);
                const auto handle=normal->GetDataAddressR();
                if(count&&!handle)return false;
                for(Int32 i=0;i<count;++i){
                    NormalStruct corners;
                    NormalTag::Get(handle,i,corners);
                    for(const auto& v:{corners.a,corners.b,corners.c,corners.d})
                        for(auto x:copied(v)){if(!std::isfinite(x))return false;out.push_back(x);}
                }
            }else if(tag->GetType()==Tvertexmap){
                const auto* weights=static_cast<const VertexMapTag*>(tag);
                const auto count=weights->GetDataCount();
                if(count<0||count!=mesh->GetPointCount()||2+static_cast<std::size_t>(count)>budget)return false;
                budget-=2+static_cast<std::size_t>(count);
                out.push_back(Tvertexmap);out.push_back(count);
                const auto* data=weights->GetDataAddressR();
                if(count&&!data)return false;
                for(Int32 i=0;i<count;++i){
                    if(!std::isfinite(data[i]))return false;
                    out.push_back(data[i]);
                }
            }else if(tag->GetType()==Tphong){
                if(budget<5)return false;
                budget-=5;out.push_back(Tphong);
                for(auto id:{PHONGTAG_PHONG_ANGLELIMIT,PHONGTAG_PHONG_ANGLE,PHONGTAG_PHONG_USEEDGES,PHONGTAG_STYLE}){
                    GeData value;
                    DescID parameter;
                    parameter.PushId(DescLevel(id));
                    if(!tag->GetParameter(parameter,value,DESCFLAGS_GET::NONE))return false;
                    if(id==PHONGTAG_PHONG_ANGLE){
                        if(value.GetType()!=DA_REAL)return false;
                        const auto angle=value.GetFloat();
                        if(!std::isfinite(angle))return false;
                        out.push_back(angle);
                    }else {
                        if(value.GetType()!=DA_LONG)return false;
                        out.push_back(value.GetInt32());
                    }
                }
            }
        }
        return true;
    }
    bool collect(BaseDocument* doc,const Scope& scope){
        rows.clear();std::size_t budget=mesh_topology::observation_limit;
        std::size_t key_budget=32768;
        std::size_t data_budget=4194304;
        auto resolve=[&](const BaseList2D* p){return scope.identity(p);};
        auto observe_data=[&](const CKey* key,std::vector<double>& tokens){
            gedata_observation::Snapshot snapshot;
            if(!gedata_observation::value(key->GetGeData(),doc,resolve,snapshot)||snapshot.tokens.size()>data_budget)return false;
            data_budget-=snapshot.tokens.size();tokens=std::move(snapshot.tokens);return true;
        };
        fps=doc->GetFps();seconds=doc->GetTime().Get();
        if(!std::isfinite(seconds)||fps<=0)return false;
        for(const auto& item:scope.entries){
            Row row;
            if(item.material&&item.material->GetType()==Mmaterial)
                row.channels=channel_mask(static_cast<Material*>(item.material));
            row.name=item.node->GetName();row.type=item.node->GetType();row.parent=item.parent;row.object=item.object!=nullptr;
            if(item.object){
                const auto& data=item.object->GetDataInstanceRef();
                for(Int32 i=0;i<=4096;++i){
                    const auto key=data.GetIndexId(i);
                    if(key==NOTOK)break;
                    if(i==4096)return false;
                    const auto* value=data.GetIndexData(i);
                    if(!value)return false;
                    if(value->GetType()!=CUSTOMDATATYPE_FIELDLIST)continue;
                    std::vector<double> field;
                    if(!field_values(*value,doc,resolve,field)||field.size()+2>budget)return false;
                    budget-=field.size()+2;
                    row.fields.push_back(key);row.fields.push_back(field.size());
                    row.fields.insert(row.fields.end(),field.begin(),field.end());
                }
                if(item.object->GetType()==Ocamera){
                    const auto* cam=static_cast<const CameraObject*>(item.object);
                    const auto offset=cam->GetOffset();
                    row.optics={double(cam->GetProjection()),cam->GetZoom(),cam->GetFocus(),cam->GetAperture(),
                                offset.x,offset.y,offset.z};
                    for(double v:row.optics)if(!std::isfinite(v))return false;
                }
                if(item.object->GetType()==Olight){
                    const auto& bc=item.object->GetDataInstanceRef();
                    gedata_observation::Snapshot state;
                    for(Int32 key:{Int32(LIGHT_TYPE),Int32(LIGHT_COLOR),Int32(LIGHT_BRIGHTNESS),Int32(LIGHT_SHADOWTYPE),
                                   Int32(LIGHT_TEMPERATURE),Int32(LIGHT_DETAILS_OUTERANGLE)}){
                        const auto* value=bc.GetDataPointer(key);
                        if(!state.add(value?1:0)||(value&&!gedata_observation::value(*value,doc,resolve,state)))return false;
                    }
                    row.light=std::move(state.tokens);
                }
                if(item.object->GetType()==Oinstance){
                    const auto* instance=static_cast<const InstanceObject*>(item.object);
                    row.multi_instance=instance->IsMultiInstance();
                    if(row.multi_instance&&!observe_matrices(instance->GetInstanceMatrices(),instance->GetInstanceCount(),
                                                            budget,row.instance_matrices))return false;
                    if(row.multi_instance&&!observe_colors(instance->GetInstanceColors(),instance->GetInstanceCount(),
                                                          budget,row.instance_colors))return false;
                    const auto* target=instance->GetReferenceObject(doc);
                    row.instance_target=scope.identity(target);
                    if(target&&(!row.instance_target||!scope.permits_instance(item.id,row.instance_target)||target->GetDocument()!=doc))return false;
                }
                row.frozen_pos=copied(item.object->GetFrozenPos());row.frozen_rot=copied(item.object->GetFrozenRot());row.frozen_scale=copied(item.object->GetFrozenScale());
                if(!observe_mesh(item.object,row.mesh,budget)||!observe_mesh_tags(item.object,row.mesh_tags,budget)||!equal_vector(row.frozen_pos,row.frozen_pos)||!equal_vector(row.frozen_rot,row.frozen_rot)||!equal_vector(row.frozen_scale,row.frozen_scale))return false;
                if(item.object->GetType()==Opolygon&&!mesh_topology::observe(static_cast<PolygonObject*>(item.object),row.topology,budget))return false;
                row.pos=copied(item.object->GetRelPos());row.rot=copied(item.object->GetRelRot());row.scale=copied(item.object->GetRelScale());
                for(auto* tag=item.object->GetFirstTag();tag;tag=tag->GetNext()){
                    if(row.tag_types.size()>=1024)return false;
                    if(tag->GetType()==Ttexture){
                        auto* material=static_cast<TextureTag*>(tag)->GetMaterial();
                        const auto id=scope.identity(material);
                        if(material&&!id)return false;
                        row.assignments.push_back(id);
                    }
                    if(tag->GetType()==Tcaconstraint||tag->GetType()==Tcaik){
                        std::vector<std::pair<Int32,unsigned>> links;
                        if(!constraint_links(tag,doc,resolve,links)||2+2*links.size()>budget)return false;
                        budget-=2+2*links.size();
                        row.constraints.push_back(row.tag_types.size());row.constraints.push_back(links.size());
                        for(auto [key,id]:links){row.constraints.push_back(key);row.constraints.push_back(id);}
                    }
                    if(tag->GetType()==Tweights){
                        if(!item.object->IsInstanceOf(Opoint))return false;
                        row.rigs.emplace_back();
                        if(!row.rigs.back().collect(static_cast<CAWeightTag*>(tag),doc,
                            static_cast<PointObject*>(item.object)->GetPointCount(),budget,resolve))return false;
                    }
                    row.tag_types.push_back(tag->GetType());row.tag_names.push_back(tag->GetName());
                }
                if(!equal_vector(row.pos,row.pos)||!equal_vector(row.rot,row.rot)||!equal_vector(row.scale,row.scale))return false;
            }
            std::vector<BaseShader*> seen;
            if(!observe_shaders(item.node->GetFirstShader(),0,row,seen))return false;
            // Bind each curve to its owner ordinal in the independently
            // observed tag list or depth-first shader traversal.
            auto observe_tracks=[&](BaseList2D* owner,std::size_t ordinal){
              for(auto* track=owner->GetFirstCTrack();track;track=track->GetNext()){
                if(track->GetObject()!=owner)return false;
                row.track_parents.push_back(ordinal);
                if(row.track_ids.size()>=1024)return false;
                curve_observation::Track observed;
                const bool plugin=track->GetTrackCategory()==CTRACK_CATEGORY_PLUGIN;
                auto capture=[&](const CKey* key,std::vector<double>& tokens){
                    if(!plugin)return observe_data(key,tokens);
                    if(!curve_observation::pla_payload(key,owner,tokens)||tokens.size()>data_budget)return false;
                    data_budget-=tokens.size();return true;
                };
                if(!curve_observation::collect(track,observed,key_budget,capture,plugin))return false;
                row.track_ids.push_back(track->GetDescriptionID());
                row.tracks.push_back(std::move(observed));
              }
              return true;
            };
            if(!observe_tracks(item.node,0))return false;
            std::size_t ordinal=0;
            if(item.object)for(auto* tag=item.object->GetFirstTag();tag;tag=tag->GetNext()){
                if(++ordinal>row.tag_types.size()||!observe_tracks(tag,ordinal))return false;
            }
            if(ordinal!=row.tag_types.size())return false;
            for(auto* shader:seen)if(!observe_tracks(shader,++ordinal))return false;
            rows.push_back(std::move(row));
        }
        return true;
    }
    bool equal(const Observation& other)const{
        if(fps!=other.fps||!near(seconds,other.seconds)||rows.size()!=other.rows.size())return false;
        for(std::size_t i=0;i<rows.size();++i){
            const auto& a=rows[i];const auto& b=other.rows[i];
            if(a.light!=b.light||a.fields!=b.fields||a.constraints!=b.constraints||a.optics.size()!=b.optics.size())return false;
            for(std::size_t j=0;j<a.optics.size();++j)if(!near(a.optics[j],b.optics[j]))return false;
            if(a.channels!=b.channels||a.assignments!=b.assignments)return false;
            if(a.rigs!=b.rigs||a.instance_colors.size()!=b.instance_colors.size())return false;
            for(std::size_t j=0;j<a.instance_colors.size();++j)if(!near(a.instance_colors[j],b.instance_colors[j]))return false;
            if(a.multi_instance!=b.multi_instance||a.instance_matrices.size()!=b.instance_matrices.size())return false;
            for(std::size_t j=0;j<a.instance_matrices.size();++j)
                if(!near(a.instance_matrices[j],b.instance_matrices[j]))return false;
            if(a.instance_target!=b.instance_target||a.name!=b.name||a.type!=b.type||a.parent!=b.parent||a.object!=b.object||a.tag_types!=b.tag_types||a.tag_names!=b.tag_names||a.shader_types!=b.shader_types||a.shader_names!=b.shader_names||a.shader_parents!=b.shader_parents||a.track_parents!=b.track_parents||a.track_ids!=b.track_ids||a.mesh.size()!=b.mesh.size()||a.mesh_tags.size()!=b.mesh_tags.size()||a.topology!=b.topology||
               !equal_vector(a.frozen_pos,b.frozen_pos)||!equal_vector(a.frozen_rot,b.frozen_rot)||!equal_vector(a.frozen_scale,b.frozen_scale)||
               !equal_vector(a.pos,b.pos)||!equal_vector(a.rot,b.rot)||!equal_vector(a.scale,b.scale))return false;
            for(std::size_t j=0;j<a.mesh.size();++j)if(!near(a.mesh[j],b.mesh[j]))return false;
            for(std::size_t j=0;j<a.mesh_tags.size();++j)if(!near(a.mesh_tags[j],b.mesh_tags[j]))return false;
            if(a.tracks.size()!=b.tracks.size())return false;
            for(std::size_t j=0;j<a.tracks.size();++j)if(!a.tracks[j].equal(b.tracks[j]))return false;
        }
        return true;
    }
};
} // namespace omni::external
#if OMNI_GRAPH_AVAILABLE
#include "omni_external_graph.h"
#else
namespace omni::external {
// The SDK does not contain the graph interfaces. Fail closed; do not
// pretend a no-op is native graph execution.
class GraphOwner {
public:
    void invalidate(){}
    bool references(std::uint32_t)const{return false;}
    bool verify(const Scope&)const{return true;}
    Status invoke(const Scope&,Method,const typed_wire::Request&,Result&){return Status::unknown_signature;}
};
}
#endif
#include "omni_external_parameters.h"
#include "omni_modeling_bulk.h"
#include "lib_takesystem.h"
#include "omni_take_camera.h"
#include "omni_scene_camera.h"
#include "omni_external_structure.h"
#include "omni_external_simulation.h"
#include "omni_external_nested_lists.h"
#include "omni_external_modeling.h"
#include "omni_modeling_results.h"
#include "omni_mesh_readers.h"
#include "omni_modeling_reference.h"
#include "omni_reference_cases.h"
namespace omni::external {
class Owner {
    reference::Comparison comparison;
    BaseDocument* doc;
    fs::path directory;
    Scope initial;
    GraphOwner graphs;
    ParameterOwner parameters;
    StructureOwner structure;
    SceneCamera camera;
    TakeCameras takes;
    TagOwner tags;
    NestedLists nested;
    modeling::Owner modeling_owner;
    PlaUpload pla_upload;
    modeling::MeshUpload upload;
    WeightMapUpload weight_upload;
    const char* weight_diagnostic=nullptr;
    bool cache_changed=false;
    bool ready=false;
    bool saved=false;
    bool clone_on_save=false;
    desktop::Preview desktop_preview;
    Int32 evaluated_frame=-1;
    Int32 evaluation_fps=0;
    bool evaluated()const{return evaluated_frame>=0;}
    // The polygonized artifact is a separately owned static copy. This
    // observer covers polygon points and indices, not live solver internals.
    static bool geometry(const Scope& scope,std::vector<double>& values){
        for(const auto& e:scope.entries){
            if(!e.object)continue;
            if(e.object->GetType()!=Opolygon)continue;
            const auto* mesh=static_cast<const PolygonObject*>(e.object);
            const auto count=mesh->GetPointCount();
            const auto faces=mesh->GetPolygonCount();
            if(count<0||faces<0||values.size()+2+3ull*count+4ull*faces>mesh_topology::observation_limit)return false;
            const auto* points=mesh->GetPointR();const auto* polygons=mesh->GetPolygonR();
            if((count&&!points)||(faces&&!polygons))return false;
            values.push_back(count);values.push_back(faces);
            for(Int32 i=0;i<count;++i){
                const auto v=copied(points[i]);
                for(auto x:v){if(!std::isfinite(x))return false;values.push_back(x);}
            }
            for(Int32 i=0;i<faces;++i){
                for(auto index:{polygons[i].a,polygons[i].b,polygons[i].c,polygons[i].d}){
                    if(index<0||index>=count)return false;values.push_back(index);
                }
            }
        }
        return !values.empty();
    }
    static bool same_geometry(const std::vector<double>& a,const std::vector<double>& b){
        if(a.size()!=b.size())return false;
        for(std::size_t i=0;i<a.size();++i)if(!near(a[i],b[i]))return false;
        return true;
    }
    bool export_evaluated(){
        if(!evaluated()||saved||!near(doc->GetTime().Get(),BaseTime(evaluated_frame,evaluation_fps).Get()))return false;
        auto* clone=doc->Polygonize(false);
        if(!clone||clone==doc)return false;
        struct Guard {BaseDocument* doc;~Guard(){BaseDocument::Free(doc);}} owned{clone};
        Scope scope;
        Observation before;
        Observation after;
        std::vector<double> points;
        std::vector<double> loaded_points;
        if(!scope.collect(clone)||!before.collect(clone,scope)||!geometry(scope,points))return false;
        const auto staged=directory/"evaluated-staged.c4d";
        const auto target=directory/"external-evaluated.c4d";
        if(fs::exists(staged)||fs::is_symlink(staged)||fs::exists(target)||fs::is_symlink(target))return false;
        const Filename path(staged.string().c_str());
        if(!SaveDocument(clone,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT)||
           !fs::is_regular_file(staged)||fs::is_symlink(staged)||!fs::file_size(staged)||fs::file_size(staged)>512ull*1024*1024)return false;
        auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
        if(!loaded)return false;
        Guard reopened{loaded};Scope check;
        if(!check.collect(loaded)||!after.collect(loaded,check)||!before.equal(after)||!geometry(check,loaded_points)||!same_geometry(points,loaded_points))return false;
        fs::rename(staged,target);saved=true;return true;
    }
    Status resource(const Scope& scope,const BaseList2D* p,Result& out){
        const auto id=scope.identity(p);
        if(p&&!id)return Status::failed;
        out=ResourceValue{id};return Status::ok;
    }
    bool save_cached(const Scope& scope){
        if(saved||evaluated()||!cache_changed||!tags.baked()||structure.pending()||tags.pending()||nested.pending()||!tags.verify_caches(scope))return false;
        Observation before;
        Observation after;
        if(!before.collect(doc,scope)||!graphs.verify(scope)||!parameters.verify(scope)||!modeling_owner.verify(scope)||!(camera.verify(doc,scope)&&takes.verify(doc,scope)))return false;
        const auto temp=directory/"cache-staged.c4d";
        const auto target=directory/"external-cached.c4d";
        if(fs::exists(temp)||fs::is_symlink(temp)||fs::exists(target)||fs::is_symlink(target))return false;
        const Filename path(temp.string().c_str());
        if(!SaveDocument(doc,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT)||
           !fs::is_regular_file(temp)||fs::is_symlink(temp)||!fs::file_size(temp)||fs::file_size(temp)>512ull*1024*1024)return false;
        auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
        if(!loaded)return false;
        struct Guard{BaseDocument* doc;~Guard(){BaseDocument::Free(doc);}} reopened{loaded};
        Scope check;
        if(!check.collect(loaded)||!check.align(scope)||!after.collect(loaded,check)||!before.equal(after)||
            doc->GetMinTime()!=loaded->GetMinTime()||doc->GetMaxTime()!=loaded->GetMaxTime()||
            !tags.verify_caches(check)||!graphs.verify(check)||!parameters.verify(check)||!modeling_owner.verify(check)||!(camera.verify(loaded,check)&&takes.verify(loaded,check)))return false;
        Scope live;
        if(!live.collect(doc,&scope)||!live.same_members(scope)||!tags.verify_caches(live)||!(camera.verify(doc,live)&&takes.verify(doc,live)))return false;
        std::vector<double> expected;
        std::vector<double> actual;
        if(!tags.observe_cached_playback(doc,live,expected)||!tags.observe_cached_playback(loaded,check,actual)||
            !same_geometry(expected,actual))return false;
        fs::rename(temp,target);saved=true;return true;
    }
    bool save(const Scope& scope){
        Observation before;
        Observation after;
        Observation current;
        if(saved||cache_changed||structure.pending()||tags.pending()||nested.pending()||!before.collect(doc,scope)||!graphs.verify(scope)||!parameters.verify(scope)||!modeling_owner.verify(scope)||!(camera.verify(doc,scope)&&takes.verify(doc,scope)))return false;
        const auto temp=directory/"external-staged.c4d";
        const auto target=directory/"external-result.c4d";
        if(fs::exists(temp)||fs::is_symlink(temp)||fs::exists(target)||fs::is_symlink(target))return false;
        const Filename path(temp.string().c_str());
        struct CloneGuard{BaseDocument* value=nullptr;~CloneGuard(){if(value)BaseDocument::Free(value);}} clone;
        if(clone_on_save){
            clone.value=static_cast<BaseDocument*>(doc->GetClone(COPYFLAGS::NONE,nullptr));
            if(!clone.value||clone.value==doc){clone.value=nullptr;return false;}
        }
        if(!SaveDocument(clone.value?clone.value:doc,path,SAVEDOCUMENTFLAGS::DONTADDTORECENTLIST,FORMAT_C4DEXPORT)||
           !fs::is_regular_file(temp)||fs::is_symlink(temp)||!fs::file_size(temp)||fs::file_size(temp)>512ull*1024*1024)return false;
        auto* loaded=LoadDocument(path,SCENEFILTER::OBJECTS|SCENEFILTER::MATERIALS,nullptr);
        if(!loaded)return false;
        Scope reloaded;
        const bool same=reloaded.collect(loaded)&&reloaded.align(scope)&&after.collect(loaded,reloaded)&&before.equal(after)&&graphs.verify(reloaded)&&parameters.verify(reloaded)&&modeling_owner.verify(reloaded)&&(camera.verify(loaded,reloaded)&&takes.verify(loaded,reloaded));
        BaseDocument::Free(loaded);
        Scope live;
        if(!same||!live.collect(doc,&initial)||!initial.same_members(live)||!current.collect(doc,live)||!before.equal(current)||!graphs.verify(live)||!parameters.verify(live)||!modeling_owner.verify(live)||!(camera.verify(doc,live)&&takes.verify(doc,live)))return false;
        fs::rename(temp,target);saved=true;return true;
    }
public:
    Owner(BaseDocument* document,const fs::path& workspace,bool copy_before_save=false):doc(document),directory(workspace),clone_on_save(copy_before_save){ready=initial.collect(doc);
        comparison.enabled=fs::exists(directory/"compare.request");
        if(ready&&fs::exists(directory/"reference.request"))ready=reference::run(directory);
    }
    bool valid()const{return ready;}
    bool complete()const{return saved;}
    const char* diagnostic()const{return weight_diagnostic?weight_diagnostic:structure.diagnostic();}
    // Trusted desktop Undo adapter only; pointers never leave the owner.
    BaseList2D* desktop_element(std::uint32_t id,bool object_only=false,bool texture_tag=false,bool numeric_track=false,bool rig_tag=false,bool weight_tag=false) {
        Scope current;
        if(!GeIsMainThread()||!ready||!current.collect(doc,&initial)||!initial.same_members(current))return nullptr;
        if(numeric_track&&id>0x34000000u&&id<0x38000000u)return nested.desktop_track(current,id);
        if(weight_tag&&!TagOwner::is_tag(id))return nullptr;
        if((texture_tag||rig_tag||weight_tag)&&TagOwner::is_tag(id)){
            auto* tag=tags.attached(current,id);
            return tag&&((weight_tag&&tag->GetType()==Tweights)||(texture_tag&&(tag->GetType()==Ttexture||tag->GetType()==Tphong))||
                        (rig_tag&&(tag->GetType()==Tcaconstraint||tag->GetType()==Tcaik)))?tag:nullptr;
        }
        const auto* entry=current.get(id);
        return entry?(object_only?entry->object:entry->node):nullptr;
    }
    bool desktop_staging_only(const typed_wire::Request& request)const{
        return weight_upload.staging_only(std::get<native_call::IndexBuffer>(request.arguments[0]).values,
                                          std::get<native_call::RealBuffer>(request.arguments[1]).values.size());
    }
    bool desktop_permits(const desktop::Policy& policy)const{return ready&&
        (!weight_upload.pending()||policy.action==desktop::Action::weight_maps)&&desktop_preview.permits(!desktop::read_action(policy.action),policy.action==desktop::Action::timeline);}
    Status desktop_seek(const typed_wire::Request& r,Result& out){
        if(!clone_on_save||!ready||saved||!GeIsMainThread()||GetActiveDocument()!=doc||r.receiver!=document_receiver||r.count!=1||
           !valid_arg<double>(r.arguments[0])||structure.pending()||tags.pending()||nested.pending()||cache_changed||weight_upload.pending()||(evaluated()&&!desktop_preview.sampled))return Status::invalid_arguments;
        Scope scope;
        if(!scope.collect(doc,&initial)||!initial.same_members(scope))return Status::failed;
        // This initial desktop preview projection excludes simulations,
        // arbitrary plugin objects and unreviewed expressions.
        std::size_t rig_budget=mesh_topology::observation_limit;
        for(const auto& entry:scope.entries)if(entry.object){
            const auto type=entry.object->GetType();
            if(type!=Onull&&type!=Ocube&&type!=Osphere&&type!=Ocamera&&type!=Olight&&type!=Ocylinder&&type!=Otorus&&
               type!=Osds&&type!=Ojoint&&type!=Opolygon&&type!=Ospline&&type!=Oskin)return Status::invalid_arguments;
            if(type==Oskin){
                auto* parent=entry.object->GetUp();
                if(!parent||parent->GetType()!=Opolygon||parent->GetDown()!=entry.object||entry.object->GetNext()||
                   entry.object->GetDown()||entry.object->GetFirstCTrack()||parent->GetFirstCTrack())return Status::invalid_arguments;
                CAWeightTag* weights=nullptr;
                for(auto* tag=parent->GetFirstTag();tag;tag=tag->GetNext())if(tag->GetType()==Tweights){
                    if(weights||tag->GetFirstCTrack())return Status::invalid_arguments;
                    weights=static_cast<CAWeightTag*>(tag);
                }
                WeightSnapshot state;
                if(!weights||!state.collect(weights,doc,static_cast<PolygonObject*>(parent)->GetPointCount(),rig_budget,
                    [&](const BaseObject* joint){return joint->GetType()==Ojoint?scope.identity(joint):0u;})||
                   !state.preview_ready())return Status::invalid_arguments;
                for(auto joint:state.joints)if(!scope.permits_instance(scope.identity(parent),joint))return Status::invalid_arguments;
            }
            for(auto* tag=entry.object->GetFirstTag();tag;tag=tag->GetNext()){
                const auto kind=tag->GetType();
                if(kind!=Ttexture&&kind!=Tphong&&kind!=Tpoint&&kind!=Tpolygon&&kind!=Tuvw&&kind!=Tnormal&&kind!=Tvertexmap&&
                   kind!=Tcaconstraint&&kind!=Tcaik&&kind!=Tweights)return Status::invalid_arguments;
                if(kind==Tweights&&(type!=Opolygon||!entry.object->GetDown()||entry.object->GetDown()->GetType()!=Oskin))
                    return Status::invalid_arguments;
                if(!ParameterOwner::desktop_preview_tag(tag))return Status::invalid_arguments;
            }
        }
        const auto seconds=std::get<double>(r.arguments[0]);const auto fps=doc->GetFps();
        const auto status=desktop::seek_preview(desktop_preview,seconds,fps,doc->GetMinTime().Get(),doc->GetMaxTime().Get(),
            CheckIsRunning(CHECKISRUNNING::ANIMATIONRUNNING),[&]{ready=false;graphs.invalidate();nested.invalidate();tags.invalidate();},
            [&]{doc->SetTime(BaseTime(static_cast<Int32>(std::llround(seconds*fps)),fps));return true;},
            [&]{return doc->ExecutePasses(nullptr,true,true,true,BUILDFLAGS::NONE);},
            [&]{Scope live;return GetActiveDocument()==doc&&live.collect(doc,&scope)&&scope.same_members(live)&&
                doc->GetFps()==fps&&near(doc->GetTime().Get(),seconds);},[&]{EventAdd(EVENT::NOEXPRESSION);});
        if(status==Status::ok){
            evaluated_frame=static_cast<Int32>(std::llround(seconds*fps));
            evaluation_fps=fps;ready=true;out=VoidValue{};
        }
        return status;
    }
    Status invoke(const typed_wire::Request& r,Result& out){
        structure.reset_diagnostic();weight_diagnostic=nullptr;
        if(!GeIsMainThread()||!ready||saved||!modeling_owner.valid())return Status::failed;
        const auto* policy=find(r.identity());
        if(clone_on_save&&desktop_preview.sampled){
            const auto* selected=desktop::find(r.identity());
            if(!selected||!desktop::read_action(selected->action))return Status::invalid_arguments;
        }
        if(pla_upload.pending()&&(!policy||(policy->method!=Method::track_move_key&&policy->method!=Method::track_delete_key)||
           r.count<3)){pla_upload.reset();return Status::invalid_arguments;}
        if(upload.pending()&&(!policy||(policy->method!=Method::alloc_polygon&&policy->method!=Method::resize_polygon))){
            upload.reset();
            return Status::invalid_arguments;
        }
        if(weight_upload.pending()&&(!policy||policy->method!=Method::set_joint_weight_maps)){
            weight_upload.reset();return Status::invalid_arguments;
        }
        Scope scope;
        if(!scope.collect(doc,&initial)||!initial.same_members(scope))return Status::failed;
        if(!policy){
#ifdef OMNI_REVIEWED_DISCOVERY_OWNER
            const auto* review=discovery_owner::find(ob_discovered::policies,r.identity());
            if(!review)return Status::unknown_signature; // generated writes not admitted here
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            const auto* entry=scope.get(r.receiver);
            if(!entry)return Status::invalid_receiver;
            const auto* object=entry->object;
            const bool point=object&&object->IsInstanceOf(Opoint);
            const bool polygon=object&&object->IsInstanceOf(Opolygon);
            auto resolve=[&](const BaseList2D* pointer,native_call::ResourceValue& out){
                Scope live;
                if(!live.collect(doc,&scope)||!scope.same_members(live))return false;
                const auto id=live.identity(pointer);
                if(!id)return false;
                out.id=id;return true;
            };
            auto status=invoke_discovered_read(*review,r,entry->object,entry->material,point,polygon,resolve,out);
            Scope live;
            if(!live.collect(doc,&scope)||!scope.same_members(live))return Status::failed;
            return status;
#else
            return Status::unknown_signature;
#endif
        }
        const auto method=policy->method;
        if(method==Method::field_layers){
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            return parameters.read_fields(scope,r,out);
        }
        if(method==Method::set_field_strength||method==Method::set_field_channel||
           method==Method::set_field_blend||method==Method::append_field_folder||
           method==Method::append_field_object_layer||method==Method::append_field_solid_layer||
           method==Method::field_move_before||method==Method::field_move_after||method==Method::free_field_subtree){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            const auto status=parameters.edit_field(scope,r,method,out,[&]{ready=false;graphs.invalidate();tags.invalidate();nested.invalidate();});
            if(status==Status::ok)ready=true;
            return status;
        }
        if(method==Method::modeling_description){
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            return modeling::describe(r,out);
        }
        const bool tagged=method==Method::mesh_uv_slice||method==Method::mesh_weight_slice||method==Method::mesh_normal_slice||
            method==Method::mesh_uv_write||method==Method::mesh_weight_write||method==Method::mesh_normal_write;
        if(tagged&&TagOwner::is_tag(r.receiver)){
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag)return Status::invalid_receiver;
            auto local=r;
            local.receiver=scope.identity(tag->GetObject());
            if(!local.receiver)return Status::invalid_receiver;
            if(mesh_readers::handles(method))return mesh_readers::invoke(scope,method,local,out,tag);
            if(evaluated()||cache_changed)return Status::invalid_arguments;
            return modeling_owner.write_points(doc,scope,local,method,out,[&]{graphs.invalidate();tags.invalidate();nested.invalidate();},tag);
        }
        if(mesh_readers::handles(method)){
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            return mesh_readers::invoke(scope,method,r,out);
        }
        if(method==Method::spline_segment_write||method==Method::spline_tangent_write){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            auto status=modeling::write_spline(doc,scope,r,method,out,[&]{graphs.invalidate();tags.invalidate();nested.invalidate();});
            if(status==Status::failed)ready=false;
            return status;
        }
        if(method==Method::mesh_point_write||tagged){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            return modeling_owner.write_points(doc,scope,r,method,out,[&]{graphs.invalidate();tags.invalidate();nested.invalidate();});
        }
        if(method==Method::alloc_polygon||method==Method::resize_polygon){
            const auto* entry=scope.get(r.receiver);
            const bool allocate=method==Method::alloc_polygon;
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending()||
               (allocate?r.receiver!=document_receiver:(!entry||!entry->object||entry->object->GetType()!=Opolygon))){
                upload.reset();return Status::invalid_arguments;
            }
            modeling::MeshInput input;
            const auto state=upload.accept(r,mesh_topology::observation_limit,input);
            if(state==modeling::Upload::rejected)return Status::invalid_arguments;
            if(state==modeling::Upload::pending){
                out=std::array<std::int32_t,1>{static_cast<std::int32_t>(r.sequence)};
                return Status::ok;
            }
            auto invalidate=[&]{graphs.invalidate();tags.invalidate();nested.invalidate();};
            if(!allocate)return modeling_owner.resize(doc,scope,r,input,out,invalidate);
            invalidate();
            return structure.allocate_mesh(input,out);
        }
        if(method==Method::modeling_command||method==Method::mesh_create_ngon||method==Method::mesh_weld_points||method==Method::mesh_project_uv){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            auto invalidate=[&]{graphs.invalidate();tags.invalidate();nested.invalidate();};
            if(method==Method::modeling_command&&r.count&&valid_arg<TextValue>(r.arguments[0])&&(std::get<TextValue>(r.arguments[0]).value=="MCOMMAND_MAKEEDITABLE"||std::get<TextValue>(r.arguments[0]).value=="MCOMMAND_CURRENTSTATETOOBJECT"||std::get<TextValue>(r.arguments[0]).value=="MCOMMAND_JOIN"||std::get<TextValue>(r.arguments[0]).value=="MCOMMAND_SPLIT"))
                return modeling::convert(doc,scope,r,out,structure,invalidate);
            return modeling_owner.invoke(doc,scope,r,out,invalidate,method);
        }
        if(!nested.track_scope(scope,tags,method,r.receiver))return Status::invalid_receiver;
        if(method==Method::track_add_key||method==Method::track_set_key||method==Method::track_move_key||method==Method::track_delete_key){
            if(evaluated()||cache_changed||structure.pending()||tags.pending())return Status::invalid_arguments;
            native_call::RealBuffer assembled;
            if((method==Method::track_move_key||method==Method::track_delete_key)&&r.count>=3){
                const auto state=pla_upload.accept(r,method==Method::track_move_key,assembled);
                if(state==PlaUpload::State::rejected)return Status::invalid_arguments;
                if(state==PlaUpload::State::pending){
                    out=std::array<Int32,1>{static_cast<Int32>(r.sequence)};return Status::ok;
                }
            }
            tags.invalidate();
            const auto status=nested.edit_key(scope,r,out,graphs,method,assembled);
            // Do not publish a document if a key edit could not be verified.
            if(status==Status::failed)ready=false;
            return status;
        }
        if(NestedLists::factory_method(method)){
            if(evaluated()||cache_changed||structure.pending()||tags.pending())return Status::invalid_arguments;
            tags.invalidate();
            return nested.factory(scope,method,r,out,graphs);
        }
        if(NestedLists::read_method(method)||NestedLists::is_nested(r.receiver)){
            if(structure.pending()||tags.pending())return Status::invalid_arguments;
            return nested.read(scope,method,r,out,parameters,graphs);
        }
        if(nested.pending())return Status::invalid_arguments;
        if(TagOwner::factory_method(method)){
            if(evaluated()||cache_changed||structure.pending())return Status::invalid_arguments;
            nested.invalidate();
            return tags.factory(scope,method,r,out,graphs);
        }
        if(tags.pending()&&method!=Method::first_tag&&method!=Method::next_tag&&method!=Method::first_object&&
            method!=Method::down&&method!=Method::up&&method!=Method::next_object&&method!=Method::get_type&&method!=Method::get_name)return Status::invalid_arguments;
        if(method==Method::cache_message){
            if(evaluated()||structure.pending())return Status::invalid_arguments;
            nested.invalidate();
            if(r.count==3||r.count==6){
                if(cache_changed)return Status::invalid_arguments;
                auto* tag=tags.attached(scope,r.receiver);
                const auto invalidate=[&]{ready=false;graphs.invalidate();};
                const auto status=r.count==6?parameters.delete_constraint_target(scope,tag,r,out,invalidate):
                    parameters.constraint_target_action(scope,tag,r,out,invalidate);
                if(status==Status::ok){tags.invalidate();ready=true;}
                return status;
            }
            return tags.message(doc,scope,r,out,graphs,cache_changed);
        }
        if(method==Method::texture_material||method==Method::set_texture_material){
            if(structure.pending())return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag||tag->GetType()!=Ttexture)return Status::invalid_receiver;
            auto* texture=static_cast<TextureTag*>(tag);
            if(method==Method::texture_material)return r.count?Status::invalid_arguments:resource(scope,texture->GetMaterial(),out);
            if(evaluated()||cache_changed||r.count!=2||texture->GetFirstCTrack())return Status::invalid_arguments;
            BaseMaterial* links[2]={};
            for(int i=0;i<2;++i){
                if(valid_arg<native_call::NullValue>(r.arguments[i]))continue;
                if(!valid_arg<ResourceValue>(r.arguments[i]))return Status::invalid_arguments;
                const auto* ref=scope.get(std::get<ResourceValue>(r.arguments[i]).id);
                if(!ref||!ref->material)return Status::invalid_arguments;
                links[i]=ref->material;
            }
            if(texture->GetMaterial()!=links[0]||links[0]==links[1])return Status::invalid_arguments;
            ready=false;graphs.invalidate();nested.invalidate();
            texture->SetMaterial(links[1]);
            Scope live;
            if(!live.collect(doc,&scope)||!scope.same_members(live)||tags.attached(live,r.receiver)!=texture||
               texture->GetMaterial()!=links[1])return Status::failed;
            tags.invalidate();ready=true;out=VoidValue{};return Status::ok;
        }
        if(method==Method::set_bind_pose){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending()||
               r.count!=1||!valid_arg<bool>(r.arguments[0])||std::get<bool>(r.arguments[0]))return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag||tag->GetType()!=Tweights||tag->GetFirstCTrack()||!tag->GetObject()||
               !tag->GetObject()->IsInstanceOf(Opoint)||tag->GetObject()->GetFirstCTrack())return Status::invalid_receiver;
            auto* mesh=static_cast<PointObject*>(tag->GetObject());
            auto* weights=static_cast<CAWeightTag*>(tag);
            std::size_t weight_tags=0,tag_count=0;
            for(auto* current=mesh->GetFirstTag();current;current=current->GetNext()){
                if(++tag_count>1024)return Status::invalid_arguments;
                if(current->GetType()==Tweights)++weight_tags;
            }
            if(weight_tags!=1)return Status::invalid_arguments;
            WeightSnapshot expected,actual;
            auto snapshot=[&](WeightSnapshot& state){
                std::size_t budget=mesh_topology::observation_limit;
                return state.collect(weights,doc,mesh->GetPointCount(),budget,[&](const BaseObject* joint){return scope.identity(joint);});
            };
            if(!snapshot(expected)||expected.points<=0||expected.joints.empty()||
               expected.geometry!=WeightSnapshot::matrix(mesh->GetMg())||!WeightSnapshot::matrix_valid(expected.geometry.data()))return Status::invalid_arguments;
            std::vector<WeightSnapshot::MatrixValues> pose;
            for(std::size_t j=0;j<expected.joints.size();++j){
                auto* joint=weights->GetJoint(static_cast<Int32>(j),doc);
                if(!joint||joint->GetType()!=Ojoint||joint->GetFirstCTrack())return Status::invalid_arguments;
                auto matrix=WeightSnapshot::matrix(joint->GetMg());
                if(!WeightSnapshot::matrix_valid(matrix.data()))return Status::invalid_arguments;
                pose.push_back(matrix);
            }
            Observation before,after;
            if(!before.collect(doc,scope))return Status::invalid_arguments;
            const auto owner=scope.identity(mesh);
            auto row=std::find_if(scope.entries.begin(),scope.entries.end(),[&](const auto& e){return e.id==owner;});
            if(row==scope.entries.end())return Status::invalid_receiver;
            const auto index=static_cast<std::size_t>(row-scope.entries.begin());
            if(before.rows[index].rigs.size()!=1)return Status::invalid_arguments;
            ready=false;graphs.invalidate();nested.invalidate();
            if(!weights->SetBindPose(doc,false)){weight_diagnostic="weight_bind_call";return Status::failed;}
            weights->WeightDirty();
            Scope live;
            if(!live.collect(doc,&scope)||!scope.same_members(live)||tags.attached(live,r.receiver)!=tag||
               !snapshot(actual)||!expected.bind_readback(actual,pose)){
                weight_diagnostic="weight_bind_readback";return Status::failed;
            }
            before.rows[index].rigs[0]=actual;
            if(!after.collect(doc,live)||!before.equal(after)){weight_diagnostic="weight_bind_scene";return Status::failed;}
            tags.invalidate();ready=true;out=true;return Status::ok;
        }
        if(method==Method::joint_rest_state||method==Method::set_joint_rest_state||
           method==Method::weight_geometry_matrix||method==Method::set_weight_geometry_matrix||
           method==Method::joint_weight_map||method==Method::set_joint_weight_maps){
            if(structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag||tag->GetType()!=Tweights||!tag->GetObject()||!tag->GetObject()->IsInstanceOf(Opoint))return Status::invalid_receiver;
            auto* weights=static_cast<CAWeightTag*>(tag);
            auto* mesh=static_cast<PointObject*>(tag->GetObject());
            const int points=mesh->GetPointCount(),joints=weights->GetJointCount();
            if(points<0||joints<0||joints>1024){weight_upload.reset();return Status::failed;}
            const bool rest=method==Method::joint_rest_state||method==Method::set_joint_rest_state;
            const bool read_map=method==Method::joint_weight_map;
            int index=0;
            if(rest||read_map){
                if(!r.count||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
                index=std::get<Int32>(r.arguments[0]);
                if(index<0||index>=joints||!scope.identity(weights->GetJoint(index,doc)))return Status::invalid_arguments;
            }
            if(method==Method::joint_rest_state){
                if(r.count!=1)return Status::invalid_arguments;
                WeightSnapshot::RestValues values;
                if(!WeightSnapshot::rest_values(weights->GetJointRestState(index),values))return Status::failed;
                out=native_call::RealBuffer{std::vector<double>(values.begin(),values.end())};return Status::ok;
            }
            if(method==Method::weight_geometry_matrix){
                if(r.count)return Status::invalid_arguments;
                auto values=WeightSnapshot::matrix(weights->GetGeomMg());
                if(!WeightSnapshot::finite(values))return Status::failed;
                out=values;return Status::ok;
            }
            if(read_map){
                if(r.count!=3||!valid_arg<Int32>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2])||
                   points<=0||points>WeightSnapshot::map_page_limit)return Status::invalid_arguments;
                const auto offset=std::get<Int32>(r.arguments[1]);
                const auto count=std::get<Int32>(r.arguments[2]);
                if(offset<0||count<1||count>4094||offset>points)return Status::invalid_arguments;
                std::vector<Float32> values(points,-1.f);
                weights->GetWeightMap(index,values.data(),points,false);
                const auto end=std::min(points,offset+count);
                for(int i=offset;i<end;++i)if(!std::isfinite(values[i])||values[i]<0||values[i]>1||
                    values[i]!=static_cast<Float32>(weights->GetWeight(index,i)))return Status::failed;
                std::vector<double> page;
                if(!WeightSnapshot::map_page(values,offset,count,page))return Status::failed;
                out=native_call::RealBuffer{std::move(page)};return Status::ok;
            }
            if(evaluated()||cache_changed||tag->GetFirstCTrack()){weight_upload.reset();return Status::invalid_arguments;}
            WeightSnapshot expected,actual;
            auto snapshot=[&](WeightSnapshot& state){
                std::size_t budget=mesh_topology::observation_limit;
                return state.collect(weights,doc,points,budget,[&](const BaseObject* joint){return scope.identity(joint);});
            };
            if(method==Method::set_joint_weight_maps){
                if((r.count!=2&&(r.count!=3||!valid_arg<bool>(r.arguments[2])))||
                   !valid_arg<native_call::IndexBuffer>(r.arguments[0])||!valid_arg<native_call::RealBuffer>(r.arguments[1])){
                    weight_upload.reset();return Status::invalid_arguments;
                }
                const auto state=weight_upload.accept(r.receiver,std::get<native_call::IndexBuffer>(r.arguments[0]).values,
                    std::get<native_call::RealBuffer>(r.arguments[1]).values,r.count==3&&std::get<bool>(r.arguments[2]));
                if(state==WeightMapUpload::State::rejected)return Status::invalid_arguments;
                if(state==WeightMapUpload::State::pending){out=false;return Status::ok;}
            }
            if(!snapshot(expected)){weight_upload.reset();return Status::invalid_arguments;}
            if(method==Method::set_joint_rest_state){
                if(r.count!=3||!valid_arg<ResourceValue>(r.arguments[1])||!valid_arg<native_call::RealBuffer>(r.arguments[2])||
                   !expected.patch_rest(index,std::get<ResourceValue>(r.arguments[1]).id,std::get<native_call::RealBuffer>(r.arguments[2]).values))
                    return Status::invalid_arguments;
            }else if(method==Method::set_weight_geometry_matrix){
                if(r.count!=1||!valid_arg<native_call::RealBuffer>(r.arguments[0])||
                   !expected.patch_geometry(std::get<native_call::RealBuffer>(r.arguments[0]).values))return Status::invalid_arguments;
            }else{
                if(!weight_upload.apply(expected)){weight_upload.reset();return Status::invalid_arguments;}
            }
            ready=false;graphs.invalidate();nested.invalidate();
            if(method==Method::set_joint_rest_state){
                auto state=weights->GetJointRestState(index);
                WeightSnapshot::assign_rest(state,expected.rest[index]);
                weights->SetJointRestState(index,state);out=VoidValue{};
            }else if(method==Method::set_weight_geometry_matrix){
                auto matrix=weights->GetGeomMg();
                WeightSnapshot::assign_matrix(matrix,expected.geometry.data());
                weights->SetGeomMg(matrix);out=VoidValue{};
            }else{
                for(int j=0;j<joints;++j){
                    auto begin=expected.weights.begin()+j*points;
                    std::vector<Float32> map(begin,begin+points);
                    if(!weights->SetWeightMap(j,map.data(),points)){weight_diagnostic="weight_set_map";weight_upload.reset();return Status::failed;}
                }
                out=true;
            }
            weights->WeightDirty();
            Scope live;
            auto failed=[&](const char* stage){weight_diagnostic=stage;weight_upload.reset();return Status::failed;};
            if(!live.collect(doc,&scope)||!scope.same_members(live)||tags.attached(live,r.receiver)!=tag)
                return failed("weight_scope_readback");
            if(mesh->GetPointCount()!=points)return failed("weight_point_count");
            if(!snapshot(actual))return failed("weight_snapshot_readback");
            if(method==Method::set_joint_weight_maps){
                if(!expected.same_map_metadata(actual))return failed("weight_preserved_state");
                if(!expected.map_readback(actual))return failed("weight_map_readback");
            }else if(expected!=actual)return failed("weight_preserved_state");
            weight_upload.reset();tags.invalidate();ready=true;return Status::ok;
        }
        if(method==Method::joint_weight_count||method==Method::joint_index_weight||
           method==Method::joint_count||method==Method::weight_joint||method==Method::joint_weight||
           method==Method::set_joint_weight||method==Method::add_joint||method==Method::remove_joint){
            if(structure.pending()||tags.pending())return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag||tag->GetType()!=Tweights||!tag->GetObject()||!tag->GetObject()->IsInstanceOf(Opoint))return Status::invalid_receiver;
            auto* weights=static_cast<CAWeightTag*>(tag);
            auto* mesh=static_cast<PointObject*>(tag->GetObject());
            const int points=mesh->GetPointCount(),joints=weights->GetJointCount();
            if(points<0||joints<0||joints>1024)return Status::failed;
            if(method==Method::joint_count){
                if(r.count)return Status::invalid_arguments;
                out=std::array<Int32,1>{joints};return Status::ok;
            }
            const bool link=method==Method::add_joint||method==Method::remove_joint;
            if(!r.count||(!link&&!valid_arg<Int32>(r.arguments[0])))return Status::invalid_arguments;
            const auto index=link?0:std::get<Int32>(r.arguments[0]);
            if(!link&&(index<0||index>=joints))return Status::invalid_arguments;
            if(method==Method::joint_weight_count||method==Method::joint_index_weight){
                if(!scope.identity(weights->GetJoint(index,doc)))return Status::invalid_receiver;
                const auto total=weights->GetWeightCount(index);
                if(total<0||total>points)return Status::failed;
                if(method==Method::joint_weight_count){
                    if(r.count!=1)return Status::invalid_arguments;
                    out=std::array<Int32,1>{total};return Status::ok;
                }
                if(r.count!=3||!valid_arg<Int32>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2]))return Status::invalid_arguments;
                const auto offset=std::get<Int32>(r.arguments[1]),count=std::get<Int32>(r.arguments[2]);
                if(offset<0||offset>total||count<1||count>2046)return Status::invalid_arguments;
                std::vector<double> page;
                if(!sparse_weights(weights,index,points,total,offset,count,page))return Status::failed;
                out=native_call::RealBuffer{std::move(page)};return Status::ok;
            }
            if(method==Method::weight_joint)return r.count==1?resource(scope,weights->GetJoint(index,doc),out):Status::invalid_arguments;
            if(!link&&(r.count<2||!valid_arg<Int32>(r.arguments[1])))return Status::invalid_arguments;
            const auto point=link?0:std::get<Int32>(r.arguments[1]);
            if(!link&&(point<0||point>=points))return Status::invalid_arguments;
            if(method==Method::joint_weight){
                if(r.count!=2)return Status::invalid_arguments;
                double w=weights->GetWeight(index,point);
                if(!std::isfinite(w))return Status::failed;
                out=std::array<double,1>{w};return Status::ok;
            }
            if(evaluated()||cache_changed||tag->GetFirstCTrack())return Status::invalid_arguments;
            WeightSnapshot expected,actual;
            auto snapshot=[&](WeightSnapshot& state){
                std::size_t budget=mesh_topology::observation_limit;
                return state.collect(weights,doc,points,budget,[&](const BaseObject* joint){return scope.identity(joint);});
            };
            if(!snapshot(expected))return Status::invalid_arguments;
            BaseObject* joint=nullptr;
            if(link){
                if(r.count!=1||!valid_arg<ResourceValue>(r.arguments[0]))return Status::invalid_arguments;
                const auto id=std::get<ResourceValue>(r.arguments[0]).id;
                const auto* entry=scope.get(id);
                if(!entry||!entry->object||entry->object->GetType()!=Ojoint||
                   (method==Method::add_joint&&!scope.permits_instance(scope.identity(mesh),id))||
                   !expected.change_joint(id,method==Method::add_joint))return Status::invalid_arguments;
                joint=entry->object;
            }else if(r.count!=4||!valid_arg<double>(r.arguments[2])||!valid_arg<double>(r.arguments[3])||
                     !expected.patch(index,point,std::get<double>(r.arguments[2]),std::get<double>(r.arguments[3])))return Status::invalid_arguments;
            ready=false;graphs.invalidate();nested.invalidate();
            if(method==Method::add_joint){
                if(weights->AddJoint(joint)!=joints)return Status::failed;
                out=std::array<Int32,1>{joints};
            }else if(method==Method::remove_joint){
                weights->RemoveJoint(joint);out=VoidValue{};
            }else{
                if(!weights->SetWeight(index,point,std::get<double>(r.arguments[3])))return Status::failed;
                out=true;
            }
            weights->WeightDirty();
            Scope live;
            if(!live.collect(doc,&scope)||!scope.same_members(live)||tags.attached(live,r.receiver)!=tag||
               mesh->GetPointCount()!=points||!snapshot(actual))return Status::failed;
            if(method==Method::add_joint&&!expected.accept_added_rest(actual,scope.identity(joint)))return Status::failed;
            if(expected!=actual)return Status::failed;
            tags.invalidate();ready=true;return Status::ok;
        }
        if(method==Method::parameter_set&&TagOwner::is_tag(r.receiver)){
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            auto* tag=tags.attached(scope,r.receiver);
            if(!tag||(tag->GetType()!=Tcaconstraint&&tag->GetType()!=Tcaik))return Status::invalid_receiver;
            const bool link=r.count==4&&(valid_arg<ResourceValue>(r.arguments[1])||valid_arg<native_call::NullValue>(r.arguments[1]));
            const bool reorder=r.count==5&&valid_arg<native_call::ResourceArray>(r.arguments[1]);
            const auto status=reorder?parameters.reorder_constraint_targets(scope,tag,r,out,[&]{ready=false;graphs.invalidate();nested.invalidate();}):
                link?parameters.set_constraint_target(scope,tag,r,out,[&]{ready=false;graphs.invalidate();nested.invalidate();}):
                parameters.set_tag_parameter(scope,tag,r,out,[&]{ready=false;graphs.invalidate();nested.invalidate();});
            if(status==Status::ok){tags.invalidate();ready=true;}
            return status;
        }
        if(method==Method::get_mg){
            const auto* entry=scope.get(r.receiver);
            if(!entry||!entry->object)return Status::invalid_receiver;
            if(r.count||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            const auto matrix=WeightSnapshot::matrix(entry->object->GetMg());
            if(!WeightSnapshot::finite(matrix))return Status::failed;
            out=matrix;return Status::ok;
        }
        if(method==Method::first_tag||method==Method::next_tag||TagOwner::is_tag(r.receiver)){
            if(structure.pending())return Status::invalid_arguments;
            return tags.read(scope,method,r,out,parameters,graphs);
        }
        BaseShader* shader_argument=nullptr;
        if(method==Method::parameter_set&&r.count==3&&valid_arg<ResourceValue>(r.arguments[1])){
            const auto resource=std::get<ResourceValue>(r.arguments[1]).id;
            if(resource>max_element_id){
                shader_argument=nested.linked_shader(scope,resource,r.receiver);
                if(!shader_argument)return Status::invalid_arguments;
            }
        }
        const bool graph_write=method==Method::graph_set_id||method==Method::graph_set_int64||method==Method::graph_set_bool||
            method==Method::graph_set_int32||
            method==Method::graph_set_string||
            method==Method::graph_set_vector||
            method==Method::graph_set_color||
            method==Method::graph_set_matrix||
            method==Method::graph_set_real||method==Method::graph_disconnect||method==Method::graph_connect||method==Method::graph_create_empty||
           method==Method::graph_add_child||method==Method::graph_remove||method==Method::graph_group;
        // Invalidate borrowed tag identities before every possible mutation.
        if(method==Method::set_name||method==Method::set_pos||method==Method::set_rot||
           method==Method::set_scale||method==Method::set_time||method==Method::parameter_set||
           graph_write||
           method==Method::evaluate||method==Method::polygonize||method==Method::save_copy||
           (StructureOwner::handles(method)&&method!=Method::plugin_at)){tags.invalidate();nested.invalidate();}
        if((evaluated()||cache_changed)&&(method==Method::set_name||method==Method::set_pos||
           method==Method::set_rot||method==Method::set_scale||graph_write||method==Method::parameter_set))return Status::invalid_arguments;
        if(StructureOwner::handles(method)){
            if((evaluated()||cache_changed)&&method!=Method::plugin_at)return Status::invalid_arguments;
            const auto status=structure.invoke(doc,initial,scope,method,r,out,graphs,parameters);
            if(status==Status::ok&&method==Method::remove_element)modeling_owner.forget_removed(initial);
            return status;
        }
        if(structure.pending()&&method!=Method::first_object&&method!=Method::first_material&&method!=Method::get_type&&method!=Method::get_name&&
            method!=Method::down&&method!=Method::up&&method!=Method::next_object&&method!=Method::next_material)return Status::invalid_arguments;
        if(method==Method::description_at||method==Method::parameter_get||method==Method::parameter_set){
            BaseShader* linked=nullptr;
            const auto status=parameters.invoke(scope,method,r,out,graphs,shader_argument,&linked);
            if(status==Status::failed&&method==Method::parameter_set)ready=false;
            return status==Status::ok&&linked?nested.shader_result(scope,r.receiver,linked,out):status;
        }
        if(graph_write||method==Method::get_graph||method==Method::graph_root||method==Method::graph_id||
           method==Method::graph_kind||method==Method::graph_find||method==Method::graph_ports||
           method==Method::graph_get_id||method==Method::graph_get_int64||method==Method::graph_get_bool||method==Method::graph_get_int32||method==Method::graph_get_string||
           method==Method::graph_get_vector||method==Method::graph_get_color||method==Method::graph_get_matrix||
           method==Method::graph_get_real||method==Method::graph_connection_at||method==Method::graph_child_at||method==Method::graph_connectable||
           method==Method::graph_node_asset_at||method==Method::graph_parent||method==Method::graph_wires||method==Method::graph_asset_at){
            const auto status=graphs.invoke(scope,method,r,out);
            if(graph_write&&status==Status::failed)ready=false;
            return status;
        }
        if(method==Method::blend_channel||method==Method::set_blend_channel){
            const bool write=method==Method::set_blend_channel;
            if(!parameters.render.active_pass(r.receiver))return Status::invalid_receiver;
            auto* node=parameters.render.resolve(doc,r.receiver);
            if(!node||node->GetType()!=Zmultipass)return Status::invalid_receiver;
            if(r.count!=(write?4:1)||!valid_arg<TextValue>(r.arguments[0]))return Status::invalid_arguments;
            const auto& channel=std::get<TextValue>(r.arguments[0]).value;
            const bool diffuse=channel=="MULTIPASSOBJECT_DIFFUSE";
            if(!diffuse&&channel!="MULTIPASSOBJECT_SHADOW")return Status::invalid_arguments;
            auto* pass=static_cast<MultipassObject*>(node);
            auto* root=doc->GetActiveRenderData();
            auto& order=parameters.outputs;
            PassOrder::Item item{};
            if(!order.blend(root,pass,item,write))return Status::invalid_arguments;
            const bool prior=diffuse?item.diffuse:item.shadow;
            if(!write){out=prior;return Status::ok;}
            if(evaluated()||cache_changed||root->GetFirstCTrack()||node->GetFirstCTrack()||
               parameters.uses_render_node(node,doc)||!valid_arg<bool>(r.arguments[1])||
               !valid_arg<bool>(r.arguments[2])||!valid_arg<bool>(r.arguments[3])||
               std::get<bool>(r.arguments[1])!=item.diffuse||std::get<bool>(r.arguments[2])!=item.shadow)
                return Status::invalid_arguments;
            const bool desired=std::get<bool>(r.arguments[3]);
            if(desired==prior||(!desired&&!(diffuse?item.shadow:item.diffuse)))return Status::invalid_arguments;
            const Int32 key=diffuse?MULTIPASSOBJECT_DIFFUSE:MULTIPASSOBJECT_SHADOW;
            ready=false;tags.invalidate();nested.invalidate();graphs.invalidate();
            pass->GetDataInstanceRef().SetBool(key,desired);
            if(parameters.render.resolve(doc,r.receiver)!=pass||!order.finish_blend(root,pass,key,desired))return Status::failed;
            ready=true;out=VoidValue{};return Status::ok;
        }
        if(method==Method::insert_multipass||method==Method::insert_multipass_child||method==Method::free_multipass){
            const bool child=method==Method::insert_multipass_child;
            const bool add=method!=Method::free_multipass;
            auto* root=doc->GetActiveRenderData();
            auto* node=parameters.render.resolve(doc,r.receiver);
            if(!root||!node||evaluated()||cache_changed||tags.pending()||nested.pending()||
               (add?((child?node->GetType()!=Zmultipass:node!=root)||r.count!=1||!valid_arg<TextValue>(r.arguments[0])):r.count!=0))return Status::invalid_arguments;
            int kind=0;
            if(add){
                const auto& name=std::get<TextValue>(r.arguments[0]).value;
                if(child){
                    if(node->GetFirstCTrack())return Status::invalid_arguments;
                    const auto folder=node->GetDataInstanceRef().GetInt32(MULTIPASSOBJECT_TYPE);
                    if(name=="VPBUFFER_REFLECTION_LAYER"&&folder==VPBUFFER_REFLECTION_FOLDER)kind=VPBUFFER_REFLECTION_LAYER;
                    else if(name=="VPBUFFER_SPECULAR_LAYER"&&folder==VPBUFFER_SPECULAR_FOLDER)kind=VPBUFFER_SPECULAR_LAYER;
                    else return Status::invalid_arguments;
                }else if(name=="VPBUFFER_RGBA")kind=VPBUFFER_RGBA;
                else if(name=="VPBUFFER_BLEND")kind=VPBUFFER_BLEND;
                else if(name=="VPBUFFER_MAT_NORMAL")kind=VPBUFFER_MAT_NORMAL;
                else if(name=="VPBUFFER_MAT_UV")kind=VPBUFFER_MAT_UV;
                else if(name=="VPBUFFER_MOTIONVECTOR")kind=VPBUFFER_MOTIONVECTOR;
                else if(name=="VPBUFFER_ALPHA")kind=VPBUFFER_ALPHA;
                else if(name=="VPBUFFER_DEPTH")kind=VPBUFFER_DEPTH;
                else if(name=="VPBUFFER_DIFFUSE")kind=VPBUFFER_DIFFUSE;
                else if(name=="VPBUFFER_SPECULAR")kind=VPBUFFER_SPECULAR;
                else if(name=="VPBUFFER_SHADOW")kind=VPBUFFER_SHADOW;
                else if(name=="VPBUFFER_REFLECTION_FOLDER")kind=VPBUFFER_REFLECTION_FOLDER;
                else if(name=="VPBUFFER_SPECULAR_FOLDER")kind=VPBUFFER_SPECULAR_FOLDER;
                else return Status::invalid_arguments;
            }
            MultipassObject* tail=nullptr;
            auto& order=parameters.outputs;
            if(!order.prepare(root,tail,add,kind,child?static_cast<MultipassObject*>(node):nullptr))return Status::invalid_arguments;
            if(!add&&(node!=tail||parameters.uses_render_node(node,doc)||node->GetFirstCTrack()))return Status::invalid_arguments;
            ready=false;tags.invalidate();nested.invalidate();graphs.invalidate();
            if(add){
                auto* pass=static_cast<MultipassObject*>(BaseList2D::Alloc(Zmultipass));
                if(!pass)return Status::failed;
                pass->GetDataInstanceRef().SetInt32(MULTIPASSOBJECT_TYPE,kind);
                if(kind==VPBUFFER_BLEND){
                    pass->GetDataInstanceRef().SetBool(MULTIPASSOBJECT_DIFFUSE,true);
                    pass->GetDataInstanceRef().SetBool(MULTIPASSOBJECT_SHADOW,false);
                }
                if(child)pass->InsertUnderLast(node);
                else root->InsertMultipass(pass,tail);
                if(!pass->GetDocument()){
                    BaseList2D* orphan=pass;BaseList2D::Free(orphan);return Status::failed;
                }
                if(!order.finish(root,pass,kind))return Status::failed;
                unsigned id=r.receiver;
                // The new pass must be the final sibling under the selected parent.
                bool found=false;
                for(unsigned i=0;i<256;++i){
                    if(!parameters.render.issue(doc,id,id,true,nullptr,-1,false,child&&i==0)||!id)return Status::failed;
                    if(parameters.render.resolve(doc,id)==pass){found=true;break;}
                }
                if(!found)return Status::failed;
                out=ResourceValue{id};
            }else{
                node->Remove();
                if(node->GetDocument())return Status::failed;
                parameters.render.retire(node);
                BaseList2D::Free(node);
                if(!order.finish(root,nullptr,0))return Status::failed;
                out=VoidValue{};
            }
            ready=true;return Status::ok;
        }
        if(method==Method::multipass_child||method==Method::first_multipass||method==Method::next_multipass||method==Method::active_render_data||method==Method::first_video_post||method==Method::next_video_post){
            const bool active=method==Method::active_render_data;
            if(r.count||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            if(active?r.receiver!=document_receiver:(!r.receiver||parameters.render.settings(r.receiver)!=(method==Method::first_video_post||method==Method::first_multipass)))
                return Status::invalid_receiver;
            unsigned id=0;
            if(!parameters.render.issue(doc,active?0:r.receiver,id,method==Method::first_multipass||method==Method::next_multipass||method==Method::multipass_child,
                                        nullptr,-1,false,method==Method::multipass_child))return Status::invalid_receiver;
            out=ResourceValue{id};return Status::ok;
        }
        if(method==Method::take_render_data||method==Method::effective_take_render_data){
            if(r.receiver!=document_receiver||structure.pending()||tags.pending())return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            auto lookup=[](BaseDocument* document,int index,bool effective,int& source)->RenderData*{
                auto* data=document->GetTakeData();
                std::vector<BaseTake*> order;
                if(!data||index<0||!TakeCameras::walk(data->GetMainTake(),order)||static_cast<std::size_t>(index)>=order.size())return nullptr;
                auto* take=order[index];
                auto* origin=take;
                auto* settings=effective?take->GetEffectiveRenderData(data,origin):take->GetRenderData(data);
                if(!settings){if(!effective)source=-2;return nullptr;}
                for(int depth=0;take&&depth<64;++depth,take=take->GetUp()){
                    if(take!=origin)continue;
                    auto it=std::find(order.begin(),order.begin()+index+1,take);
                    if(it==order.begin()+index+1)return nullptr;
                    source=static_cast<int>(it-order.begin());
                    return settings;
                }
                return nullptr;
            };
            unsigned id=0;
            if(!parameters.render.issue(doc,0,id,false,lookup,std::get<Int32>(r.arguments[0]),
                method==Method::effective_take_render_data))return Status::invalid_arguments;
            out=ResourceValue{id};return Status::ok;
        }
        if(method==Method::take_at){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            const auto index=std::get<Int32>(r.arguments[0]);
            auto* data=doc->GetTakeData();
            std::vector<BaseTake*> order;
            if(index<0||index>=1024||!data||!TakeCameras::walk(data->GetMainTake(),order))return Status::invalid_arguments;
            if(static_cast<std::size_t>(index)>=order.size()){out=VoidValue{};return Status::ok;}
            auto* take=order[index];
            auto* up=take->GetUp();
            const auto it=std::find(order.begin(),order.begin()+index,up);
            if(index&&it==order.begin()+index)return Status::failed;
            const auto text=omni::convert_text(take->GetName());
            native_call::IndexBuffer info{{index,index?static_cast<Int32>(it-order.begin()):-1,
                take==data->GetCurrentTake()?1:0,-1}};
            if(text.kind==omni::ValueKind::text&&native_call::valid_utf8({std::string(text.text.data(),text.text_size)})){
                info.values[3]=static_cast<Int32>(text.text_size);
                for(std::size_t i=0;i<text.text_size;++i)info.values.push_back(static_cast<unsigned char>(text.text[i]));
            }
            out=std::move(info);return Status::ok;
        }
        if(method==Method::effective_take_camera){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(r.count!=1||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            int source=0;
            unsigned id=0;
            if(!TakeCameras::effective(doc,scope,std::get<Int32>(r.arguments[0]),source,id))return Status::invalid_arguments;
            out=native_call::IndexBuffer{{source,static_cast<Int32>(id)}};return Status::ok;
        }
        if(method==Method::take_camera||method==Method::set_take_camera){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            const bool write=method==Method::set_take_camera;
            if(r.count!=(write?2u:1u)||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            const auto index=std::get<Int32>(r.arguments[0]);
            unsigned id=0;
            if(!write){
                if(!TakeCameras::read(doc,scope,index,id))return Status::invalid_arguments;
                out=ResourceValue{id};return Status::ok;
            }
            if(evaluated()||cache_changed||structure.pending()||tags.pending()||nested.pending())return Status::invalid_arguments;
            if(valid_arg<ResourceValue>(r.arguments[1]))id=std::get<ResourceValue>(r.arguments[1]).id;
            else if(!valid_arg<native_call::NullValue>(r.arguments[1]))return Status::invalid_arguments;
            tags.invalidate();nested.invalidate();graphs.invalidate();
            const auto status=takes.set(doc,scope,index,id);
            if(status==Status::failed)ready=false;
            if(status==Status::ok)out=VoidValue{};
            return status;
        }
        if(method==Method::plugin_name){
            if(r.receiver!=document_receiver||r.count!=2||!valid_arg<Int32>(r.arguments[0])||
               !valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            const auto id=std::get<Int32>(r.arguments[0]),family=std::get<Int32>(r.arguments[1]);
            if(id<=0||family<0||family>3)return Status::invalid_arguments;
            const auto type=family==0?PLUGINTYPE::OBJECT:family==1?PLUGINTYPE::MATERIAL:family==2?PLUGINTYPE::TAG:PLUGINTYPE::SHADER;
            const auto* plugin=FindPlugin(id,type);
            if(!plugin){out=VoidValue{};return Status::ok;}
            const auto text=omni::convert_text(plugin->GetName());
            if(text.kind!=omni::ValueKind::text)return Status::failed;
            native_call::Utf8Value name{std::string(text.text.data(),text.text_size)};
            if(!native_call::valid_utf8(name))return Status::failed;
            out=std::move(name);return Status::ok;
        }
        if(method==Method::scene_camera||method==Method::set_scene_camera){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            std::uint32_t id=0;
            if(method==Method::scene_camera){
                if(r.count)return Status::invalid_arguments;
                if(!SceneCamera::read(doc,scope,id))return Status::failed;
                out=ResourceValue{id};
                return Status::ok;
            }
            if(evaluated()||cache_changed||r.count!=1)return Status::invalid_arguments;
            if(valid_arg<ResourceValue>(r.arguments[0]))id=std::get<ResourceValue>(r.arguments[0]).id;
            else if(!valid_arg<native_call::NullValue>(r.arguments[0]))return Status::invalid_arguments;
            tags.invalidate();nested.invalidate();graphs.invalidate();
            const auto status=camera.set(doc,scope,id);
            if(status==Status::failed)ready=false;
            if(status==Status::ok)out=VoidValue{};
            return status;
        }
        const bool document=method==Method::first_object||method==Method::first_material||
            method==Method::save_copy||method==Method::get_min_time||method==Method::get_max_time||method==Method::get_loop_min_time||method==Method::get_loop_max_time||method==Method::get_time||method==Method::set_time||method==Method::get_fps||
            method==Method::evaluate||method==Method::polygonize;
        if(document){
            if(r.receiver!=document_receiver)return Status::invalid_receiver;
            if(method==Method::evaluate){
                if(r.count!=5||!valid_arg<native_call::NullValue>(r.arguments[0])||!valid_arg<bool>(r.arguments[1])||
                   !valid_arg<bool>(r.arguments[2])||!valid_arg<bool>(r.arguments[3])||!valid_arg<std::int32_t>(r.arguments[4])||
                   !std::get<bool>(r.arguments[1])||!std::get<bool>(r.arguments[2])||!std::get<bool>(r.arguments[3]))return Status::invalid_arguments;
                const auto flags=std::get<std::int32_t>(r.arguments[4]);
                const auto fps=doc->GetFps();
                if(fps<1||fps>240||(evaluated()&&fps!=evaluation_fps)||flags<0||flags>1||evaluated_frame>=240)return Status::invalid_arguments;
                const Int32 frame=evaluated_frame+1;
                if(!near(doc->GetTime().Get(),BaseTime(frame,fps).Get()))return Status::invalid_arguments;
                graphs.invalidate();
                if(!doc->ExecutePasses(nullptr,true,true,true,flags==0?BUILDFLAGS::NONE:BUILDFLAGS::INTERNALRENDERER))return Status::failed;
                Scope after;
                if(!after.collect(doc,&initial)||!initial.same_members(after)||!near(doc->GetTime().Get(),BaseTime(frame,fps).Get()))return Status::failed;
                evaluated_frame=frame;evaluation_fps=fps;out=true;return Status::ok;
            }
            if(method==Method::polygonize){
                if(r.count!=1||!valid_arg<bool>(r.arguments[0])||std::get<bool>(r.arguments[0])||!evaluated())return Status::invalid_arguments;
                if(!export_evaluated())return Status::failed;
                out=true;return Status::ok;
            }
            if(method==Method::set_time){
                if(r.count!=1||!valid_arg<double>(r.arguments[0]))return Status::invalid_arguments;
                const auto v=std::get<double>(r.arguments[0]);
                if(v<0||v>3600||(evaluated()&&!near(v,BaseTime(evaluated_frame+1,evaluation_fps).Get())))return Status::invalid_arguments;
                graphs.invalidate();
                const auto fps=doc->GetFps();
                const auto frame=std::round(v*fps);
                // BaseTime(seconds) uses a 1000 denominator. Preserve exact
                // timeline frame fractions, including 1/24 and 1/30.
                if(fps>0&&near(v,frame/fps))doc->SetTime(BaseTime(frame,fps));
                else doc->SetTime(BaseTime(v));
                if(!near(doc->GetTime().Get(),v))return Status::failed;
                out=VoidValue{};return Status::ok;
            }
            if(r.count)return Status::invalid_arguments;
            if(method==Method::first_object)return resource(scope,doc->GetFirstObject(),out);
            if(method==Method::first_material)return resource(scope,doc->GetFirstMaterial(),out);
            if(method==Method::get_fps){out=std::array<std::int32_t,1>{doc->GetFps()};return Status::ok;}
            if(method==Method::get_min_time){out=std::array<double,1>{doc->GetMinTime().Get()};return Status::ok;}
            if(method==Method::get_max_time){out=std::array<double,1>{doc->GetMaxTime().Get()};return Status::ok;}
            if(method==Method::get_loop_min_time){out=std::array<double,1>{doc->GetLoopMinTime().Get()};return Status::ok;}
            if(method==Method::get_loop_max_time){out=std::array<double,1>{doc->GetLoopMaxTime().Get()};return Status::ok;}
            if(method==Method::get_time){out=std::array<double,1>{doc->GetTime().Get()};return Status::ok;}
            if(evaluated()||(cache_changed&&!tags.baked()))return Status::invalid_arguments;
            if(!(cache_changed?save_cached(scope):save(scope)))return Status::failed;
            out=true;return Status::ok;
        }
        const auto* e=scope.get(r.receiver);
        if(!e)return Status::invalid_receiver;
        if(method==Method::material_channel||method==Method::material_average||method==Method::set_material_channel){
            if(!e->material||e->material->GetType()!=Mmaterial)return Status::invalid_receiver;
            const bool write=method==Method::set_material_channel;
            if(structure.pending()||r.count!=(write?3u:1u)||!valid_arg<TextValue>(r.arguments[0]))return Status::invalid_arguments;
            auto* material=static_cast<Material*>(e->material);
            const auto& name=std::get<TextValue>(r.arguments[0]).value;
            Int32 channel=-1;
            if(name=="CHANNEL_COLOR")channel=CHANNEL_COLOR;
            if(name=="CHANNEL_DIFFUSION")channel=CHANNEL_DIFFUSION;
            if(name=="CHANNEL_LUMINANCE")channel=CHANNEL_LUMINANCE;
            if(name=="CHANNEL_TRANSPARENCY")channel=CHANNEL_TRANSPARENCY;
            if(name=="CHANNEL_REFLECTION")channel=CHANNEL_REFLECTION;
            if(name=="CHANNEL_ENVIRONMENT")channel=CHANNEL_ENVIRONMENT;
            if(name=="CHANNEL_FOG")channel=CHANNEL_FOG;
            if(name=="CHANNEL_BUMP")channel=CHANNEL_BUMP;
            if(name=="CHANNEL_NORMAL")channel=CHANNEL_NORMAL;
            if(name=="CHANNEL_ALPHA")channel=CHANNEL_ALPHA;
            if(name=="CHANNEL_GLOW")channel=CHANNEL_GLOW;
            if(name=="CHANNEL_DISPLACEMENT")channel=CHANNEL_DISPLACEMENT;
            if(channel<0)return Status::invalid_arguments;
            if(method==Method::material_average){
                const auto color=copied(material->GetAverageColor(channel));
                if(!equal_vector(color,color))return Status::failed;
                out=color;return Status::ok;
            }
            const bool prior=material->GetChannelState(channel);
            if(!write){out=prior;return Status::ok;}
            if(evaluated()||cache_changed||material->GetFirstCTrack()||!valid_arg<bool>(r.arguments[1])||
               !valid_arg<bool>(r.arguments[2])||prior!=std::get<bool>(r.arguments[1])||prior==std::get<bool>(r.arguments[2]))
                return Status::invalid_arguments;
            unsigned bit=0;
            for(auto id:material_channels)bit=bit*2+unsigned(channel==id);
            const auto expected=channel_mask(material)^bit;
            ready=false;graphs.invalidate();tags.invalidate();nested.invalidate();
            material->SetChannelState(channel,!prior);
            Scope live;
            material->Message(MSG_UPDATE); // notification; prove the channel mask below
            if(!live.collect(doc,&scope)||!scope.same_members(live)||channel_mask(material)!=expected)return Status::failed;
            out=VoidValue{};ready=true;return Status::ok;
        }
        if(method==Method::get_name){
            if(r.count)return Status::invalid_arguments;
            const auto name=e->node->GetName();
            std::array<maxon::Char,TextValue::max_size+1> bytes{};
            auto converted=name.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
            if(converted==maxon::FAILED||converted.GetValue()<0||converted.GetValue()>static_cast<maxon::Int>(TextValue::max_size))return Status::invalid_arguments;
            TextValue text{std::string(bytes.data(),static_cast<std::size_t>(converted.GetValue()))};
            if(!native_call::valid_text(text))return Status::invalid_arguments;
            out=std::move(text);return Status::ok;
        }
        if(method==Method::set_name){
            if(r.count!=2||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<bool>(r.arguments[1])||!std::get<bool>(r.arguments[1]))return Status::invalid_arguments;
            const maxon::String name(std::get<TextValue>(r.arguments[0]).value.c_str());
            graphs.invalidate();
            e->node->SetName(name,true);
            if(e->node->GetName()!=name)return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        if(method==Method::get_type){
            if(r.count)return Status::invalid_arguments;
            if(!comparison.observe(directory,doc,scope,r.receiver,e->object))return Status::failed;
            out=std::array<std::int32_t,1>{e->node->GetType()};return Status::ok;
        }
        if(method==Method::next_material){
            if(!e->material)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            return resource(scope,e->material->GetNext(),out);
        }
        auto* object=e->object;
        if(!object)return Status::invalid_receiver;
        if(method==Method::set_camera_focus||method==Method::set_camera_zoom||method==Method::set_camera_aperture){
            if(object->GetType()!=Ocamera)return Status::invalid_receiver;
            if(evaluated()||cache_changed||object->GetFirstCTrack()||r.count!=2||
               !valid_arg<double>(r.arguments[0])||!valid_arg<double>(r.arguments[1]))return Status::invalid_arguments;
            auto* cam=static_cast<CameraObject*>(object);
            const double before=std::get<double>(r.arguments[0]),desired=std::get<double>(r.arguments[1]);
            auto read=[&](){return method==Method::set_camera_focus?cam->GetFocus():
                method==Method::set_camera_zoom?cam->GetZoom():cam->GetAperture();};
            if(before!=read()||desired<=0||desired>1e9||near(before,desired))return Status::invalid_arguments;
            ready=false;tags.invalidate();nested.invalidate();graphs.invalidate();
            const bool changed=method==Method::set_camera_focus?cam->SetFocus(desired):
                method==Method::set_camera_zoom?cam->SetZoom(desired):cam->SetAperture(desired);
            Scope live;
            if(!changed||!cam->Message(MSG_UPDATE)||!live.collect(doc,&scope)||!scope.same_members(live)||
               !near(read(),desired))return Status::failed;
            out=true;ready=true;return Status::ok;
        }
        if(method==Method::camera_focus||method==Method::camera_projection||method==Method::camera_zoom||
           method==Method::camera_offset||method==Method::camera_aperture){
            if(object->GetType()!=Ocamera)return Status::invalid_receiver;
            if(r.count)return Status::invalid_arguments;
            const auto* cam=static_cast<const CameraObject*>(object);
            if(method==Method::camera_projection)out=std::array<Int32,1>{cam->GetProjection()};
            else if(method==Method::camera_offset){
                const auto v=copied(cam->GetOffset());
                for(auto x:v)if(!std::isfinite(x))return Status::failed;
                out=v;
            }else{
                const double x=method==Method::camera_focus?cam->GetFocus():method==Method::camera_zoom?cam->GetZoom():cam->GetAperture();
                if(!std::isfinite(x))return Status::failed;
                out=std::array<double,1>{x};
            }
            return Status::ok;
        }
        if(method==Method::set_instance_matrices||method==Method::set_instance_colors){
            if(object->GetType()!=Oinstance)return Status::invalid_receiver;
            auto* inst=static_cast<InstanceObject*>(object);
            if(evaluated()||cache_changed||object->GetFirstCTrack()||!inst->IsMultiInstance()||r.count!=2||
               !valid_arg<Int32>(r.arguments[0])||!valid_arg<native_call::RealBuffer>(r.arguments[1]))return Status::invalid_arguments;
            auto snapshot=[&](std::vector<double>& matrices,std::vector<double>& rgb){
                std::size_t budget=mesh_topology::observation_limit;
                return observe_matrices(inst->GetInstanceMatrices(),inst->GetInstanceCount(),budget,matrices)&&
                       observe_colors(inst->GetInstanceColors(),inst->GetInstanceCount(),budget,rgb);
            };
            std::vector<double> matrices,rgb,seen_matrices,seen_rgb;
            const bool colors=method==Method::set_instance_colors;
            if(!snapshot(matrices,rgb)||!replace_instances(colors,std::get<Int32>(r.arguments[0]),
               std::get<native_call::RealBuffer>(r.arguments[1]).values,matrices,rgb))return Status::invalid_arguments;
            maxon::BaseArray<Matrix> transforms;
            maxon::BaseArray<maxon::Color64> palette;
            if(colors){
                for(std::size_t i=0;i<rgb.size();i+=3)
                    if(palette.Append(maxon::Color64(rgb[i],rgb[i+1],rgb[i+2]))==maxon::FAILED)return Status::failed;
            }else{
                for(std::size_t i=0;i<matrices.size();i+=12){
                    auto vec=[&](int j){return Vector(matrices[i+j],matrices[i+j+1],matrices[i+j+2]);};
                    Matrix m;m.off=vec(0);m.sqmat.v1=vec(3);m.sqmat.v2=vec(6);m.sqmat.v3=vec(9);
                    if(transforms.Append(m)==maxon::FAILED)return Status::failed;
                }
            }
            graphs.invalidate();tags.invalidate();nested.invalidate();ready=false;
            Scope live;
            if((colors?inst->SetInstanceColors(palette):inst->SetInstanceMatrices(transforms))==maxon::FAILED||
               !inst->Message(MSG_UPDATE)||!live.collect(doc,&scope)||!scope.same_members(live)||!inst->IsMultiInstance()||
               !snapshot(seen_matrices,seen_rgb)||seen_matrices!=matrices||seen_rgb!=rgb)return Status::failed;
            ready=true;out=true;return Status::ok;
        }
        if(method==Method::set_instance_matrix){
            if(object->GetType()!=Oinstance)return Status::invalid_receiver;
            if(evaluated()||cache_changed||object->GetFirstCTrack()||r.count!=2||!valid_arg<Int32>(r.arguments[0])||
               !valid_arg<native_call::RealBuffer>(r.arguments[1]))return Status::invalid_arguments;
            auto* inst=static_cast<InstanceObject*>(object);
            const auto index=std::get<Int32>(r.arguments[0]);
            const auto& values=std::get<native_call::RealBuffer>(r.arguments[1]).values;
            if(values.size()!=24)return Status::invalid_arguments;
            native_call::MatrixValue prior{},v{};
            std::copy_n(values.begin(),12,prior.begin());
            std::copy_n(values.begin()+12,12,v.begin());
            const auto count=inst->GetInstanceCount();
            std::size_t budget=mesh_topology::observation_limit;
            std::vector<double> expected,actual;
            if(!inst->IsMultiInstance()||!observe_matrices(inst->GetInstanceMatrices(),count,budget,expected)||
               !patch_matrix(expected,index,prior,v))return Status::invalid_arguments;
            Matrix m;m.off=Vector(v[0],v[1],v[2]);
            m.sqmat.v1=Vector(v[3],v[4],v[5]);m.sqmat.v2=Vector(v[6],v[7],v[8]);m.sqmat.v3=Vector(v[9],v[10],v[11]);
            graphs.invalidate();tags.invalidate();nested.invalidate();ready=false;
            budget=mesh_topology::observation_limit;
            Scope live;
            if(inst->SetInstanceMatrix(index,m)==maxon::FAILED||!inst->Message(MSG_UPDATE)||
               !live.collect(doc,&scope)||!scope.same_members(live)||inst->GetInstanceCount()!=count||
               !observe_matrices(inst->GetInstanceMatrices(),count,budget,actual)||actual!=expected)return Status::failed;
            ready=true;out=true;return Status::ok;
        }
        if(method==Method::instance_colors){
            if(object->GetType()!=Oinstance)return Status::invalid_receiver;
            if(r.count!=2||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            native_call::RealBuffer buffer;
            if(!color_page(static_cast<const InstanceObject*>(object)->GetInstanceColors(),std::get<Int32>(r.arguments[0]),
                           std::get<Int32>(r.arguments[1]),buffer))return Status::invalid_arguments;
            out=std::move(buffer);return Status::ok;
        }
        if(method==Method::instance_reference||method==Method::instance_count||method==Method::instance_multi||
           method==Method::instance_matrix_slice||method==Method::instance_deformed_slice||
           method==Method::instance_original_slice||method==Method::instance_local_slice){
            if(object->GetType()!=Oinstance)return Status::invalid_receiver;
            const auto* inst=static_cast<const InstanceObject*>(object);
            if(method==Method::instance_reference||method==Method::instance_count||method==Method::instance_multi){
                if(r.count)return Status::invalid_arguments;
                if(method==Method::instance_reference)return resource(scope,inst->GetReferenceObject(doc),out);
                if(method==Method::instance_multi){out=bool(inst->IsMultiInstance());return Status::ok;}
                const auto count=inst->GetInstanceCount();
                if(count>2147483647u)return Status::failed;
                out=std::array<std::int32_t,1>{static_cast<Int32>(count)};return Status::ok;
            }
            if(r.count!=2||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            const auto* array=method==Method::instance_matrix_slice?inst->GetInstanceMatrices():
                method==Method::instance_deformed_slice?inst->GetInstanceDeformationMatrices():
                method==Method::instance_original_slice?inst->GetInstanceUndeformedMatrices():inst->GetInstanceUndeformedLocalMatrices();
            native_call::RealBuffer buffer;
            if(!matrix_page(array,std::get<Int32>(r.arguments[0]),std::get<Int32>(r.arguments[1]),buffer))return Status::invalid_arguments;
            out=std::move(buffer);return Status::ok;
        }
        if(method==Method::mo_count||method==Method::mo_matrix||method==Method::mo_vector||
           method==Method::mo_real||method==Method::mo_long){
            if(!evaluated()||evaluation_fps!=doc->GetFps()||!near(doc->GetTime().Get(),BaseTime(evaluated_frame,evaluation_fps).Get())||
               r.count!=(method==Method::mo_count?1u:4u)||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
            const auto index=std::get<Int32>(r.arguments[0]);
            if(index<0||index>255)return Status::invalid_arguments;
            auto* tag=object->GetTag(ID_MOTAGDATA);
            if(!tag||tag->GetObject()!=object)return Status::invalid_receiver;
            GetMoDataMessage message;
            message.index=index;
            if(!tag->Message(MSG_GET_MODATA,&message)||!message.modata)return Status::invalid_receiver;
            const auto* motion=message.modata;
            const auto count=motion->GetCount();
            if(count<0||count>2147483647)return Status::failed;
            const auto total=static_cast<Int32>(count);
            if(method==Method::mo_count){out=std::array<Int32,1>{total};return Status::ok;}
            if(!valid_arg<TextValue>(r.arguments[1])||!valid_arg<Int32>(r.arguments[2])||
               !valid_arg<Int32>(r.arguments[3]))return Status::invalid_arguments;
            const auto& channel=std::get<TextValue>(r.arguments[1]).value;
            const auto start=std::get<Int32>(r.arguments[2]),size=std::get<Int32>(r.arguments[3]);
            native_call::RealBuffer page;
            bool ok=false;
            if(method==Method::mo_matrix){
                Int32 id=0;
                if(channel=="MODATA_MATRIX")id=MODATA_MATRIX;
                if(channel=="MODATA_LASTMAT")id=MODATA_LASTMAT;
                if(channel=="MODATA_STARTMAT")id=MODATA_STARTMAT;
                if(!id)return Status::invalid_arguments;
                const auto array=motion->GetMatrixArray(id);
                ok=motion_page(array,total,start,size,12,page,[](const auto& v,auto& values){
                    for(const auto& p:{v.off,v.sqmat.v1,v.sqmat.v2,v.sqmat.v3})values.insert(values.end(),{p.x,p.y,p.z});
                });
            }
            if(method==Method::mo_vector){
                Int32 id=0;
                if(channel=="MODATA_COLOR")id=MODATA_COLOR;
                if(channel=="MODATA_SIZE")id=MODATA_SIZE;
                if(channel=="MODATA_UVW")id=MODATA_UVW;
                if(!id)return Status::invalid_arguments;
                const auto array=motion->GetVectorArray(id);
                ok=motion_page(array,total,start,size,3,page,[](const auto& v,auto& values){
                    values.insert(values.end(),{v.x,v.y,v.z});
                });
            }
            if(method==Method::mo_real){
                Int32 id=0;
                if(channel=="MODATA_WEIGHT")id=MODATA_WEIGHT;
                if(channel=="MODATA_CLONE")id=MODATA_CLONE;
                if(channel=="MODATA_TIME")id=MODATA_TIME;
                if(channel=="MODATA_FALLOFF_WGT")id=MODATA_FALLOFF_WGT;
                if(channel=="MODATA_GROWTH")id=MODATA_GROWTH;
                if(!id)return Status::invalid_arguments;
                const auto array=motion->GetRealArray(id);
                ok=motion_page(array,total,start,size,1,page,[](const auto& v,auto& values){
                    values.push_back(static_cast<double>(v));
                });
            }
            if(method==Method::mo_long){
                Int32 id=0;
                if(channel=="MODATA_FLAGS")id=MODATA_FLAGS;
                if(channel=="MODATA_ALT_INDEX")id=MODATA_ALT_INDEX;
                if(!id)return Status::invalid_arguments;
                const auto array=motion->GetLongArray(id);
                ok=motion_page(array,total,start,size,1,page,[](const auto& v,auto& values){
                    values.push_back(static_cast<double>(v));
                });
            }
            if(!ok)return Status::invalid_arguments;
            out=std::move(page);return Status::ok;
        }
        if(method==Method::cache_points||method==Method::deform_cache_points){
            const auto projection=r.count==3&&valid_arg<Int32>(r.arguments[2])?std::get<Int32>(r.arguments[2]):0;
            const bool tree=projection==2||projection==3;
            if(!evaluated()||evaluation_fps!=doc->GetFps()||!near(doc->GetTime().Get(),BaseTime(evaluated_frame,evaluation_fps).Get())||
               (!tree&&r.count!=2&&((r.count!=3&&r.count!=4)||!valid_arg<bool>(r.arguments[2])||
                 (r.count==3?!std::get<bool>(r.arguments[2]):!valid_arg<native_call::IndexBuffer>(r.arguments[3]))))||
               !valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            const auto start=std::get<Int32>(r.arguments[0]),size=std::get<Int32>(r.arguments[1]);
            if(start<0||size<1||size>454||(projection==3&&(size>240||start>1024)))return Status::invalid_arguments;
            const auto* cache=method==Method::cache_points?object->GetCache():object->GetDeformCache();
            if(!cache){out=VoidValue{};return Status::ok;}
            if(tree){
                native_call::IndexBuffer page;
                const auto observe=[](const BaseObject* p,int& type,int& points,int& faces){
                    type=p->GetType();
                    if(p->IsInstanceOf(Opoint))points=static_cast<const PointObject*>(p)->GetPointCount();
                    if(p->IsInstanceOf(Opolygon))faces=static_cast<const PolygonObject*>(p)->GetPolygonCount();
                    return true;
                };
                if(projection==3){
                    native_call::RealBuffer transforms;
                    if(!cache_transforms<BaseObject>(cache,object,evaluated_frame,evaluation_fps,start,size,observe,transforms))
                        return Status::invalid_arguments;
                    out=std::move(transforms);return Status::ok;
                }
                if(!cache_tree<BaseObject>(cache,object,evaluated_frame,evaluation_fps,start,size,observe,page))return Status::invalid_arguments;
                out=std::move(page);return Status::ok;
            }
            if(r.count==4){
                cache=cache_descendant<BaseObject>(cache,object,std::get<native_call::IndexBuffer>(r.arguments[3]));
                if(!cache)return Status::invalid_arguments;
            }
            if(!cache->IsInstanceOf(Opoint)||cache==object)return Status::invalid_receiver;
            if(r.count>=3&&std::get<bool>(r.arguments[2])){
                native_call::IndexBuffer faces;
                if(!cache->IsInstanceOf(Opolygon)||!cache_faces(static_cast<const PolygonObject*>(cache),evaluated_frame,
                     evaluation_fps,start,size,faces))return Status::invalid_arguments;
                out=std::move(faces);return Status::ok;
            }
            native_call::RealBuffer buffer;
            if(!cache_page(static_cast<const PointObject*>(cache),evaluated_frame,evaluation_fps,start,size,buffer))return Status::invalid_arguments;
            out=std::move(buffer);return Status::ok;
        }
        if(method==Method::set_pos||method==Method::set_rot||method==Method::set_scale){
            if(r.count!=1||!valid_arg<VectorValue>(r.arguments[0]))return Status::invalid_arguments;
            const auto desired=std::get<VectorValue>(r.arguments[0]);
            for(auto v:desired)if(std::abs(v)>1e7||(method==Method::set_scale&&v<=0))return Status::invalid_arguments;
            graphs.invalidate();
            const Vector v(desired[0],desired[1],desired[2]);
            if(method==Method::set_pos)object->SetRelPos(v);
            else if(method==Method::set_rot)object->SetRelRot(v);
            else object->SetRelScale(v);
            const auto actual=copied(method==Method::set_pos?object->GetRelPos():method==Method::set_rot?object->GetRelRot():object->GetRelScale());
            if(!equal_vector(desired,actual))return Status::failed;
            out=VoidValue{};return Status::ok;
        }
        if(r.count)return Status::invalid_arguments;
        switch(method){
        case Method::down:return resource(scope,object->GetDown(),out);
        case Method::up:return resource(scope,object->GetUp(),out);
        case Method::next_object:return resource(scope,object->GetNext(),out);
        case Method::get_pos:out=copied(object->GetRelPos());return Status::ok;
        case Method::abs_pos:out=copied(object->GetAbsPos());return Status::ok;
        case Method::get_rot:out=copied(object->GetRelRot());return Status::ok;
        case Method::get_scale:out=copied(object->GetRelScale());return Status::ok;
        default:return Status::unknown_signature;
        }
    }
};
}
