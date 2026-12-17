#pragma once
#include "omni_merge_attributes.h"
#if __has_include("description/oinstance.h")
#include "description/oinstance.h"
#else
#include "c4d_objects/description/oinstance.h"
#endif
#if __has_include("description/osplinedeformer.h")
#include "description/osplinedeformer.h"
#else
#include "c4d_objects/description/osplinedeformer.h"
#endif
#if __has_include("description/oremesh.h")
#include "description/oremesh.h"
#else
#include "c4d_objects/description/oremesh.h"
#endif
namespace omni::external::modeling {
inline bool spline_primitive(Int32 type){
#define OMNI_IS_SPLINE(id) if(type==id)return true;
    OMNI_SPLINE_PRIMITIVES(OMNI_IS_SPLINE)
#undef OMNI_IS_SPLINE
    return false;
}
// Make Editable may consume its input. Current State to Object may build
// caches and return native polygon clones. Both run on a self-contained
// clone in a temporary document, never on the live source.
inline bool primitive_source(Int32 type){
    switch(type){
        case Ocube:case Osphere:case Ocone:case Ocylinder:case Oplane:
        case Otorus:case Odisc:case Otube:case Opyramid:case Ocapsule:
        case Oplatonic:case Ooiltank:case Osinglepoly:return true;
        default:return false;
    }
}
inline bool convertible_tags(BaseObject* source,bool animation=false){
    std::size_t seen=0;
    for(auto* tag=source->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>16||(tag->GetType()!=Tphong&&!(source->GetType()==Opolygon&&(tag->GetType()==Tuvw||tag->GetType()==Tnormal||tag->GetType()==Tvertexmap)))||
           tag->GetFirstCTrack()||tag->GetFirstShader())return false;
    }
    return (animation||!source->GetFirstCTrack())&&!source->GetFirstShader();
}
inline bool join_source(BaseObject* source,Int32& points,Int32& faces){
    points=0;faces=0;
    if(!source||source->GetType()!=Onull||source->GetFirstTag()||source->GetFirstCTrack()||source->GetFirstShader())return false;
    std::size_t count=0;
    for(auto* child=source->GetDown();child;child=child->GetNext()){
        if(++count>16||child->GetType()!=Opolygon||!convertible_tags(child)||child->GetDown())return false;
        auto* mesh=static_cast<PolygonObject*>(child);
        const auto p=mesh->GetPointCount();
        const auto f=mesh->GetPolygonCount();
        if(mesh->GetNgonCount()||p<3||f<1||!mesh_topology::fits(p,f)||!mesh_topology::fits(points+p,faces+f))return false;
        points+=p;faces+=f;
    }
    return count>=2;
}
// Verify Split against the selected source faces by their actual ordered
// corner positions, independent of native point numbering and face order.
// Cyclic start-corner changes are allowed, reversed winding is not.
using FaceCoordinates=std::array<double,13>;
inline bool split_faces(const PolygonObject* mesh,const std::vector<std::int32_t>& indices,std::vector<FaceCoordinates>& out){
    if(!mesh||mesh->GetNgonCount()||mesh->GetPointCount()<3||
       mesh->GetPolygonCount()<1||!mesh_topology::fits(mesh->GetPointCount(),mesh->GetPolygonCount())||indices.empty()||
       indices.size()>static_cast<std::size_t>(mesh->GetPolygonCount()))return false;
    const auto* points=mesh->GetPointR();
    const auto* faces=mesh->GetPolygonR();
    if(!points||!faces)return false;
    for(auto index:indices){
        if(index<0||index>=mesh->GetPolygonCount())return false;
        const auto& face=faces[index];
        const Int32 corners[]={face.a,face.b,face.c,face.d};
        const Int32 count=face.c==face.d?3:4;
        for(Int32 k=0;k<count;++k)if(corners[k]<0||corners[k]>=mesh->GetPointCount())return false;
        FaceCoordinates canonical{};
        for(Int32 start=0;start<count;++start){
            FaceCoordinates candidate{};
            candidate[0]=count;
            for(Int32 k=0;k<count;++k){
                const auto& p=points[corners[(start+k)%count]];
                if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z))return false;
                const auto offset=1+3*static_cast<std::size_t>(k);
                candidate[offset]=p.x;candidate[offset+1]=p.y;candidate[offset+2]=p.z;
            }
            if(start==0||candidate<canonical)canonical=candidate;
        }
        out.push_back(canonical);
    }
    std::sort(out.begin(),out.end());
    return true;
}
// Reviewed static deformer families share the same native dependency traversal.
// Arbitrary unreviewed plugins and solver state remain outside admission.
inline bool deformer(BaseObject* node){
    if(!node||node->GetDown()||node->GetFirstTag()||node->GetFirstShader())return false;
    switch(node->GetType()){
        case Obend:case Obulge:case Oshear:case Otaper:case Otwist:
        case Ospherify:case Owrap:case Omelt:return true;
        default:return false;
    }
}
// Follow native dependency links by logical document identity. A document
// clone retains the real dependency context and native alias translation;
// never replace a linked generator with home-grown evaluation.
class ClosedSource {
    struct Link {std::uint32_t source;Int32 parameter;std::uint32_t target;};
    BaseDocument* doc;
    const Scope& scope;
    std::vector<Link> links;
    std::map<std::uint32_t,native_call::FlaggedLinks> guides;
    bool animated=false;
    static bool read_guides(BaseObject* node,const Scope& members,BaseDocument* owner,native_call::FlaggedLinks& result){
        GeData data;
        DescID id;id.PushId(DescLevel(ID_REMESH_GUIDE_SPLINES));
        return node->GetParameter(id,data,DESCFLAGS_GET::NONE)&&ParameterOwner::empty_link_data(data)&&
               ParameterOwner::copy_links(data,members,owner,result);
    }
    std::vector<const BaseObject*> active;
    std::vector<const BaseObject*> complete;
    static const BaseList2D* parameter_link(BaseObject* node,Int32 parameter,BaseDocument* owner){
        GeData data;
        DescID id;id.PushId(DescLevel(parameter));
        if(!node->GetParameter(id,data,DESCFLAGS_GET::NONE)||data.GetType()!=DA_ALIASLINK)return nullptr;
        return data.GetLink(owner);
    }
    static bool ordinary_instance(BaseObject* node){
        GeData data;
        DescID id;id.PushId(DescLevel(INSTANCEOBJECT_RENDERINSTANCE_MODE));
        return node->GetParameter(id,data,DESCFLAGS_GET::NONE)&&data.GetType()==DA_LONG&&
            data.GetInt32()==INSTANCEOBJECT_RENDERINSTANCE_MODE_NONE;
    }
    bool follow(BaseObject* node,Int32 parameter,unsigned depth,bool spline){
        const auto owner=scope.identity(node);
        const auto target=scope.identity(parameter_link(node,parameter,doc));
        const auto* entry=scope.get(target);
        if(!owner||!entry||!entry->object||(spline&&entry->object->GetType()!=Ospline))return false;
        links.push_back({owner,parameter,target});
        return visit(entry->object,depth+1);
    }
    bool children(BaseObject* node,unsigned depth,bool deformers_only,std::size_t& count){
        BaseObject* previous=nullptr;
        for(auto* child=node->GetDown();child;child=child->GetNext()){
            if(child->GetUp()!=node||child->GetPred()!=previous)return false;
            if(deformers_only&&!deformer(child)&&child->GetType()!=Osplinedeformer)return false;
            if(!visit(child,depth+1))return false;
            previous=child;++count;
        }
        return true;
    }
    bool visit(BaseObject* node,unsigned depth){
        if(!node||depth>64||node->GetDocument()!=doc||!scope.identity(node)||
           std::find(active.begin(),active.end(),node)!=active.end())return false;
        if(std::find(complete.begin(),complete.end(),node)!=complete.end())return true;
        const bool modifier=deformer(node)||node->GetType()==Osplinedeformer;
        if(!convertible_tags(node,modifier))return false;
        if(modifier){
            std::size_t budget=4096;
            for(auto* track=node->GetFirstCTrack();track;track=track->GetNext()){
                const auto id=track->GetDescriptionID();
                curve_observation::Track observed;
                if(id.GetDepth()!=1||id[0].dtype!=DTYPE_REAL||track->GetTrackCategory()!=CTRACK_CATEGORY_VALUE||
                   !curve_observation::collect(track,observed,budget)||observed.keys.empty())return false;
                animated=true;
            }
        }
        active.push_back(node);
        struct Pop{std::vector<const BaseObject*>& stack;~Pop(){stack.pop_back();}} pop{active};
        const auto type=node->GetType();
        std::size_t count=0;
        bool valid=false;
        if(deformer(node))valid=true;
        else if(type==Osplinedeformer){
            valid=!node->GetDown()&&!node->GetFirstTag()&&
                follow(node,SPLINEDEFORMEROBJECT_ORIGINAL_SPLINE,depth,true)&&
                follow(node,SPLINEDEFORMEROBJECT_MODIFY_SPLINE,depth,true);
        }else if(type==Oinstance){
            valid=!node->GetDown()&&!node->GetFirstTag()&&ordinary_instance(node)&&
                follow(node,INSTANCEOBJECT_LINK,depth,false);
        }else if(spline_primitive(type)){
            valid=node->GetUp()&&!node->GetDown()&&!node->GetFirstTag()&&
                (node->GetUp()->GetType()==Oextrude||node->GetUp()->GetType()==Olathe||
                 node->GetUp()->GetType()==Osweep||node->GetUp()->GetType()==Oloft);
        }else if(type==Ospline){
            valid=!node->GetDown()&&!node->GetFirstTag()&&static_cast<SplineObject*>(node)->GetPointCount()>1;
        }else if(primitive_source(type)||type==Opolygon){
            if(type==Opolygon){
                const auto* mesh=static_cast<PolygonObject*>(node);
                if(mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return false;
            }
            valid=children(node,depth,true,count);
        }else if(type==Oremesh){
            auto& items=guides[scope.identity(node)];
            if(!read_guides(node,scope,doc,items))return false;
            for(std::size_t i=0;i<items.count;++i){
                const auto* item=scope.get(items.ids[i]);
                if(!item||!item->object||item->object->GetType()!=Ospline||!visit(item->object,depth+1))return false;
            }
            valid=children(node,depth,false,count)&&count==1;
        }else if(type==Oloft||type==Olathe||type==Osweep||type==Oextrude){
            for(auto* child=node->GetDown();child;child=child->GetNext())if(child->GetType()!=Ospline&&!spline_primitive(child->GetType()))return false;
            valid=children(node,depth,false,count)&&
                (type==Oloft?count>=2:type==Osweep?(count==2||count==3):count==1);
        }else if(type==Osds||type==Oboole||type==Obooleangenerator||type==Onull||
                 type==Osymmetry||type==Osymmetrygenerator||type==Oarray){
            valid=children(node,depth,false,count)&&
                (type==Onull?count>=1:type==Obooleangenerator?count>=2:type==Oboole?count==2:count==1);
        }
        if(valid)complete.push_back(node);
        return valid;
    }
public:
    ClosedSource(BaseDocument* owner,const Scope& members):doc(owner),scope(members){}
    bool accepts(BaseObject* source){return source&&!spline_primitive(source->GetType())&&source->GetType()!=Ospline&&
        source->GetType()!=Osplinedeformer&&!deformer(source)&&visit(source,0);}
    bool linked()const{return !links.empty()||!guides.empty()||animated;}
    bool needs_animation()const{return animated;}
    bool verify(BaseDocument* owner,const Scope& members)const{
        for(const auto& pair:guides){
            const auto* entry=members.get(pair.first);
            native_call::FlaggedLinks actual;
            if(!entry||!entry->object||!read_guides(entry->object,members,owner,actual)||
               !native_call::same_links(pair.second,actual))return false;
        }
        for(const auto& link:links){
            const auto* entry=members.get(link.source);
            if(!entry||!entry->object||entry->object->GetDocument()!=owner||
               members.identity(parameter_link(entry->object,link.parameter,owner))!=link.target)return false;
            if(entry->object->GetType()==Oinstance&&!ordinary_instance(entry->object))return false;
        }
        return true;
    }
};
template<class Invalidate>
Status convert(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,
               Result& out,StructureOwner& structure,Invalidate invalidate){
    if(!GeIsMainThread()||structure.pending())return Status::invalid_arguments;
    if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||
       !valid_arg<std::int32_t>(r.arguments[1])||
       (!valid_arg<native_call::IndexBuffer>(r.arguments[2])&&!valid_arg<native_call::NullValue>(r.arguments[2]))||
       !valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
    const auto* command=find_command(std::get<TextValue>(r.arguments[0]).value);
    if(!command||command->post!=Post::detached_polygon)return Status::invalid_arguments;
    const bool evaluated=command->id==MCOMMAND_CURRENTSTATETOOBJECT;
    const bool split=command->id==MCOMMAND_SPLIT;
    const auto mode=std::get<std::int32_t>(r.arguments[1]);
    const auto* explicit_indices=std::get_if<native_call::IndexBuffer>(&r.arguments[2]);
    std::vector<std::int32_t> selected;
    const auto& indices=explicit_indices?explicit_indices->values:selected;
    if(split?mode!=1:(mode!=0||!explicit_indices||!indices.empty()))return Status::invalid_arguments;
    BaseContainer options;
    if(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options)||
       !resolved_settings(*command))return Status::invalid_arguments;
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object)return Status::invalid_receiver;
    auto* source=entry->object;
    const bool join=command->id==MCOMMAND_JOIN;
    Int32 joined_points=0;
    Int32 joined_faces=0;
    if(source->GetDocument()!=doc)return Status::invalid_arguments;
    ClosedSource dependency(doc,scope);
    MergeAttributes attributes;
    std::vector<FaceCoordinates> selected_faces;
    if(split){
        if(source->GetType()!=Opolygon||!position_editable(static_cast<PolygonObject*>(source)))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(source);
        if(!explicit_indices&&!current_indices(mesh,1,selected))return Status::invalid_arguments;
        ComponentSelection selection(mesh,1);
        if(!selection.prepare(indices)||!split_faces(mesh,indices,selected_faces)||!attributes.append(mesh,Matrix(),&indices))return Status::invalid_arguments;
    }else if(!(join?join_source(source,joined_points,joined_faces):
        evaluated?dependency.accepts(source):(convertible_tags(source)&&primitive_source(source->GetType())&&!source->GetDown())))return Status::invalid_arguments;
    if(join)for(auto* child=source->GetDown();child;child=child->GetNext())
        if(!attributes.append(static_cast<PolygonObject*>(child),source->GetMl()*child->GetMl()))return Status::invalid_arguments;
    Observation before;
    if(!before.collect(doc,scope))return Status::invalid_arguments;
    struct Scratch {BaseDocument* doc=nullptr;~Scratch(){if(doc)BaseDocument::Free(doc);}} owned_scratch;
    BaseObject* clone=nullptr;
    if(evaluated&&dependency.linked()){
        owned_scratch.doc=static_cast<BaseDocument*>(doc->GetClone(COPYFLAGS::NONE,nullptr));
        if(owned_scratch.doc==doc){owned_scratch.doc=nullptr;return Status::failed;}
        if(!owned_scratch.doc)return Status::failed;
        Scope copied_scope;Observation copied_state;
        if(!copied_scope.collect(owned_scratch.doc)||!copied_scope.align(scope)||
           !copied_state.collect(owned_scratch.doc,copied_scope)||!before.equal(copied_state)||
           !dependency.verify(owned_scratch.doc,copied_scope))return Status::failed;
        const auto* copied_entry=copied_scope.get(r.receiver);
        if(!copied_entry||!copied_entry->object)return Status::failed;
        clone=copied_entry->object;
    }else{
        owned_scratch.doc=BaseDocument::Alloc();
        if(!owned_scratch.doc)return Status::failed;
        owned_scratch.doc->SetFps(doc->GetFps());
        owned_scratch.doc->SetTime(doc->GetTime());
        clone=static_cast<BaseObject*>(source->GetClone(COPYFLAGS::NONE,nullptr));
        if(!clone)return Status::failed;
        owned_scratch.doc->InsertObject(clone,nullptr,nullptr);
    }
    auto* scratch=owned_scratch.doc;
    if(!clone||clone==source||clone->GetDocument()!=scratch)return Status::failed;
    if(dependency.needs_animation()){
        // Evaluate value curves only on the isolated clone at authored time.
        if(scratch->GetTime()!=doc->GetTime()||!scratch->ExecutePasses(nullptr,true,false,true,BUILDFLAGS::NONE))return Status::failed;
        Scope live;
        if(!live.collect(scratch)||!live.align(scope)||!dependency.verify(scratch,live)||
           live.identity(clone)!=r.receiver)return Status::failed;
    }
    if(split){
        ComponentSelection selection(static_cast<PolygonObject*>(clone),1);
        if(!selection.prepare(indices)||!selection.apply())return Status::failed;
    }
    ModelingCommandData data;
    data.doc=scratch;
    data.op=clone;
    data.bc=&options;
    data.mode=split?MODELINGCOMMANDMODE::POLYGONSELECTION:MODELINGCOMMANDMODE::ALL;
    data.flags=MODELINGCOMMANDFLAGS::NONE;
    invalidate();
    if(!SendModelingCommand(command->id,data)||!data.result)return Status::failed;
    // Adopt each unambiguously detached root before checking result shape.
    // Attached or ambiguous nodes remain in the isolated native process;
    // never free a scene-owned pointer or double-free sibling hierarchies.
    std::vector<OwnedResource<BaseObject,release_object>> detached;
    std::vector<BaseObject*> seen_results;
    bool invalid=false;
    const auto count=data.result->GetCount();
    if(count<1||count>256)return Status::failed;
    for(Int32 i=0;i<count;++i){
        auto* item=static_cast<BaseObject*>(data.result->GetIndex(i));
        if(!item||item==source||std::find(seen_results.begin(),seen_results.end(),item)!=seen_results.end()||item->GetDocument()||item->GetUp()||item->GetNext()||item->GetPred()){
            invalid=true;continue;
        }
        seen_results.push_back(item);
        detached.emplace_back(item);
    }
    if(invalid||detached.size()!=static_cast<std::size_t>(count))return Status::failed;
    if(!evaluated&&count!=1)return Status::failed;
    // A single SDK hierarchy is retained as-is. Multiple independent SDK
    // roots are grouped under one native null to use the existing transfer
    // and free contract; the ordered root transforms are not rewritten.
    if(count>1){
        OwnedResource<BaseObject,release_object> group(BaseObject::Alloc(Onull));
        if(!group)return Status::failed;
        BaseObject* previous=nullptr;
        for(auto& item:detached){
            auto* child=item.release();
            if(previous)child->InsertAfter(previous);
            else child->InsertUnder(group.get());
            if(child->GetUp()!=group.get()||child->GetPred()!=previous)return Status::failed;
            previous=child;
        }
        detached.clear();detached.push_back(std::move(group));
    }
    auto owned=std::move(detached.front());
    auto* result=owned.get();
    if(!evaluated&&(result->GetType()!=Opolygon||result->GetDown()))return Status::failed;
    auto* mesh=result->GetType()==Opolygon?static_cast<PolygonObject*>(result):nullptr;
    if(mesh&&(mesh->GetPointCount()<3||mesh->GetPolygonCount()<1))return Status::failed;
    if(join&&(mesh->GetPointCount()!=joined_points||mesh->GetPolygonCount()!=joined_faces||mesh->GetNgonCount()))return Status::failed;
    if(join){
        // Compare every corner in the scratch parent's space. GetMl is valid
        // for detached results too, unlike GetMg which needs a document.
        Surface expected,actual;
        auto append=[](PolygonObject* object,const Matrix& transform,Surface& combined){
            std::vector<double> data;
            Surface part;
            if(!geometry(object,data)||!part.read(data))return false;
            auto apply=[&](Surface::Point p){return copied(transform*Vector(p[0],p[1],p[2]));};
            for(const auto& p:part.points)combined.points.push_back(apply(p));
            for(auto face:part.faces){
                for(auto& p:face)p=apply(p);
                combined.faces.push_back(Surface::canonical(face,face[2]==face[3]?3:4));
            }
            return true;
        };
        for(auto* child=source->GetDown();child;child=child->GetNext())
            if(!append(static_cast<PolygonObject*>(child),source->GetMl()*child->GetMl(),expected))return Status::failed;
        if(!append(mesh,mesh->GetMl(),actual))return Status::failed;
        expected.sort();actual.sort();
        if(!expected.exact(actual))return Status::failed;
    }
    if(split){
        if(static_cast<std::size_t>(mesh->GetPolygonCount())!=indices.size())return Status::failed;
        std::vector<std::int32_t> all;
        for(Int32 i=0;i<mesh->GetPolygonCount();++i)all.push_back(i);
        std::vector<FaceCoordinates> actual;
        if(!split_faces(mesh,all,actual)||actual!=selected_faces)return Status::failed;
    }
    if((join||split)&&!attributes.matches(mesh,join?mesh->GetMl():Matrix()))return Status::failed;
    DetachedGeometry output;
    if(!output.capture(result))return Status::failed;
    Scope live;
    Observation current;
    if(!live.collect(doc,&scope)||!scope.same_members(live)||!current.collect(doc,live)||!before.equal(current)||!dependency.verify(doc,live))return Status::failed;
    return structure.adopt_geometry(std::move(owned),out);
}
}
