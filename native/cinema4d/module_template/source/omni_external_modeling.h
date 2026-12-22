#pragma once
#include <optional>
#include "omni_spline_patch.h"
#include "omni_mesh_attribute.h"
#include "omni_selection_conversion.h"
#include "modelingids.h"
#include "lib_modeling.h"
#include "customgui_splinecontrol.h"
#include "omni_cleanup_verifier.h"
#include "omni_boundary_rings.h"
#include "omni_ngon_verifier.h"
#if __has_include("description/toolknifeplane.h")
#include "description/toolknifeplane.h"
#include "description/toolknifepath.h"
#else
#include "c4d_objects/description/toolknifeplane.h"
#include "c4d_objects/description/toolknifepath.h"
#endif
#if __has_include("description/toolextrude.h")
#include "description/toolextrude.h"
#else
#include "c4d_objects/description/toolextrude.h"
#endif
#if __has_include("description/toolextrudeinner.h")
#include "description/toolextrudeinner.h"
#else
#include "c4d_objects/description/toolextrudeinner.h"
#endif
#if __has_include("description/xbeveltool.h")
#include "description/xbeveltool.h"
#include "description/toolpointweld.h"
#include "description/tooledgecut.h"
#else
#include "c4d_objects/description/xbeveltool.h"
#include "c4d_objects/description/toolpointweld.h"
#include "c4d_objects/description/tooledgecut.h"
#endif
#if __has_include("description/toolbridge.h")
#include "description/toolbridge.h"
#else
#include "c4d_objects/description/toolbridge.h"
#endif
#if __has_include("description/toolloopselection.h")
#include "description/toolloopselection.h"
#include "description/toolringselection.h"
#else
#include "c4d_objects/description/toolloopselection.h"
#include "c4d_objects/description/toolringselection.h"
#endif
#include "omni_generated_modeling.h"
#include "omni_modeling_selection.h"
#include "omni_modeling_verifier.h"
#include "omni_surface_tags.h"
namespace omni::external::modeling {
inline const Command* find_command(std::string_view symbol){
    for(const auto& item:commands)if(item.name==symbol)return &item;
    return nullptr;
}
inline bool settings(const Command& command,const native_call::RealBuffer& values,BaseContainer& out){
    std::size_t width=0;
    for(std::size_t i=0;i<command.count;++i)width+=command.settings[i].kind==SettingKind::vector?3:1;
    if(values.values.size()<width)return false;
    std::size_t cursor=0;
    for(std::size_t i=0;i<command.count;++i){
        const auto& setting=command.settings[i];
        // Profile is the final setting. Its leading count is followed by XY pairs.
        if(setting.kind==SettingKind::profile){
            if(i+1!=command.count)return false;
            const auto n=values.values[cursor++];
            const bool custom=out.GetInt32(MDATA_BEVEL_SHAPING_MODE)==MDATA_BEVEL_SHAPING_MODE_USER;
            if(!custom)return n==0&&cursor==values.values.size();
            if(!std::isfinite(n)||n<setting.lo||n>setting.hi||std::floor(n)!=n||
               values.values.size()-cursor!=2*static_cast<std::size_t>(n))return false;
            GeData curve(CUSTOMDATATYPE_SPLINE,DEFAULTVALUE);
            auto* spline=curve.GetCustomDataTypeWritable<SplineData>();
            if(!spline)return false;
            spline->DeleteAllPoints();
            spline->SetRange(0.,1.,0.001,0.,1.,0.001);
            double previous=-1;
            for(Int32 j=0;j<static_cast<Int32>(n);++j){
                const auto x=values.values[cursor++],y=values.values[cursor++];
                if(!std::isfinite(x)||!std::isfinite(y)||x<=previous||x>1||y<0||y>1||
                   (j==0&&x!=0)||spline->InsertKnot(x,y)<0)return false;
                previous=x;
            }
            if(previous!=1||spline->GetKnotCount()!=static_cast<Int32>(n))return false;
            out.SetData(setting.id,curve);
            return true;
        }
        if(setting.kind==SettingKind::vector){
            const auto x=values.values[cursor++];
            const auto y=values.values[cursor++];
            const auto z=values.values[cursor++];
            for(auto v:{x,y,z})if(!std::isfinite(v)||v<setting.lo||v>setting.hi)return false;
            out.SetVector(setting.id,Vector(x,y,z));continue;
        }
        const auto v=values.values[cursor++];
        if(!std::isfinite(v)||v<setting.lo||v>setting.hi)return false;
        if(setting.kind==SettingKind::boolean){
            if(v!=0&&v!=1)return false;
            out.SetBool(setting.id,v==1);
        }else if(setting.kind==SettingKind::choice){
            if(std::floor(v)!=v||v<0||v>=setting.choices.size())return false;
            out.SetInt32(setting.id,setting.choices[static_cast<std::size_t>(v)]);
        }else if(setting.kind==SettingKind::integer){
            if(std::floor(v)!=v)return false;
            out.SetInt32(setting.id,static_cast<Int32>(v));
        }else{
            if((setting.id==MDATA_EXTRUDE_SUBDIVISION&&command.id==ID_MODELING_EXTRUDE_TOOL||
                setting.id==MDATA_BEVEL_SUB&&command.id==ID_XBEVELTOOL||
                setting.id==MDATA_EDGECUT_SUBDIV&&command.id==ID_MODELING_EDGECUT_TOOL)&&std::floor(v)!=v)return false;
            if(((command.id==ID_MODELING_EXTRUDE_TOOL&&setting.id==MDATA_EXTRUDE_OFFSET)||
                (command.id==ID_MODELING_EXTRUDE_INNER_TOOL&&setting.id==MDATA_EXTRUDEINNER_OFFSET))&&std::abs(v)<0.001)return false;
            out.SetFloat(setting.id,v);
        }
    }
    return cursor==values.values.size();
}
// Query the registered tool atom first, allowing its native description
// provider to contribute runtime metadata. A command without a tool atom
// can still have a registered resource description, or no description at all.
// Neither discovery source alone grants authority to execute arbitrary IDs.
inline Status resolve_description(const Command* command,native_call::IndexBuffer& result){
    if(!command||!GeIsMainThread())return Status::invalid_arguments;
    omni::DescriptionGuard guard;
    if(!guard.desc)return Status::failed;
    const auto* plugin=FindPlugin(command->id,PLUGINTYPE::TOOL);
    const bool runtime=plugin&&plugin->GetDescription(guard.desc,DESCFLAGS_DESC::NONE);
    if(!runtime&&!guard.desc->LoadDescription(command->id)){
        result.values.push_back(0);return Status::ok;
    }
    guard.cursor=guard.desc->BrowseInit();
    if(!guard.cursor)return Status::failed;
    // Four fields per reviewed setting: presence/type status, hidden flag,
    // explicit editability (-1 unknown), cycle verification (-1 not applicable
    // or missing, 0 mismatch, 1 all reviewed choices declared).
    result.values.assign(1+4*command->count,-1);
    result.values[0]=runtime?2:1;
    for(std::size_t i=0;i<command->count;++i)result.values[1+4*i]=0;
    const BaseContainer* info=nullptr;
    DescID id;
    DescID group;
    while(guard.desc->GetNext(guard.cursor,&info,id,group)){
        if(!info||id.GetDepth()!=1)continue;
        for(std::size_t i=0;i<command->count;++i){
            const auto& setting=command->settings[i];
            if(id[0].id!=setting.id)continue;
            const auto offset=1+4*i;
            if(result.values[offset]!=0)return Status::failed;
            const auto dtype=id[0].dtype;
            const auto expected=setting.kind==SettingKind::profile?CUSTOMDATATYPE_SPLINE:setting.kind==SettingKind::boolean?DTYPE_BOOL:setting.kind==SettingKind::real?DTYPE_REAL:setting.kind==SettingKind::vector?DTYPE_VECTOR:DTYPE_LONG;
            result.values[offset]=dtype==expected?1:2;
            result.values[offset+1]=info->GetBool(DESC_HIDE)?1:0;
            const auto* editable=info->GetDataPointer(DESC_EDITABLE);
            if(editable&&editable->GetType()==DA_LONG)result.values[offset+2]=editable->GetInt32()?1:0;
            if(setting.kind==SettingKind::choice){
                const auto* value=info->GetDataPointer(DESC_CYCLE);
                const auto* cycle=value&&value->GetType()==DA_CONTAINER?value->GetContainer():nullptr;
                if(cycle){
                    bool all=true;
                    for(std::size_t j=0;j<=static_cast<std::size_t>(setting.hi);++j)
                        if(!cycle->GetDataPointer(setting.choices[j]))all=false;
                    result.values[offset+3]=all?1:0;
                }
            }
        }
    }
    return Status::ok;
}
inline Status describe(const typed_wire::Request& r,Result& out){
    if(r.receiver!=document_receiver)return Status::invalid_receiver;
    if(r.count!=1||!valid_arg<TextValue>(r.arguments[0]))return Status::invalid_arguments;
    native_call::IndexBuffer result;
    const auto status=resolve_description(find_command(std::get<TextValue>(r.arguments[0]).value),result);
    if(status==Status::ok)out=std::move(result);
    return status;
}
// Do not guess native types when live evidence explicitly contradicts
// a generated binding. Missing descriptions are not treated as mismatches:
// public SendModelingCommand parameters may be programmatic-only.
inline bool resolved_settings(const Command& command){
    if(!command.count)return true;
    native_call::IndexBuffer metadata;
    if(resolve_description(&command,metadata)!=Status::ok||metadata.values.empty())return false;
    if(metadata.values[0]==0)return true;
    for(std::size_t i=0;i<command.count;++i){
        if(metadata.values[1+4*i]==2||metadata.values[4+4*i]==0)return false;
    }
    return true;
}
inline bool geometry(PolygonObject* mesh,std::vector<double>& out){
    if(!mesh||mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return false;
    std::size_t budget=mesh_topology::observation_limit;
    return Observation::observe_mesh(mesh,out,budget);
}
inline bool static_leaf(PolygonObject* mesh){
    return mesh&&!mesh->GetFirstCTrack()&&!mesh->GetFirstShader()&&!mesh->GetDown();
}
inline bool editable(PolygonObject* mesh){
    return static_leaf(mesh)&&mesh->GetNgonCount()==0&&geometry_storage::only(mesh);
}
// Canonical group IDs are a projection of the current SDK polygon translation
// map. They are never native pointers or durable topology identifiers.
inline bool group_selection(PolygonObject* mesh,const std::vector<std::int32_t>& ids,
                            std::vector<std::int32_t>& faces,std::vector<Int32>& groups){
    if(!mesh_topology::groups(mesh,groups)||groups.empty())return false;
    const auto count=*std::max_element(groups.begin(),groups.end())+1;
    std::vector<bool> selected(static_cast<std::size_t>(count),false);
    for(auto id:ids){
        if(id<0||id>=count||selected[static_cast<std::size_t>(id)])return false;
        selected[static_cast<std::size_t>(id)]=true;
    }
    for(std::size_t i=0;i<groups.size();++i)
        if(selected[static_cast<std::size_t>(groups[i])])faces.push_back(static_cast<std::int32_t>(i));
    return true;
}
// First N-gon creation policy: native untriangulate may join the triangle
// groups but must preserve the exact point/face buffers. This intentionally
// excludes native retriangulation and point renumbering until reviewed.
inline bool ngon_creation(PolygonObject* mesh,const std::vector<double>& before,const std::vector<double>& after){
    if(before!=after||mesh->GetNgonCount()<1)return false;
    std::vector<Int32> groups;
    if(!mesh_topology::groups(mesh,groups)||groups.empty())return false;
    const auto count=*std::max_element(groups.begin(),groups.end())+1;
    if(count>=static_cast<Int32>(groups.size()))return false;
    return connected_groups(mesh->GetPolygonR(),groups);
}
// Position-only writes can preserve documented per-corner UV and Phong data
// without remapping topology. Do not admit unobserved/custom tag payloads.
inline bool position_editable(PolygonObject* mesh){
    if(!mesh||mesh->GetFirstCTrack()||mesh->GetFirstShader()||mesh->GetDown())return false;
    unsigned storage=0;
    std::size_t count=0;
    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
        if(++count>1024)return false;
        const auto internal=geometry_storage::inspect(tag,mesh->GetPointCount(),mesh->GetPolygonCount(),storage);
        if(internal==geometry_storage::Kind::invalid)return false;
        if(internal==geometry_storage::Kind::valid)continue;
        if((tag->GetType()!=Tuvw&&tag->GetType()!=Tphong&&tag->GetType()!=Tnormal&&tag->GetType()!=Tvertexmap)||
           tag->GetFirstCTrack()||tag->GetFirstShader())return false;
    }
    return true;
}
// A first same-mesh bridge uses two disjoint faces of equal arity. The native tool
// supplies the side polygons; the observer checks the original faces,
// original points and each edge of the two source rings independently.
struct BridgePolicy {
    using Face=triangulation::Face;

    std::vector<Face> original;
    BoundaryRings rings;
    bool patch=false;
    Face start{};
    Face end{};
    std::size_t arity=0;
    static std::size_t corners(const Face& f){return f[2]==f[3]?3:4;}

    static bool contains(const Face& f,Int32 p){return std::find(f.begin(),f.end(),p)!=f.end();}
    static Face canonical(Face f){
        if(f[2]==f[3]){
            const auto tri=triangulation::oriented({f[0],f[1],f[2]});
            return {tri[0],tri[1],tri[2],tri[2]};
        }
        return triangulation::oriented_quad(f);
    }
    bool prepare(PolygonObject* mesh,const std::vector<std::int32_t>& indices,bool edges,bool smart){
        if(indices.size()!=2||indices[0]==indices[1])return false;
        const auto count=mesh->GetPolygonCount();
        const auto* faces=mesh->GetPolygonR();
        if(edges){
            patch=smart;
            if(!rings.trace(faces,count,indices,patch))return false;
            arity=std::max(rings.first.size(),rings.second.size());
        }else if(!faces||indices[0]<0||indices[1]<0||indices[0]>=count||indices[1]>=count)return false;
        for(Int32 i=0;i<count;++i){
            const auto& f=faces[i];original.push_back(canonical({f.a,f.b,f.c,f.d}));
        }
        if(edges){
            std::sort(original.begin(),original.end());
            return std::adjacent_find(original.begin(),original.end())==original.end();
        }
        start=original[indices[0]];end=original[indices[1]];
        arity=corners(start);
        if(corners(end)!=arity)return false;
        for(const auto& f:{start,end}){
            for(std::size_t i=0;i<arity;++i)for(std::size_t j=0;j<i;++j)if(f[i]==f[j])return false;
        }
        for(auto p:start)if(contains(end,p))return false;
        // Only isolated source faces: no already-shared boundary edges.
        for(Int32 i=0;i<count;++i){
            if(i==indices[0]||i==indices[1])continue;
            for(auto p:original[i])if(contains(start,p)||contains(end,p))return false;
        }
        std::sort(original.begin(),original.end());
        return std::adjacent_find(original.begin(),original.end())==original.end();
    }
    bool verify(PolygonObject* mesh,const std::vector<double>& before,const std::vector<double>& after,Int32 cuts)const{
        if(before.size()<2||after.size()<2||after[0]<before[0]||(!patch&&(after[0]!=before[0]+arity*cuts||after[1]!=before[1]+arity*(cuts+1))))return false;
        const auto point_end=2+3*static_cast<std::size_t>(before[0]);
        if(!std::equal(before.begin()+2,before.begin()+point_end,after.begin()+2))return false;
        const auto* faces=mesh->GetPolygonR();
        if(!faces)return false;
        std::vector<Face> actual;
        for(Int32 i=0;i<mesh->GetPolygonCount();++i){
            const auto& f=faces[i];actual.push_back(canonical({f.a,f.b,f.c,f.d}));
        }
        std::sort(actual.begin(),actual.end());
        if(!std::includes(actual.begin(),actual.end(),original.begin(),original.end()))return false;
        std::vector<Face> sides;
        std::set_difference(actual.begin(),actual.end(),original.begin(),original.end(),std::back_inserter(sides));
        if(patch)return rings.annulus(sides,static_cast<Int32>(before[0]),static_cast<Int32>(after[0]));
        if(!rings.first.empty())return bridge_strips(rings.first,rings.second,sides,static_cast<Int32>(before[0]),cuts);
        return bridge_strips({start.begin(),start.begin()+arity},{end.begin(),end.begin()+arity},
                             sides,static_cast<Int32>(before[0]),cuts);
    }
};
inline bool postcondition(const Command& command,PolygonObject* mesh,
    const std::vector<double>& before,const std::vector<double>& after,Int32 split_quads,Int32 previous_triangles){
    if(before.size()<2||after.size()<2)return false;
    if(command.post==Post::weld)return after[0]<before[0]&&after[1]<=before[1];
    if(command.post==Post::point_growth)return after[0]>before[0]&&after[1]>=before[1];
    if(command.post==Post::shrink)return after[0]<=before[0]&&after[1]<=before[1]&&(after[0]<before[0]||after[1]<before[1]);
    if(command.post==Post::growth)return after[0]>before[0]&&after[1]>before[1];
    if(command.post==Post::non_growth)return after[0]<=before[0]&&after[1]<=before[1];
    if(command.post!=Post::triangles||after[0]!=before[0]||after[1]!=before[1]+split_quads)return false;
    // Triangulation must preserve the exact input point positions and turn
    // every selected quad into two triangles, without losing existing faces.
    const auto point_tokens=2+3*static_cast<std::size_t>(before[0]);
    for(std::size_t i=2;i<point_tokens;++i)if(!near(before[i],after[i]))return false;
    const auto* polys=mesh->GetPolygonR();
    Int32 triangles=0;
    for(Int32 i=0;i<mesh->GetPolygonCount();++i)if(polys[i].c==polys[i].d)++triangles;
    return triangles==previous_triangles+2*split_quads;
}
inline bool face_edit_state(PolygonObject* mesh){
    return position_editable(mesh)&&!mesh->GetNgonCount()&&mesh->GetPointS()&&!mesh->GetPointS()->GetCount()&&
        mesh->GetEdgeS()&&!mesh->GetEdgeS()->GetCount()&&mesh->GetPointH()&&!mesh->GetPointH()->GetCount()&&
        mesh->GetPolygonH()&&!mesh->GetPolygonH()->GetCount()&&mesh->GetEdgeH()&&!mesh->GetEdgeH()->GetCount()&&
        mesh->GetPhongBreak()&&!mesh->GetPhongBreak()->GetCount();
}
template<class Invalidate>
Status write_spline(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Method method,Result& out,Invalidate invalidate){
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object||entry->object->GetType()!=Ospline)return Status::invalid_receiver;
    auto* spline=static_cast<SplineObject*>(entry->object);
    if(!GeIsMainThread()||spline->GetDocument()!=doc||spline->GetFirstCTrack()||!geometry_storage::only(spline)||
       r.count!=2||!valid_arg<Int32>(r.arguments[0]))return Status::invalid_arguments;
    const auto offset=std::get<Int32>(r.arguments[0]);
    std::vector<double> expected,actual;
    std::size_t budget=mesh_topology::observation_limit;
    if(!Observation::observe_mesh(spline,expected,budget))return Status::invalid_arguments;
    if(method==Method::spline_segment_write){
        if(!valid_arg<native_call::IndexBuffer>(r.arguments[1]))return Status::invalid_arguments;
        const auto& values=std::get<native_call::IndexBuffer>(r.arguments[1]).values;
        if(!SplinePatch::prepare(expected,true,offset,values))return Status::invalid_arguments;
        auto* segments=spline->GetSegmentW();
        if(!segments)return Status::invalid_arguments;
        invalidate();
        for(std::size_t i=0;i<values.size();i+=2){
            segments[offset+i/2].cnt=values[i];
            segments[offset+i/2].closed=values[i+1]!=0;
        }
    }else{
        if(!valid_arg<native_call::RealBuffer>(r.arguments[1]))return Status::invalid_arguments;
        const auto& v=std::get<native_call::RealBuffer>(r.arguments[1]).values;
        if(!SplinePatch::prepare(expected,false,offset,v))return Status::invalid_arguments;
        auto* tangents=spline->GetTangentW();
        if(!tangents)return Status::invalid_arguments;
        invalidate();
        for(std::size_t i=0;i<v.size();i+=6){
            tangents[offset+i/6].vl=Vector(v[i],v[i+1],v[i+2]);
            tangents[offset+i/6].vr=Vector(v[i+3],v[i+4],v[i+5]);
        }
    }
    Scope live;
    budget=mesh_topology::observation_limit;
    if(!spline->Message(MSG_UPDATE)||!live.collect(doc,&scope)||!scope.same_members(live)||
       !Observation::observe_mesh(spline,actual,budget)||actual.size()!=expected.size())return Status::failed;
    for(std::size_t i=0;i<actual.size();++i)if(!near(actual[i],expected[i]))return Status::failed;
    out=true;return Status::ok;
}

class Owner {
    struct Edit {std::uint32_t id;std::vector<double> mesh;std::vector<double> topology;std::vector<double> tags;};
    std::vector<Edit> edits;
    bool poisoned=false;
public:
    bool valid()const{return !poisoned;}
    void forget_removed(const Scope& scope){
        edits.erase(std::remove_if(edits.begin(),edits.end(),[&](const Edit& e){return !scope.get(e.id);}),edits.end());
    }
    bool verify(const Scope& scope)const{
        if(poisoned)return false;
        for(const auto& edit:edits){
            const auto* entry=scope.get(edit.id);
            if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return false;
            std::vector<double> actual;
            if(!geometry(static_cast<PolygonObject*>(entry->object),actual)||actual.size()!=edit.mesh.size())return false;
            for(std::size_t i=0;i<actual.size();++i)if(!near(actual[i],edit.mesh[i]))return false;
            std::vector<double> topology;
            std::size_t budget=mesh_topology::observation_limit;
            std::vector<double> tags;
            if(!mesh_topology::observe(static_cast<PolygonObject*>(entry->object),topology,budget)||topology!=edit.topology||
               !Observation::observe_mesh_tags(entry->object,tags,budget)||tags.size()!=edit.tags.size())return false;
            for(std::size_t i=0;i<tags.size();++i)if(!near(tags[i],edit.tags[i]))return false;
        }
        return true;
    }
    template<class Invalidate>
    Status write_points(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Method method,Result& out,Invalidate invalidate,BaseTag* requested=nullptr){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        if(r.count!=2||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<native_call::RealBuffer>(r.arguments[1]))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        const auto offset=std::get<std::int32_t>(r.arguments[0]);
        const auto& values=std::get<native_call::RealBuffer>(r.arguments[1]).values;
        const bool uv=method==Method::mesh_uv_write,weights=method==Method::mesh_weight_write;
        const bool normals=method==Method::mesh_normal_write;
        const unsigned width=(uv||normals)?12:weights?1:3;
        BaseTag* selected=nullptr;
        if(uv||weights||normals){
            selected=attribute_tag(mesh->GetFirstTag(),uv?Tuvw:weights?Tvertexmap:Tnormal,requested);
            if(!selected)return Status::invalid_arguments;
        }
        const auto live_count=(uv||normals)?mesh->GetPolygonCount():mesh->GetPointCount();
        if(values.empty()||values.size()%width||live_count<0||offset<0||offset>live_count||
           values.size()/width>static_cast<std::size_t>(live_count-offset)||mesh->GetDocument()!=doc||
           !position_editable(mesh))return Status::invalid_arguments;
        for(auto v:values)if(!std::isfinite(v)||std::abs(v)>1e7)return Status::invalid_arguments;
        std::vector<double> expected;
        std::vector<double> topology;
        std::vector<double> tag_values;
        std::size_t budget=mesh_topology::observation_limit;
        std::size_t base=0;
        if(!geometry(mesh,expected)||!mesh_topology::observe(mesh,topology,budget)||
           !Observation::observe_mesh_tags(mesh,tag_values,budget,selected,&base)||!verify(scope))return Status::invalid_arguments;
        auto prior=std::find_if(edits.begin(),edits.end(),[&](const Edit& e){return e.id==r.receiver;});
        const auto start=(selected?base:2)+width*static_cast<std::size_t>(offset);
        auto& destination=selected?tag_values:expected;
        if((selected&&!base)||start+values.size()>destination.size())return Status::invalid_arguments;
        for(std::size_t i=0;i<values.size();++i){
            if(weights&&(values[i]<0||values[i]>1))return Status::invalid_arguments;
            destination[start+i]=weights?static_cast<Float32>(values[i]):values[i];
        }
        std::vector<NormalStruct> prepared;
        if(normals){
            if(!normal_vectors(values))return Status::invalid_arguments;
            // Round-trip through a private tag before touching the mesh.
            OwnedResource<NormalTag,NormalTag::Free> scratch(NormalTag::Alloc(1));
            if(!scratch)return Status::failed;
            for(std::size_t i=0;i<values.size();i+=12){
                NormalStruct corners,stored;
                std::size_t j=i;
                for(auto* v:{&corners.a,&corners.b,&corners.c,&corners.d}){
                    *v=Vector(values[j],values[j+1],values[j+2]);j+=3;
                }
                auto handle=scratch.get()->GetDataAddressW();
                if(!handle)return Status::failed;
                NormalTag::Set(handle,0,corners);
                auto read=scratch.get()->GetDataAddressR();
                if(!read)return Status::failed;
                NormalTag::Get(read,0,stored);
                j=i;
                for(const auto& v:{stored.a,stored.b,stored.c,stored.d})for(auto x:copied(v)){
                    if(!std::isfinite(x)||std::abs(x-values[j])>1e-4)return Status::invalid_arguments;
                    destination[start+j++]=x;
                }
                prepared.push_back(corners);
            }
        }
        std::vector<const BaseTag*> tags;
        for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext())tags.push_back(tag);
        const auto status=native_command::execute_checked(
            []{return true;},[&]{invalidate();poisoned=true;},
            [&]{
                if(uv){
                    auto handle=static_cast<UVWTag*>(selected)->GetDataAddressW();
                    if(!handle)return false;
                    for(std::size_t i=0;i<values.size();i+=12){
                        UVWStruct corners;
                        auto j=i;
                        for(auto* v:{&corners.a,&corners.b,&corners.c,&corners.d}){
                            *v=Vector(values[j],values[j+1],values[j+2]);j+=3;
                        }
                        UVWTag::Set(handle,offset+static_cast<Int32>(i/12),corners);
                    }
                }else if(normals){
                    auto handle=static_cast<NormalTag*>(selected)->GetDataAddressW();
                    if(!handle)return false;
                    for(std::size_t i=0;i<prepared.size();++i)
                        NormalTag::Set(handle,offset+static_cast<Int32>(i),prepared[i]);
                }else if(weights){
                    auto* data=static_cast<VertexMapTag*>(selected)->GetDataAddressW();
                    if(!data)return false;
                    for(std::size_t i=0;i<values.size();++i)data[offset+i]=static_cast<Float32>(values[i]);
                }else{
                    auto* points=mesh->GetPointW();
                    if(!points)return false;
                    for(std::size_t i=0;i<values.size()/3;++i)
                        points[offset+i]=Vector(values[3*i],values[3*i+1],values[3*i+2]);
                }
                if(selected)native_command::notify_updated(selected,MSG_UPDATE);
                native_command::notify_updated(mesh,MSG_UPDATE);
                return true;
            },
            [&]{
                Scope live;
                if(!live.collect(doc,&scope)||!scope.same_members(live))return false;
                const auto* current=live.get(r.receiver);
                if(!current||current->object!=mesh||!position_editable(mesh))return false;
                std::vector<const BaseTag*> live_tags;
                for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext())live_tags.push_back(tag);
                if(tags!=live_tags)return false;
                std::vector<double> actual;
                std::vector<double> actual_topology;
                std::vector<double> actual_tags;
                std::size_t remaining=mesh_topology::observation_limit;
                if(!geometry(mesh,actual)||actual.size()!=expected.size()||
                   !mesh_topology::observe(mesh,actual_topology,remaining)||actual_topology!=topology||
                   !Observation::observe_mesh_tags(mesh,actual_tags,remaining)||actual_tags.size()!=tag_values.size())return false;
                for(std::size_t i=0;i<tag_values.size();++i){
                    const bool changed=uv&&i>=start&&i<start+values.size();
                    if(changed?!near(actual_tags[i],tag_values[i]):actual_tags[i]!=tag_values[i])return false;
                }
                for(std::size_t i=0;i<actual.size();++i)if(!near(actual[i],expected[i]))return false;
                if(prior==edits.end())edits.push_back({r.receiver,std::move(actual),std::move(topology),std::move(actual_tags)});
                else {prior->mesh=std::move(actual);prior->topology=std::move(topology);prior->tags=std::move(actual_tags);}
                poisoned=false;
                if(!verify(live)){poisoned=true;return false;}
                return true;
            });
        if(status==Status::ok)out=true;
        return status;
    }
    template<class Invalidate>
    Status resize(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,const MeshInput& input,Result& out,Invalidate invalidate){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        std::vector<double> before;
        // Require a clean component state for complete topology replacement;
        // callers must not silently discard hidden/selected or tagged data.
        if(mesh->GetDocument()!=doc||!editable(mesh)||!geometry(mesh,before)||!verify(scope)||
           !mesh->GetPointS()||mesh->GetPointS()->GetCount()||!mesh->GetPolygonS()||mesh->GetPolygonS()->GetCount()||
           !mesh->GetEdgeS()||mesh->GetEdgeS()->GetCount()||!mesh->GetPointH()||mesh->GetPointH()->GetCount()||
           !mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()||!mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()||
           !mesh->GetPhongBreak()||mesh->GetPhongBreak()->GetCount())return Status::invalid_arguments;
        auto prior=std::find_if(edits.begin(),edits.end(),[&](const Edit& e){return e.id==r.receiver;});
        const auto status=native_command::execute_checked(
            []{return true;},[&]{invalidate();poisoned=true;},
            [&]{return mesh->ResizeObject(input.points,input.polygons)&&input.write(mesh);},
            [&]{
                Scope live;
                if(!live.collect(doc,&scope)||!scope.same_members(live))return false;
                const auto* item=live.get(r.receiver);
                if(!item||item->object!=mesh||!input.matches(mesh))return false;
                std::vector<double> after;
                if(!geometry(mesh,after))return false;
                std::vector<double> topology;
                std::size_t budget=mesh_topology::observation_limit;
                if(!mesh_topology::observe(mesh,topology,budget))return false;
                std::vector<double> tag_values;
                if(!Observation::observe_mesh_tags(mesh,tag_values,budget))return false;
                if(prior==edits.end())edits.push_back({r.receiver,std::move(after),std::move(topology),std::move(tag_values)});
                else {prior->mesh=std::move(after);prior->topology=std::move(topology);prior->tags=std::move(tag_values);}
                poisoned=false;
                if(!verify(live)){poisoned=true;return false;}
                return true;
            });
        if(status==Status::ok)out=true;
        return status;
    }
    template<class Invalidate>
    Status sequence(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,Invalidate invalidate,
                    BaseObject* object,const Command& cmd){
        if(!object||object->GetType()!=Ospline||object->GetDocument()!=doc)return Status::invalid_receiver;
        auto* spline=static_cast<SplineObject*>(object);
        auto eligible=[&]{
            return !spline->GetFirstCTrack()&&geometry_storage::only(spline)&&!spline->GetDown()&&
                spline->GetPointS()&&!spline->GetPointS()->GetCount()&&spline->GetPointH()&&!spline->GetPointH()->GetCount();
        };
        const bool join=cmd.id==MCOMMAND_SPLINE_JOINSEGMENT,split=cmd.id==MCOMMAND_SPLINE_BREAKSEGMENT;
        const bool reorder=cmd.id==MCOMMAND_SPLINE_REORDER,add=cmd.id==MCOMMAND_SPLINE_ADDPOINT;
        const bool lineup=cmd.id==MCOMMAND_SPLINE_LINEUP;
        const bool local_handles=cmd.id==MCOMMAND_SPLINE_EQUALLENGTH||cmd.id==MCOMMAND_SPLINE_EQUALDIRECTION||
                                 cmd.id==MCOMMAND_SPLINE_HARDINTERPOLATION;
        if(!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
        const auto mode=std::get<Int32>(r.arguments[1]);
        const bool selected=join||split||reorder||((lineup||local_handles)&&mode==2);
        BaseContainer options;
        if(!eligible()||mode!=(selected?2:0)||
           !valid_arg<native_call::IndexBuffer>(r.arguments[2])||!valid_arg<native_call::RealBuffer>(r.arguments[3])||
           !settings(cmd,std::get<native_call::RealBuffer>(r.arguments[3]),options)||!resolved_settings(cmd))
            return Status::invalid_arguments;
        const auto& indices=std::get<native_call::IndexBuffer>(r.arguments[2]).values;
        if(lineup&&selected){
            if(indices.size()<3||indices.size()>static_cast<std::size_t>(spline->GetPointCount()))return Status::invalid_arguments;
            for(std::size_t i=0;i<indices.size();++i)
                if(indices[i]<0||indices[i]>=spline->GetPointCount()||(i&&indices[i]!=indices[i-1]+1))return Status::invalid_arguments;
        }else if(indices.size()!=(join?2u:selected?1u:0u))return Status::invalid_arguments;
        const int knot=selected?indices[0]:0;
        if(selected&&(knot<0||knot>=spline->GetPointCount()||
            ((join||split||reorder)&&knot==0)||(join&&indices[1]!=knot+1)))return Status::invalid_arguments;
        const int last=lineup&&selected?indices.back():spline->GetPointCount()-1;
        const int handle_knot=local_handles&&selected?knot:-1;
        const auto order=cmd.id==MCOMMAND_SPLINE_REVERSE?KnotOrder::reverse:cmd.id==MCOMMAND_SPLINE_MOVEUP?KnotOrder::up:
                         cmd.id==MCOMMAND_SPLINE_MOVEDOWN?KnotOrder::down:KnotOrder::hard;
        std::size_t budget=mesh_topology::observation_limit;
        std::vector<double> expected,actual;
        const auto rule=cmd.id==MCOMMAND_SPLINE_EQUALLENGTH?TangentRule::length:
                        cmd.id==MCOMMAND_SPLINE_EQUALDIRECTION?TangentRule::direction:
                        cmd.id==MCOMMAND_SPLINE_SOFTINTERPOLATION?TangentRule::soft:TangentRule::none;
        if(!Observation::observe_mesh(spline,expected,budget))return Status::invalid_arguments;
        if(lineup){
            if(spline->GetInterpolationType()!=SPLINETYPE::LINEAR||!lineup_shape(expected)||
               last-knot<2||check_lineup(expected,expected,knot,last))return Status::invalid_arguments;
            const auto a=expected.data()+5+3*knot,b=expected.data()+5+3*last;
            if(std::hypot(b[0]-a[0],b[1]-a[1],b[2]-a[2])<=1e-7)return Status::invalid_arguments;
        }else if(reorder){
            if(!spline->IsClosed()||!remap_knots(expected,KnotOrder::up,knot))return Status::invalid_arguments;
        }else if(join||split||add){
            if(spline->GetInterpolationType()!=SPLINETYPE::LINEAR||
               !segment_edit(expected,join?knot+1:knot,join,options.GetFloat(MDATA_SPLINE_ADDPOINTPOSITION)))
                return Status::invalid_arguments;
            if(add){
                options.SetInt32(MDATA_SPLINE_ADDPOINTSEGMENT,0);
                options.SetBool(MDATA_SPLINE_ADDPOINTSELECT,false);
            }
        }else if(rule==TangentRule::none){
            if(!remap_knots(expected,order,1,handle_knot))return Status::invalid_arguments;
        }else if(expected[0]<3||expected[0]!=expected[2]||expected[1]>1)return Status::invalid_arguments;
        ModelingCommandData data;
        data.doc=doc;data.op=spline;data.bc=&options;
        data.mode=selected?MODELINGCOMMANDMODE::POINTSELECTION:MODELINGCOMMANDMODE::ALL;
        data.flags=MODELINGCOMMANDFLAGS::NONE;
        invalidate();poisoned=true;
        for(auto index:indices){
            auto* selection=spline->GetWritablePointS();
            if(!selection||!selection->Select(index))return Status::failed;
        }
        if(!SendModelingCommand(cmd.id,data)||(data.result&&data.result->GetCount()))return Status::failed;
        Scope live;
        budget=mesh_topology::observation_limit;
        if(!live.collect(doc,&scope)||!scope.same_members(live))return Status::failed;
        if(selected){
            auto* selection=spline->GetWritablePointS();
            if(!selection)return Status::failed;
            selection->DeselectAll();
        }
        if(!eligible()||!Observation::observe_mesh(spline,actual,budget))return Status::failed;
        if((join||add)&&actual[1]==1&&actual.size()==expected.size()+2&&actual.back()==0&&actual[actual.size()-2]==actual[0]){
            actual[1]=0;actual.resize(expected.size());
        }
        if(actual.size()!=expected.size())return Status::failed;
        if(lineup){
            if(!check_lineup(expected,actual,knot,last))return Status::failed;
        }else if(rule!=TangentRule::none){
            if(!check_handles(expected,actual,rule,handle_knot))return Status::failed;
        }else for(std::size_t i=0;i<actual.size();++i)if(!near(actual[i],expected[i]))return Status::failed;
        poisoned=false;out=true;return Status::ok;
    }
    template<class Invalidate>
    Status invoke(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,Invalidate invalidate,Method method){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(method==Method::modeling_command&&r.count==4&&valid_arg<TextValue>(r.arguments[0])){
            const auto* cmd=find_command(std::get<TextValue>(r.arguments[0]).value);
            if(cmd&&cmd->post==Post::spline_order)return sequence(doc,scope,r,out,invalidate,entry?entry->object:nullptr,*cmd);
        }
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        // Kernel and projection methods share the command journal and reload checks.
        const bool create=method==Method::mesh_create_ngon;
        const Command create_command{"Modeling::CreateNgon",0,true,false,false,false,false,Post::ngon_create,0,{}};
        NewNgon created;
        std::vector<Int32> loop;
        const bool target=method==Method::mesh_weld_points;
        const bool project=method==Method::mesh_project_uv;
        const Command projection{"GenerateUVW",0,true,false,false,false,false,Post::uv,0,{}};
        TextureProjection projector;
        const Command kernel{"Modeling::WeldPoints",0,false,false,true,false,false,Post::weld,0,{}};
        const Command* command=&kernel;
        native_call::IndexBuffer operands;
        Int32 requested_mode=2;
        if(create){
            if(r.count!=1||!valid_arg<native_call::IndexBuffer>(r.arguments[0]))return Status::invalid_arguments;
            loop=std::get<native_call::IndexBuffer>(r.arguments[0]).values;
            command=&create_command;
            requested_mode=0;
        }else if(project){
            if(!projector.prepare(r))return Status::invalid_arguments;
            command=&projection;
            requested_mode=0;
        }else if(target){
            if(r.count!=2||!valid_arg<Int32>(r.arguments[0])||!valid_arg<Int32>(r.arguments[1]))return Status::invalid_arguments;
            operands.values={std::get<Int32>(r.arguments[0]),std::get<Int32>(r.arguments[1])};
        }else{
            if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1])||
               (!valid_arg<native_call::IndexBuffer>(r.arguments[2])&&!valid_arg<native_call::NullValue>(r.arguments[2]))||
               !valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
            command=find_command(std::get<TextValue>(r.arguments[0]).value);
            if(!command||command->post==Post::detached_polygon)return Status::invalid_arguments;
            requested_mode=std::get<std::int32_t>(r.arguments[1]);
        }
        const bool group_mode=requested_mode==4;
        if(group_mode&&!command->ngon)return Status::invalid_arguments;
        const auto mode=group_mode?1:requested_mode;
        if(mode<0||mode>3||(mode==0&&!command->all)||(mode==1&&!command->polygon)||
           (mode==2&&!command->point)||(mode==3&&!command->edge))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        std::vector<double> before;
        if(mesh->GetDocument()!=doc||!geometry(mesh,before)||!verify(scope))return Status::invalid_arguments;
        const bool path_selection=command->post==Post::selection_path;
        const bool whole=command->post==Post::selection_all||command->post==Post::selection_none;
        const bool convert=command->post==Post::selection_convert;
        std::vector<std::int32_t> converted;
        const bool phong=command->post==Post::phong;
        const bool from_phong=command->post==Post::selection_phong;
        std::vector<Int32> expected_breaks;
        const bool visibility=command->post==Post::visibility;
        const bool global_visibility=command->id==MCOMMAND_HIDEINVERT||command->id==MCOMMAND_UNHIDE;
        std::vector<Int32> hidden_result,prior_selection;
        const bool neighbors=command->post==Post::selection_neighbors;
        const bool selection_only=neighbors||phong||from_phong||visibility||convert||whole||path_selection||command->post==Post::selection_inverse||
            command->post==Post::selection_grow||command->post==Post::selection_shrink||command->post==Post::selection_connected;
        const bool face_edit=command->post==Post::disconnect||command->post==Post::reverse_normals;
        const bool uv=command->post==Post::uv;
        const bool removing=command->post==Post::ngon_remove;
        std::vector<std::int32_t> live_indices;
        const auto* explicit_indices=(target||project||create)?&operands:std::get_if<native_call::IndexBuffer>(&r.arguments[2]);
        if(!explicit_indices&&(path_selection||command->post==Post::bridge||
           !current_indices(mesh,requested_mode,live_indices,visibility)))return Status::invalid_arguments;
        const auto& indices=explicit_indices?explicit_indices->values:live_indices;
        if((from_phong||global_visibility)&&(!explicit_indices||!indices.empty()))return Status::invalid_arguments;
        if((mode==0&&!indices.empty())||(mode!=0&&indices.empty()&&!whole&&!from_phong&&!global_visibility&&command->post!=Post::selection_inverse)||
           (command->post==Post::weld&&indices.size()<2))return Status::invalid_arguments;
        TaggedTriangulation tag_verifier;
        TaggedGrowth growth;
        const bool exact_tag_triangles=command->post==Post::triangles;
        const bool ngon_triangles=exact_tag_triangles&&mesh->GetNgonCount()!=0;
        if(ngon_triangles&&mode!=0)return Status::invalid_arguments;
        const bool topology_growth=command->post==Post::bridge||command->post==Post::growth||command->post==Post::point_growth;
        if(selection_only){
            if(!position_editable(mesh)||(path_selection&&(indices.size()!=1||mode!=3)))return Status::invalid_arguments;
        }else if(topology_growth){
            if(!growth.prepare(mesh))return Status::invalid_arguments;
        }else if(exact_tag_triangles){
            if(!static_leaf(mesh))return Status::invalid_arguments;
        }else if(face_edit||uv){
            if(!face_edit_state(mesh))return Status::invalid_arguments;
        }else if(create){
            std::vector<Int32> original;
            if(!static_leaf(mesh)||!geometry_storage::only(mesh)||!mesh_topology::groups(mesh,original)||
               !created.prepare(mesh->GetPolygonR(),original,mesh->GetPointCount(),loop))return Status::invalid_arguments;
        }else if(removing){
            if(!static_leaf(mesh)||!geometry_storage::only(mesh)||mesh->GetNgonCount()<1)return Status::invalid_arguments;
        }else if(!editable(mesh))return Status::invalid_arguments;
        const auto face_count=mesh->GetPolygonCount();
        if(command->post==Post::align_normals&&(!face_edit_state(mesh)||
           !valid_edge_source(mesh->GetPolygonR(),face_count,mesh->GetPointCount())))return Status::invalid_arguments;
        if(command->post==Post::ngon_merge){
            const auto* polys=mesh->GetPolygonR();
            if(!polys||face_count<2)return Status::invalid_arguments;
            if(command->id==MCOMMAND_MELT){
                if(indices.size()<2)return Status::invalid_arguments;
            }else for(Int32 i=0;i<face_count;++i)if(polys[i].c!=polys[i].d)return Status::invalid_arguments;
            if(!mesh->GetPointH()||mesh->GetPointH()->GetCount()||!mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()||
               !mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()||!mesh->GetPhongBreak()||mesh->GetPhongBreak()->GetCount())return Status::invalid_arguments;
        }
        std::vector<std::int32_t> group_faces;
        std::vector<Int32> groups;
        if(group_mode&&!group_selection(mesh,indices,group_faces,groups))return Status::invalid_arguments;
        BaseContainer options;
        if(!target&&!project&&!create&&(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options)||
           !resolved_settings(*command)))return Status::invalid_arguments;
        if(neighbors){
            if(mode!=2||mesh->GetNgonCount())return Status::invalid_arguments;
            if(command->id==MCOMMAND_SELECTADJACENT){
                if(!point_ring(mesh->GetPolygonR(),face_count,mesh->GetPointCount(),indices,converted))return Status::invalid_arguments;
            }else{
                options.SetInt32(MDATA_MIRRORSELECTION_MODE,0);
                options.SetInt32(MDATA_MIRRORSELECTION_SPACE,0);
                if(!reflected_points(mesh->GetPointR(),mesh->GetPointCount(),indices,
                    options.GetInt32(MDATA_MIRRORSELECTION_PLANE),options.GetFloat(MDATA_MIRRORSELECTION_TOLERANCE),converted))
                    return Status::invalid_arguments;
            }
        }
        if(command->id==MCOMMAND_CONVERTSELECTION){
            // Point to polygon, with complete face membership required.
            options.SetInt32(MDATA_CONVERTSELECTION_LEFT,0);
            options.SetInt32(MDATA_CONVERTSELECTION_RIGHT,2);
            options.SetBool(MDATA_CONVERTSELECTION_TOLERANT,false);
        }
        BridgePolicy bridge;
        const bool boundary=command->post==Post::bridge&&mode==3;
        if(command->post==Post::bridge){
            const bool smart=options.GetBool(MDATA_BRIDGE_USE_SMART_BRIDGE);
            if((smart&&!boundary)||!bridge.prepare(mesh,indices,boundary,smart))return Status::invalid_arguments;
        }
        std::optional<ComponentSelection> selection(std::in_place,mesh,mode);
        if(!selection->prepare(boundary?bridge.rings.selection:group_mode?group_faces:indices,visibility))return Status::invalid_arguments;
        if(phong||from_phong){
            using Phong=ComponentSelection::Phong;
            if(mesh->GetNgonCount()!=0||!selection->phong(from_phong?Phong::read:
                command->id==MCOMMAND_BREAKPHONG?Phong::set:Phong::clear,expected_breaks))return Status::invalid_arguments;
        }
        if(visibility){
            std::vector<Int32> prior_hidden;
            if(!hidden_indices(mesh,mode,prior_hidden)||!current_indices(mesh,mode,prior_selection,true))return Status::invalid_arguments;
            const auto limit=mode==1?mesh->GetPolygonCount():mesh->GetPointCount();
            for(Int32 i=0;i<limit;++i){
                const bool hidden=std::binary_search(prior_hidden.begin(),prior_hidden.end(),i);
                if(command->id==MCOMMAND_UNHIDE)continue;
                if(command->id==MCOMMAND_HIDEINVERT?!hidden:
                   (hidden||selection->selected(i)==(command->id==MCOMMAND_HIDESELECTED)))hidden_result.push_back(i);
            }
        }
        Int32 split_quads=0;
        Int32 previous_triangles=0;
        if(command->post==Post::triangles){
            const auto* polys=mesh->GetPolygonR();
            if(!polys)return Status::invalid_arguments;
            std::vector<bool> selected_faces;
            for(Int32 i=0;i<face_count;++i){
                const bool selected=mode==0||selection->selected(i);
                if(polys[i].c==polys[i].d)++previous_triangles;
                else if(selected)++split_quads;
                selected_faces.push_back(selected);
            }
            if(!tag_verifier.prepare(mesh,selected_faces,mode==1))return Status::invalid_arguments;
        }
        if((command->id==MCOMMAND_UVUNWRAP&&options.GetBool(MDATA_UVUNWRAP_POLYGON)!=(mode==1))||
           (command->id==MCOMMAND_UVWELDRELAX&&options.GetBool(MDATA_UVWELDRELAX_POLYGON)!=(mode==1))||
           (command->id==ID_MODELING_KNIFE_PLANE&&options.GetBool(MDATA_KNIFEPLANE_SELECTED)!=(mode==1)))return Status::invalid_arguments;
        if(command->id==MCOMMAND_SUBDIVIDE){
            const auto levels=options.GetInt32(MDATA_SUBDIVIDE_SUB);
            const auto steps=options.GetInt32(MDATA_SUBDIVIDE_SIMPLESUB)+1;
            const std::size_t factor=std::max(1<<(2*levels),steps*steps);
            const auto selected=mode==0?static_cast<std::size_t>(face_count):(group_mode?group_faces:indices).size();
            if(11+3ull*mesh->GetPointCount()+6ull*(face_count+(factor-1)*selected)>mesh_topology::observation_limit)
                return Status::invalid_arguments;
        }
        Surface expected;
        if(target&&!expected.read(before,{indices[0]},true,indices[1]))return Status::invalid_arguments;
        if(command->post==Post::shrink&&!expected.read(before,indices,mode==2))return Status::invalid_arguments;
        if(command->post==Post::mirror){
            const auto normal=copied(options.GetVector(MDATA_MIRROR_VECTOR));
            if(!near(std::sqrt(normal[0]*normal[0]+normal[1]*normal[1]+normal[2]*normal[2]),1.0)||
               !expected.read(before))return Status::invalid_arguments;
        }
        SurfaceTags surface;
        if((face_edit||uv)&&!surface.prepare(mesh,*command,options,[&](Int32 i){return mode==0||selection->selected(i);}))
            return Status::invalid_arguments;
        FaceEdit face_verifier;
        if(face_edit){
            const bool separate=command->post==Post::disconnect;
            if(!face_edit_state(mesh)||!face_verifier.prepare(mesh->GetPolygonR(),face_count,mesh->GetPointCount(),
               [&](Int32 i){return mode==0||selection->selected(i);},separate,
               separate&&options.GetBool(MDATA_DISCONNECT_PRESERVEGROUPS)))return Status::invalid_arguments;
        }
        std::vector<double> prior_topology,prior_tags;
        std::vector<const BaseTag*> prior_members;
        std::vector<maxon::String> prior_names;
        if(path_selection){
            const auto seed=indices[0];
            const auto* faces=mesh->GetPolygonR();
            if(!faces||seed<0||seed/4>=face_count)return Status::invalid_arguments;
            const auto& f=faces[seed/4];
            const Int32 points[]={f.a,f.b,f.c,f.d};
            const auto side=seed%4;
            if(points[side]==points[(side+1)%4])return Status::invalid_arguments;
            const bool loop=command->id==ID_MODELING_LOOP_TOOL;
            options.SetInt32(loop?MDATA_LOOP_FIRST_VERTEX:MDATA_RING_FIRST_VERTEX,points[side]);
            options.SetInt32(loop?MDATA_LOOP_SECOND_VERTEX:MDATA_RING_SECOND_VERTEX,points[(side+1)%4]);
            options.SetInt32(loop?MDATA_LOOP_POLYGON_INDEX:MDATA_RING_POLYGON_INDEX,seed/4);
            options.SetInt32(loop?MDATA_LOOP_SELECTION_TYPE:MDATA_RING_SELECTION_TYPE,SELECTION_NEW);
            options.SetLink(loop?MDATA_LOOP_SEL_POLYGON_OBJECT:MDATA_RING_SEL_POLYGON_OBJECT,mesh);
        }
        if(selection_only){
            std::size_t budget=mesh_topology::observation_limit;
            if(convert&&(mesh->GetNgonCount()||!converted_selection(mesh->GetPolygonR(),mesh->GetPolygonCount(),
                mesh->GetPointCount(),mode==1,indices,converted)))return Status::invalid_arguments;
            if(!mesh_topology::observe(mesh,prior_topology,budget,convert?4:mode,visibility?mode:0,phong)||!Observation::observe_mesh_tags(mesh,prior_tags,budget))return Status::invalid_arguments;
            for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
                prior_members.push_back(tag);prior_names.push_back(tag->GetName());
            }
        }
        if(command->post==Post::bridge){
            const auto cuts=options.GetInt32(MDATA_BRIDGE_SUBDIVISION);
            if(11+3ull*mesh->GetPointCount()+6ull*face_count+bridge.arity*(9ull*cuts+6)>mesh_topology::observation_limit)return Status::invalid_arguments;
            if(options.GetBool(MDATA_BRIDGE_RESTRICT)!=boundary)return Status::invalid_arguments;
            // Public Bridge operands are native object links and element
            // indices. The owner resolves both links to this same live mesh.
            options.SetLink(MDATA_BRIDGE_OBJINDEX1,mesh);
            options.SetLink(MDATA_BRIDGE_OBJINDEX2,mesh);
            options.SetInt32(MDATA_BRIDGE_ELEMENT1,indices[0]);
            options.SetInt32(MDATA_BRIDGE_ELEMENT2,indices[1]);
        }
        auto prior=std::find_if(edits.begin(),edits.end(),[&](const Edit& e){return e.id==r.receiver;});
        ModelingCommandData data;
        data.doc=doc;
        data.op=mesh;
        data.bc=&options;
        data.mode=mode==0?MODELINGCOMMANDMODE::ALL:mode==1?MODELINGCOMMANDMODE::POLYGONSELECTION:
            mode==2?MODELINGCOMMANDMODE::POINTSELECTION:MODELINGCOMMANDMODE::EDGESELECTION;
        data.flags=MODELINGCOMMANDFLAGS::NONE;
        std::vector<std::int32_t> selected_result;
        const auto status=native_command::execute_checked(
            []{return true;},
            [&]{invalidate();poisoned=true;},
            [&]{
                if(create){
                    AutoAlloc<Modeling> engine;
                    if(!engine||!engine->InitObject(mesh))return false;
                    // The returned index is local to the modeling engine.
                    // Commit and verify the complete output independently.
                    const auto index=engine->CreateNgon(mesh,loop.data(),static_cast<Int32>(loop.size()),0);
                    (void)index;
                    if(!engine->Commit(mesh))return false;
                    mesh->Message(MSG_UPDATE);
                    return true;
                }
                if(target){
                    AutoAlloc<Modeling> engine;
                    if(!engine||!engine->InitObject(mesh)||!engine->WeldPoints(mesh,indices[0],indices[1])||
                       !engine->Commit(mesh))return false;
                    mesh->Message(MSG_UPDATE);
                    return true;
                }
                if(project)return projector.apply(mesh);
                if((!global_visibility&&!selection->apply())||(uv&&!surface.initialize(mesh)))return false;
                // Neighbor borrows the current polygon array. Even a selection
                // command may replace storage while retaining identical values.
                if(mode==3)selection.reset();
                return SendModelingCommand(command->id,data);
            },
            [&]{
                Scope live;
                if(!live.collect(doc,&scope)||!scope.same_members(live))return false;
                const auto* current=live.get(r.receiver);
                if(!current||current->object!=mesh)return false;
                if(data.result&&data.result->GetCount()!=0)return false;
                std::vector<double> after;
                if(!geometry(mesh,after))return false;
                if(selection_only){
                    std::vector<double> actual_topology,actual_tags;
                    std::vector<const BaseTag*> members;
                    std::vector<maxon::String> names;
                    std::size_t budget=mesh_topology::observation_limit;
                    if(before!=after||!position_editable(mesh)||!mesh_topology::observe(mesh,actual_topology,budget,convert?4:mode,visibility?mode:0,phong)||
                       !Observation::observe_mesh_tags(mesh,actual_tags,budget)||actual_topology!=prior_topology||actual_tags!=prior_tags)return false;
                    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
                        members.push_back(tag);names.push_back(tag->GetName());
                    }
                    if(mode==3&&!selection.emplace(mesh,mode).prepare(indices))return false;
                    using Check=ComponentSelection::Check;
                    const auto check=command->post==Post::selection_all?Check::full:
                        command->post==Post::selection_none?Check::empty:
                        command->post==Post::selection_inverse?Check::inverse:
                        command->post==Post::selection_shrink?Check::subset:
                        command->post==Post::selection_connected?Check::connected:Check::superset;
                    if(members!=prior_members||names!=prior_names)return false;
                    if(phong||from_phong){
                        std::vector<Int32> observed;
                        if(!selection->phong(ComponentSelection::Phong::read,observed)||observed!=expected_breaks)return false;
                        if(from_phong){
                            if(!selection->observe(Check::read,&selected_result)||selected_result!=expected_breaks)return false;
                        }else if(!selection->observe(Check::exact))return false;
                    }else if(visibility){
                        std::vector<Int32> actual_hidden,actual_selection;
                        if(!hidden_indices(mesh,mode,actual_hidden)||actual_hidden!=hidden_result||
                           !current_indices(mesh,mode,actual_selection,true))return false;
                        if(!global_visibility){
                            prior_selection=indices;
                            std::sort(prior_selection.begin(),prior_selection.end());
                        }
                        // The SDK can deselect newly hidden components.
                        if(!std::includes(prior_selection.begin(),prior_selection.end(),actual_selection.begin(),actual_selection.end()))return false;
                        for(auto i:prior_selection)if(!std::binary_search(actual_selection.begin(),actual_selection.end(),i)&&
                            !std::binary_search(hidden_result.begin(),hidden_result.end(),i))return false;
                    }else if(neighbors){
                        if(!current_indices(mesh,2,selected_result)||selected_result!=converted)return false;
                    }else if(convert){
                        std::vector<std::int32_t> source;
                        auto sorted=indices;
                        std::sort(sorted.begin(),sorted.end());
                        if(!current_indices(mesh,mode,source)||source!=sorted||
                           !current_indices(mesh,mode==1?2:1,selected_result)||selected_result!=converted)return false;
                    }else if(!selection->observe(check,&selected_result)||
                             (group_mode&&!project_groups(groups,selected_result)))return false;
                }else if(face_edit||uv){
                    if(!face_edit_state(mesh)||(uv?before!=after:!face_verifier.verify(mesh->GetPolygonR(),mesh->GetPolygonCount(),before,after))||
                       !surface.verify(mesh))return false;
                }else if(create){
                    const auto point_end=2+3ull*mesh->GetPointCount();
                    std::vector<Int32> actual;
                    if(!static_leaf(mesh)||!geometry_storage::only(mesh)||before[0]!=after[0]||
                       !std::equal(before.begin()+2,before.begin()+point_end,after.begin()+2)||
                       !mesh_topology::groups(mesh,actual)||!created.verify(mesh->GetPolygonR(),actual)||
                       !connected_groups(mesh->GetPolygonR(),actual))return false;
                }else if(removing){
                    if(!editable(mesh)||before!=after)return false;
                }else if(command->post==Post::ngon_merge){
                    if(!static_leaf(mesh)||!geometry_storage::only(mesh)||!ngon_creation(mesh,before,after))return false;
                    if(command->id==MCOMMAND_MELT){
                        std::vector<Int32> merged;
                        if(!mesh_topology::groups(mesh,merged)||merged.size()!=static_cast<std::size_t>(face_count))return false;
                        const auto group=merged[indices[0]];
                        for(Int32 i=0;i<face_count;++i)if((merged[i]==group)!=selection->selected(i))return false;
                        if(*std::max_element(merged.begin(),merged.end())+indices.size()!=merged.size())return false;
                    }
                }else{
                    if(topology_growth){
                        if(!growth.verify(mesh))return false;
                    }else if(exact_tag_triangles){if(!tag_verifier.verify(mesh))return false;}
                    else if(!editable(mesh))return false;
                    if(command->post==Post::align_normals){
                        if(!aligned_faces(before,after))return false;
                    }else if(command->id==MCOMMAND_OPTIMIZE&&options.GetBool(MDATA_OPTIMIZE_UNUSEDPOINTS)&&
                             !options.GetBool(MDATA_OPTIMIZE_POINTS)&&!options.GetBool(MDATA_OPTIMIZE_POLYGONS)){
                        if(!compacted_points(before,after))return false;
                    }else if(command->post==Post::bridge){
                        if(!bridge.verify(mesh,before,after,options.GetInt32(MDATA_BRIDGE_SUBDIVISION)))return false;
                    }else if(target||command->post==Post::shrink||command->post==Post::mirror){
                        Surface observed;
                        if(!observed.read(after))return false;
                        if(command->post==Post::mirror){
                            if(!expected.reflected(observed,copied(options.GetVector(MDATA_MIRROR_POINT)),
                               copied(options.GetVector(MDATA_MIRROR_VECTOR)),options.GetBool(MDATA_MIRROR_DUPLICATE)))return false;
                        }else if(command->post==Post::shrink){
                            if(expected.faces!=observed.faces||!std::includes(expected.points.begin(),expected.points.end(),
                               observed.points.begin(),observed.points.end())||before==after)return false;
                        }else if(!expected.exact(observed))return false;
                    }else if(!postcondition(*command,mesh,before,after,split_quads,previous_triangles))return false;
                }
                std::vector<double> topology;
                std::size_t budget=mesh_topology::observation_limit;
                if(!mesh_topology::observe(mesh,topology,budget))return false;
                std::vector<double> tag_values;
                if(!Observation::observe_mesh_tags(mesh,tag_values,budget))return false;
                if(prior==edits.end())edits.push_back({r.receiver,std::move(after),std::move(topology),std::move(tag_values)});
                else {prior->mesh=std::move(after);prior->topology=std::move(topology);prior->tags=std::move(tag_values);}
                poisoned=false;
                if(!verify(live)){poisoned=true;return false;}
                return true;
            });
        if(status==Status::ok){
            if(!selection_only||visibility||phong)out=true;
            else if(selected_result.size()<=native_call::bulk_limit)
                out=native_call::IndexBuffer{std::move(selected_result)};
            else out=std::array<std::int32_t,1>{static_cast<std::int32_t>(selected_result.size())};
        }
        return status;
    }
};
}
