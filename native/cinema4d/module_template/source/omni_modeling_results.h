#pragma once
namespace omni::external::modeling {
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
inline bool convertible_tags(BaseObject* source){
    std::size_t seen=0;
    for(auto* tag=source->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>2||(tag->GetType()!=Tphong&&!(source->GetType()==Opolygon&&tag->GetType()==Tuvw))||
           tag->GetFirstCTrack()||tag->GetFirstShader())return false;
    }
    return !source->GetFirstCTrack()&&!source->GetFirstShader();
}
inline bool join_source(BaseObject* source,Int32& points,Int32& faces){
    points=0;faces=0;
    if(!source||source->GetType()!=Onull||source->GetFirstTag()||source->GetFirstCTrack()||source->GetFirstShader())return false;
    std::size_t count=0;
    for(auto* child=source->GetDown();child;child=child->GetNext()){
        if(++count>16||child->GetType()!=Opolygon||child->GetFirstTag()||child->GetFirstCTrack()||child->GetFirstShader()||child->GetDown())return false;
        auto* mesh=static_cast<PolygonObject*>(child);
        const auto p=mesh->GetPointCount();
        const auto f=mesh->GetPolygonCount();
        if(mesh->GetNgonCount()||p<3||f<1||p>4096-points||f>4096-faces)return false;
        points+=p;faces+=f;
    }
    return count>=2;
}
// Verify Split against the selected source faces by their actual ordered
// corner positions, independent of native point numbering and face order.
// Cyclic start-corner changes are allowed, reversed winding is not.
using FaceCoordinates=std::array<double,13>;
inline bool split_faces(const PolygonObject* mesh,const std::vector<std::int32_t>& indices,std::vector<FaceCoordinates>& out){
    if(!mesh||mesh->GetNgonCount()||mesh->GetPointCount()<3||mesh->GetPointCount()>4096||
       mesh->GetPolygonCount()<1||mesh->GetPolygonCount()>4096||indices.empty()||indices.size()>4096)return false;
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
// Only documented, self-contained static geometry families. Never clone
// arbitrary link-dependent generators or solver state into a scratch document.
// The same recursive policy is used for primitive, SDS and Boolean operands.
inline bool static_deformer(BaseObject* node){
    if(!node||node->GetDown()||node->GetFirstTag()||node->GetFirstCTrack()||node->GetFirstShader())return false;
    switch(node->GetType()){
        case Obend:case Obulge:case Oshear:case Otaper:case Otwist:return true;
        default:return false;
    }
}
class ClosedSource {
    std::vector<const BaseObject*> seen;
    std::size_t polygon_points=0;
    std::size_t polygon_faces=0;
    bool enter(BaseObject* node,unsigned depth){
        if(!node||depth>=8||seen.size()>=32||std::find(seen.begin(),seen.end(),node)!=seen.end())return false;
        seen.push_back(node);return true;
    }
    bool deformers(BaseObject* node,unsigned depth){
        std::size_t count=0;
        BaseObject* prev=nullptr;
        for(auto* child=node->GetDown();child;child=child->GetNext()){
            if(++count>8||child->GetUp()!=node||child->GetPred()!=prev||
               !enter(child,depth+1)||!static_deformer(child))return false;
            prev=child;
        }
        return true;
    }
    bool geometry(BaseObject* node,unsigned depth){
        if(!enter(node,depth)||!convertible_tags(node))return false;
        const auto type=node->GetType();
        if(primitive_source(type)||type==Opolygon){
            if(type==Opolygon){
                auto* mesh=static_cast<PolygonObject*>(node);
                const auto points=mesh->GetPointCount();
                const auto faces=mesh->GetPolygonCount();
                if(points<3||faces<1||points>65536||faces>65536)return false;
                polygon_points+=static_cast<std::size_t>(points);
                polygon_faces+=static_cast<std::size_t>(faces);
                if(polygon_points>65536||polygon_faces>65536)return false;
            }
            return deformers(node,depth);
        }
        if((type!=Osds&&type!=Oboole&&type!=Obooleangenerator&&type!=Onull)||node->GetFirstTag())return false;
        std::size_t count=0;
        BaseObject* prev=nullptr;
        for(auto* child=node->GetDown();child;child=child->GetNext()){
            if(++count>16||child->GetUp()!=node||child->GetPred()!=prev||!geometry(child,depth+1))return false;
            prev=child;
        }
        if(type==Osds)return count==1;
        if(type==Oboole||type==Obooleangenerator)return count==2;
        return count>=1;
    }
public:
    bool accepts(BaseObject* source){return geometry(source,0);}
};
inline bool convertible_source(BaseObject* source,bool evaluated){
    if(!source||!convertible_tags(source))return false;
    if(!evaluated)return primitive_source(source->GetType())&&!source->GetDown();
    ClosedSource dependency;
    return dependency.accepts(source);
}
template<class Invalidate>
Status convert(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,
               Result& out,StructureOwner& structure,Invalidate invalidate){
    if(!GeIsMainThread()||structure.pending())return Status::invalid_arguments;
    if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||
       !valid_arg<std::int32_t>(r.arguments[1])||
       !valid_arg<native_call::IndexBuffer>(r.arguments[2])||
       !valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
    const auto* command=find_command(std::get<TextValue>(r.arguments[0]).value);
    if(!command||command->post!=Post::detached_polygon)return Status::invalid_arguments;
    const bool evaluated=command->id==MCOMMAND_CURRENTSTATETOOBJECT;
    const bool split=command->id==MCOMMAND_SPLIT;
    const auto mode=std::get<std::int32_t>(r.arguments[1]);
    const auto& indices=std::get<native_call::IndexBuffer>(r.arguments[2]).values;
    if(split?(mode!=1||indices.empty()):(mode!=0||!indices.empty()))return Status::invalid_arguments;
    BaseContainer options;
    if(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options))return Status::invalid_arguments;
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object)return Status::invalid_receiver;
    auto* source=entry->object;
    const bool join=command->id==MCOMMAND_JOIN;
    Int32 joined_points=0;
    Int32 joined_faces=0;
    if(source->GetDocument()!=doc)return Status::invalid_arguments;
    std::vector<FaceCoordinates> selected_faces;
    if(split){
        if(source->GetType()!=Opolygon||!editable(static_cast<PolygonObject*>(source)))return Status::invalid_arguments;
        auto* mesh=static_cast<PolygonObject*>(source);
        ComponentSelection selection(mesh,1);
        if(!selection.prepare(indices)||!split_faces(mesh,indices,selected_faces))return Status::invalid_arguments;
    }else if(!(join?join_source(source,joined_points,joined_faces):convertible_source(source,evaluated)))return Status::invalid_arguments;
    Observation before;
    if(!before.collect(doc,scope))return Status::invalid_arguments;
    AutoAlloc<BaseDocument> scratch;
    if(!scratch)return Status::failed;
    scratch->SetFps(doc->GetFps());
    scratch->SetTime(doc->GetTime());
    auto* clone=static_cast<BaseObject*>(source->GetClone(COPYFLAGS::NONE,nullptr));
    if(!clone)return Status::failed;
    scratch->InsertObject(clone,nullptr,nullptr);
    if(clone->GetDocument()!=scratch)return Status::failed;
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
    if(split){
        if(static_cast<std::size_t>(mesh->GetPolygonCount())!=indices.size())return Status::failed;
        std::vector<std::int32_t> all;
        for(Int32 i=0;i<mesh->GetPolygonCount();++i)all.push_back(i);
        std::vector<FaceCoordinates> actual;
        if(!split_faces(mesh,all,actual)||actual!=selected_faces)return Status::failed;
    }
    DetachedGeometry output;
    if(!output.capture(result))return Status::failed;
    Scope live;
    Observation current;
    if(!live.collect(doc,&scope)||!scope.same_members(live)||!current.collect(doc,live)||!before.equal(current))return Status::failed;
    return structure.adopt_geometry(std::move(owned),out);
}
}
