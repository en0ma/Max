#pragma once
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
#include "omni_generated_modeling.h"
#include "omni_modeling_selection.h"
namespace omni::external::modeling {
inline const Command* find_command(std::string_view symbol){
    for(const auto& item:commands)if(item.name==symbol)return &item;
    return nullptr;
}
inline bool settings(const Command& command,const native_call::RealBuffer& values,BaseContainer& out){
    if(values.values.size()!=command.count)return false;
    for(std::size_t i=0;i<command.count;++i){
        const auto& setting=command.settings[i];
        const auto v=values.values[i];
        if(!std::isfinite(v)||v<setting.lo||v>setting.hi)return false;
        if(setting.kind==SettingKind::boolean){
            if(v!=0&&v!=1)return false;
            out.SetBool(setting.id,v==1);
        }else if(setting.kind==SettingKind::integer){
            if(std::floor(v)!=v)return false;
            out.SetInt32(setting.id,static_cast<Int32>(v));
        }else out.SetFloat(setting.id,v);
    }
    return true;
}
inline bool geometry(PolygonObject* mesh,std::vector<double>& out){
    if(!mesh||mesh->GetNgonCount()!=0||mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return false;
    std::size_t budget=262144;
    return Observation::observe_mesh(mesh,out,budget);
}
inline bool editable(PolygonObject* mesh){
    return mesh&&!mesh->GetFirstTag()&&!mesh->GetFirstCTrack()&&!mesh->GetFirstShader()&&!mesh->GetDown();
}
inline bool postcondition(const Command& command,PolygonObject* mesh,
    const std::vector<double>& before,const std::vector<double>& after,Int32 split_quads,Int32 previous_triangles){
    if(before.size()<2||after.size()<2)return false;
    if(command.post==Post::selection_inverse){
        if(before.size()!=after.size())return false;
        for(std::size_t i=0;i<before.size();++i)if(!near(before[i],after[i]))return false;
        return true;
    }
    if(command.post==Post::shrink)return after[0]<=before[0]&&after[1]<=before[1]&&(after[0]<before[0]||after[1]<before[1]);
    if(command.post==Post::growth)return after[0]>before[0]&&after[1]>before[1];
    if(command.post==Post::non_growth)return after[0]<=before[0]&&after[1]<=before[1];
    if(after[0]!=before[0]||after[1]!=before[1]+split_quads)return false;
    // Triangulation must preserve the exact input point positions and turn
    // every selected quad into two triangles, without losing existing faces.
    const auto point_tokens=2+3*static_cast<std::size_t>(before[0]);
    for(std::size_t i=2;i<point_tokens;++i)if(!near(before[i],after[i]))return false;
    const auto* polys=mesh->GetPolygonR();
    Int32 triangles=0;
    for(Int32 i=0;i<mesh->GetPolygonCount();++i)if(polys[i].c==polys[i].d)++triangles;
    return triangles==previous_triangles+2*split_quads;
}
class Owner {
    struct Edit {std::uint32_t id;std::vector<double> mesh;std::vector<double> topology;};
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
            std::size_t budget=262144;
            if(!mesh_topology::observe(static_cast<PolygonObject*>(entry->object),topology,budget)||topology!=edit.topology)return false;
        }
        return true;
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
        if(prior==edits.end()&&edits.size()>=64)return Status::invalid_arguments;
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
                std::size_t budget=262144;
                if(!mesh_topology::observe(mesh,topology,budget))return false;
                if(prior==edits.end())edits.push_back({r.receiver,std::move(after),std::move(topology)});
                else {prior->mesh=std::move(after);prior->topology=std::move(topology);}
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
           !valid_arg<native_call::IndexBuffer>(r.arguments[2])||!valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
        const auto* command=find_command(std::get<TextValue>(r.arguments[0]).value);
        if(!command||command->post==Post::detached_polygon)return Status::invalid_arguments;
        const auto mode=std::get<std::int32_t>(r.arguments[1]);
        const auto& indices=std::get<native_call::IndexBuffer>(r.arguments[2]).values;
        if(mode<0||mode>3||(mode==0&&(!command->all||!indices.empty()))||
           (mode==1&&!command->polygon)||(mode==2&&!command->point)||(mode==3&&!command->edge)||
           (mode!=0&&indices.empty()&&command->post!=Post::selection_inverse))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(entry->object);
        if(mesh->GetDocument()!=doc||mesh->GetPointCount()>4096||mesh->GetPolygonCount()>4096)return Status::invalid_arguments;
        std::vector<double> before;
        if(!editable(mesh)||!geometry(mesh,before)||!verify(scope))return Status::invalid_arguments;
        const auto face_count=mesh->GetPolygonCount();
        ComponentSelection selection(mesh,mode);
        if(!selection.prepare(indices)||(command->post==Post::selection_inverse&&!selection.can_return_inverse()))return Status::invalid_arguments;
        Int32 split_quads=0;
        Int32 previous_triangles=0;
        if(command->post==Post::triangles){
            const auto* polys=mesh->GetPolygonR();
            for(Int32 i=0;i<face_count;++i){
                if(polys[i].c==polys[i].d)++previous_triangles;
                else if(mode==0||selection.selected(i))++split_quads;
            }
        }
        BaseContainer options;
        if(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options))return Status::invalid_arguments;
        auto prior=std::find_if(edits.begin(),edits.end(),[&](const Edit& e){return e.id==r.receiver;});
        if(prior==edits.end()&&edits.size()>=64)return Status::invalid_arguments;
        ModelingCommandData data;
        data.doc=doc;
        data.op=mesh;
        data.bc=&options;
        data.mode=mode==0?MODELINGCOMMANDMODE::ALL:mode==1?MODELINGCOMMANDMODE::POLYGONSELECTION:
            mode==2?MODELINGCOMMANDMODE::POINTSELECTION:MODELINGCOMMANDMODE::EDGESELECTION;
        data.flags=MODELINGCOMMANDFLAGS::NONE;
        native_call::IndexBuffer selected_result;
        const auto status=native_command::execute_checked(
            []{return true;},
            [&]{invalidate();poisoned=true;},
            [&]{
                if(!selection.apply())return false;
                return SendModelingCommand(command->id,data);
            },
            [&]{
                Scope live;
                if(!live.collect(doc,&scope)||!scope.same_members(live))return false;
                const auto* current=live.get(r.receiver);
                if(!current||current->object!=mesh)return false;
                if(data.result&&data.result->GetCount()!=0)return false;
                std::vector<double> after;
                if(!editable(mesh)||!geometry(mesh,after)||!postcondition(*command,mesh,before,after,split_quads,previous_triangles))return false;
                if(command->post==Post::selection_inverse&&!selection.observe(true,&selected_result))return false;
                std::vector<double> topology;
                std::size_t budget=262144;
                if(!mesh_topology::observe(mesh,topology,budget))return false;
                if(prior==edits.end())edits.push_back({r.receiver,std::move(after),std::move(topology)});
                else {prior->mesh=std::move(after);prior->topology=std::move(topology);}
                poisoned=false;
                if(!verify(live)){poisoned=true;return false;}
                return true;
            });
        if(status==Status::ok){
            if(command->post==Post::selection_inverse)out=std::move(selected_result);
            else out=true;
        }
        return status;
    }
};
}
