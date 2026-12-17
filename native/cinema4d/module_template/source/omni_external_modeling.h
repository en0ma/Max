#pragma once
#include <optional>
#include "modelingids.h"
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
#include "omni_tagged_triangulation.h"
namespace omni::external::modeling {
inline const Command* find_command(std::string_view symbol){
    for(const auto& item:commands)if(item.name==symbol)return &item;
    return nullptr;
}
inline bool settings(const Command& command,const native_call::RealBuffer& values,BaseContainer& out){
    std::size_t width=0;
    for(std::size_t i=0;i<command.count;++i)width+=command.settings[i].kind==SettingKind::vector?3:1;
    if(values.values.size()!=width)return false;
    std::size_t cursor=0;
    for(std::size_t i=0;i<command.count;++i){
        const auto& setting=command.settings[i];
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
        }else out.SetFloat(setting.id,v);
    }
    return true;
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
            const auto expected=setting.kind==SettingKind::boolean?DTYPE_BOOL:setting.kind==SettingKind::real?DTYPE_REAL:setting.kind==SettingKind::vector?DTYPE_VECTOR:DTYPE_LONG;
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
    return static_leaf(mesh)&&mesh->GetNgonCount()==0&&!mesh->GetFirstTag();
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
    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext())
        if((tag->GetType()!=Tuvw&&tag->GetType()!=Tphong&&tag->GetType()!=Tnormal&&tag->GetType()!=Tvertexmap)||
           tag->GetFirstCTrack()||tag->GetFirstShader())return false;
    return true;
}
// A first same-mesh bridge uses two disjoint faces of equal arity. The native tool
// supplies the side polygons; the observer checks the original faces,
// original points and each edge of the two source rings independently.
struct BridgePolicy {
    using Face=triangulation::Face;
    using Edge=std::array<Int32,2>;
    std::vector<Face> original;
    Face start{};
    Face end{};
    std::size_t arity=0;
    static std::size_t corners(const Face& f){return f[2]==f[3]?3:4;}
    static Edge edge(Int32 a,Int32 b){return {std::min(a,b),std::max(a,b)};}
    static bool contains(const Face& f,Int32 p){return std::find(f.begin(),f.end(),p)!=f.end();}
    static Face canonical(Face f){
        if(f[2]==f[3]){
            const auto tri=triangulation::oriented({f[0],f[1],f[2]});
            return {tri[0],tri[1],tri[2],tri[2]};
        }
        return triangulation::oriented_quad(f);
    }
    bool prepare(PolygonObject* mesh,const std::vector<std::int32_t>& indices){
        if(indices.size()!=2||indices[0]==indices[1])return false;
        const auto count=mesh->GetPolygonCount();
        const auto* faces=mesh->GetPolygonR();
        if(!faces||indices[0]<0||indices[1]<0||indices[0]>=count||indices[1]>=count)return false;
        for(Int32 i=0;i<count;++i){
            const auto& f=faces[i];original.push_back(canonical({f.a,f.b,f.c,f.d}));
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
    bool verify(PolygonObject* mesh,const std::vector<double>& before,const std::vector<double>& after)const{
        if(before.size()<2||after.size()<2||after[0]!=before[0]||after[1]!=before[1]+arity)return false;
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
        if(sides.size()!=arity)return false;
        std::vector<Edge> a_edges,b_edges,cross;
        for(const auto& face:sides){
            unsigned a=0,b=0;
            for(std::size_t i=0;i<4;++i){
                for(std::size_t j=0;j<i;++j)if(face[i]==face[j])return false;
                a+=contains(start,face[i]);b+=contains(end,face[i]);
                const auto p=face[i],q=face[(i+1)%4];
                if(contains(start,p)&&contains(start,q))a_edges.push_back(edge(p,q));
                else if(contains(end,p)&&contains(end,q))b_edges.push_back(edge(p,q));
                else cross.push_back(edge(p,q));
            }
            if(a!=2||b!=2)return false;
        }
        auto boundary=[](const Face& f){std::vector<Edge> edges;for(std::size_t i=0;i<corners(f);++i)edges.push_back(edge(f[i],f[(i+1)%corners(f)]));std::sort(edges.begin(),edges.end());return edges;};
        std::sort(a_edges.begin(),a_edges.end());std::sort(b_edges.begin(),b_edges.end());std::sort(cross.begin(),cross.end());
        if(a_edges!=boundary(start)||b_edges!=boundary(end)||cross.size()!=2*arity)return false;
        for(std::size_t i=0;i<cross.size();i+=2)if(cross[i]!=cross[i+1]||(i&&cross[i]==cross[i-1]))return false;
        return true;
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
    return editable(mesh)&&mesh->GetPointS()&&!mesh->GetPointS()->GetCount()&&
        mesh->GetEdgeS()&&!mesh->GetEdgeS()->GetCount()&&mesh->GetPointH()&&!mesh->GetPointH()->GetCount()&&
        mesh->GetPolygonH()&&!mesh->GetPolygonH()->GetCount()&&mesh->GetEdgeH()&&!mesh->GetEdgeH()->GetCount()&&
        mesh->GetPhongBreak()&&!mesh->GetPhongBreak()->GetCount();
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
    Status write_points(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        if(r.count!=2||!valid_arg<std::int32_t>(r.arguments[0])||!valid_arg<native_call::RealBuffer>(r.arguments[1]))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        const auto offset=std::get<std::int32_t>(r.arguments[0]);
        const auto& values=std::get<native_call::RealBuffer>(r.arguments[1]).values;
        const auto live_count=mesh->GetPointCount();
        if(values.empty()||values.size()%3||live_count<0||offset<0||offset>live_count||
           values.size()/3>static_cast<std::size_t>(live_count-offset)||mesh->GetDocument()!=doc||
           !position_editable(mesh))return Status::invalid_arguments;
        for(auto v:values)if(!std::isfinite(v)||std::abs(v)>1e7)return Status::invalid_arguments;
        std::vector<double> expected;
        std::vector<double> topology;
        std::vector<double> tag_values;
        std::size_t budget=mesh_topology::observation_limit;
        if(!geometry(mesh,expected)||!mesh_topology::observe(mesh,topology,budget)||
           !Observation::observe_mesh_tags(mesh,tag_values,budget)||!verify(scope))return Status::invalid_arguments;
        auto prior=std::find_if(edits.begin(),edits.end(),[&](const Edit& e){return e.id==r.receiver;});
        const auto start=2+3*static_cast<std::size_t>(offset);
        std::copy(values.begin(),values.end(),expected.begin()+start);
        std::vector<const BaseTag*> tags;
        for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext())tags.push_back(tag);
        const auto status=native_command::execute_checked(
            []{return true;},[&]{invalidate();poisoned=true;},
            [&]{
                auto* points=mesh->GetPointW();
                if(!points)return false;
                for(std::size_t i=0;i<values.size()/3;++i)
                    points[offset+i]=Vector(values[3*i],values[3*i+1],values[3*i+2]);
                return mesh->Message(MSG_UPDATE);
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
                   !Observation::observe_mesh_tags(mesh,actual_tags,remaining)||actual_tags!=tag_values)return false;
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
    Status resize(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        MeshInput input;
        std::vector<double> before;
        // Require a clean component state for complete topology replacement;
        // callers must not silently discard hidden/selected or tagged data.
        if(!input.parse(r)||mesh->GetDocument()!=doc||!editable(mesh)||!geometry(mesh,before)||!verify(scope)||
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
    Status invoke(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,Result& out,Invalidate invalidate){
        if(poisoned||!GeIsMainThread())return Status::failed;
        const auto* entry=scope.get(r.receiver);
        if(!entry||!entry->object||entry->object->GetType()!=Opolygon)return Status::invalid_receiver;
        if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||!valid_arg<std::int32_t>(r.arguments[1])||
           (!valid_arg<native_call::IndexBuffer>(r.arguments[2])&&!valid_arg<native_call::NullValue>(r.arguments[2]))||
           !valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
        const auto* command=find_command(std::get<TextValue>(r.arguments[0]).value);
        if(!command||command->post==Post::detached_polygon)return Status::invalid_arguments;
        const auto requested_mode=std::get<std::int32_t>(r.arguments[1]);
        const bool group_mode=requested_mode==4;
        if(group_mode&&!command->ngon)return Status::invalid_arguments;
        const auto mode=group_mode?1:requested_mode;
        if(mode<0||mode>3||(mode==0&&!command->all)||(mode==1&&!command->polygon)||
           (mode==2&&!command->point)||(mode==3&&!command->edge))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        std::vector<double> before;
        if(mesh->GetDocument()!=doc||!geometry(mesh,before)||!verify(scope))return Status::invalid_arguments;
        const bool path_selection=command->post==Post::selection_path;
        const bool selection_only=path_selection||command->post==Post::selection_inverse||
            command->post==Post::selection_grow||command->post==Post::selection_shrink||command->post==Post::selection_connected;
        const bool face_edit=command->post==Post::disconnect||command->post==Post::reverse_normals;
        std::vector<std::int32_t> live_indices;
        const auto* explicit_indices=std::get_if<native_call::IndexBuffer>(&r.arguments[2]);
        if(!explicit_indices&&(path_selection||command->post==Post::bridge||
           !current_indices(mesh,requested_mode,live_indices)))return Status::invalid_arguments;
        const auto& indices=explicit_indices?explicit_indices->values:live_indices;
        if((mode==0&&!indices.empty())||(mode!=0&&indices.empty()&&command->post!=Post::selection_inverse)||
           (command->post==Post::weld&&indices.size()<2))return Status::invalid_arguments;
        TaggedTriangulation tag_verifier;
        TaggedGrowth growth;
        const bool exact_tag_triangles=command->post==Post::triangles;
        const bool ngon_triangles=exact_tag_triangles&&mesh->GetNgonCount()!=0;
        if(ngon_triangles&&mode!=0)return Status::invalid_arguments;
        const bool topology_growth=command->post==Post::growth||command->post==Post::point_growth;
        if(selection_only){
            if(!position_editable(mesh)||(path_selection&&(indices.size()!=1||mode!=3)))return Status::invalid_arguments;
        }else if(topology_growth){
            if(!growth.prepare(mesh))return Status::invalid_arguments;
        }else if(exact_tag_triangles){
            if(!static_leaf(mesh))return Status::invalid_arguments;
        }else if(!editable(mesh))return Status::invalid_arguments;
        const auto face_count=mesh->GetPolygonCount();
        if(command->post==Post::ngon_merge){
            const auto* polys=mesh->GetPolygonR();
            if(!polys||face_count<2)return Status::invalid_arguments;
            for(Int32 i=0;i<face_count;++i)if(polys[i].c!=polys[i].d)return Status::invalid_arguments;
            if(!mesh->GetPointH()||mesh->GetPointH()->GetCount()||!mesh->GetPolygonH()||mesh->GetPolygonH()->GetCount()||
               !mesh->GetEdgeH()||mesh->GetEdgeH()->GetCount()||!mesh->GetPhongBreak()||mesh->GetPhongBreak()->GetCount())return Status::invalid_arguments;
        }
        std::vector<std::int32_t> group_faces;
        std::vector<Int32> groups;
        if(group_mode&&!group_selection(mesh,indices,group_faces,groups))return Status::invalid_arguments;
        std::optional<ComponentSelection> selection(std::in_place,mesh,mode);
        if(!selection->prepare(group_mode?group_faces:indices))return Status::invalid_arguments;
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
        BaseContainer options;
        if(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options)||
           !resolved_settings(*command))return Status::invalid_arguments;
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
            if(!mesh_topology::observe(mesh,prior_topology,budget,mode)||!Observation::observe_mesh_tags(mesh,prior_tags,budget))return Status::invalid_arguments;
            for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
                prior_members.push_back(tag);prior_names.push_back(tag->GetName());
            }
        }
        BridgePolicy bridge;
        if(command->post==Post::bridge){
            if(!bridge.prepare(mesh,indices))return Status::invalid_arguments;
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
                if(!selection->apply())return false;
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
                    if(before!=after||!position_editable(mesh)||!mesh_topology::observe(mesh,actual_topology,budget,mode)||
                       !Observation::observe_mesh_tags(mesh,actual_tags,budget)||actual_topology!=prior_topology||actual_tags!=prior_tags)return false;
                    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
                        members.push_back(tag);names.push_back(tag->GetName());
                    }
                    if(mode==3&&!selection.emplace(mesh,mode).prepare(indices))return false;
                    using Check=ComponentSelection::Check;
                    const auto check=command->post==Post::selection_inverse?Check::inverse:
                        command->post==Post::selection_shrink?Check::subset:
                        command->post==Post::selection_connected?Check::connected:Check::superset;
                    if(members!=prior_members||names!=prior_names||!selection->observe(check,&selected_result)||
                       (group_mode&&!project_groups(groups,selected_result)))return false;
                }else if(face_edit){
                    if(!face_edit_state(mesh)||!face_verifier.verify(mesh->GetPolygonR(),mesh->GetPolygonCount(),before,after))
                        return false;
                }else if(command->post==Post::ngon_merge){
                    if(!static_leaf(mesh)||mesh->GetFirstTag()||!ngon_creation(mesh,before,after))return false;
                }else{
                    if(topology_growth){
                        if(!growth.verify(mesh))return false;
                    }else if(exact_tag_triangles){if(!tag_verifier.verify(mesh))return false;}
                    else if(!editable(mesh))return false;
                    if(command->post==Post::bridge){
                        if(!bridge.verify(mesh,before,after))return false;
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
            if(!selection_only)out=true;
            else if(selected_result.size()<=native_call::bulk_limit)
                out=native_call::IndexBuffer{std::move(selected_result)};
            else out=std::array<std::int32_t,1>{static_cast<std::int32_t>(selected_result.size())};
        }
        return status;
    }
};
}
