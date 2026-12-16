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
inline bool convertible_source(BaseObject* source,bool evaluated){
    if(!source||!convertible_tags(source))return false;
    if(primitive_source(source->GetType()))return !source->GetDown();
    if(!evaluated)return false;
    if(source->GetType()==Opolygon)return !source->GetDown();
    // A single static polygon child is a closed dependency graph for
    // this bounded SDS case. Do not clone arbitrary linked generators.
    if(source->GetType()!=Osds)return false;
    auto* child=source->GetDown();
    return child&&child->GetType()==Opolygon&&!child->GetNext()&&!child->GetDown()&&convertible_tags(child);
}
template<class Invalidate>
Status convert(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,
               Result& out,StructureOwner& structure,Invalidate invalidate){
    if(!GeIsMainThread()||structure.pending())return Status::invalid_arguments;
    if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||
       !valid_arg<std::int32_t>(r.arguments[1])||std::get<std::int32_t>(r.arguments[1])!=0||
       !valid_arg<native_call::IndexBuffer>(r.arguments[2])||!std::get<native_call::IndexBuffer>(r.arguments[2]).values.empty()||
       !valid_arg<native_call::RealBuffer>(r.arguments[3]))return Status::invalid_arguments;
    const auto* command=find_command(std::get<TextValue>(r.arguments[0]).value);
    if(!command||command->post!=Post::detached_polygon)return Status::invalid_arguments;
    const bool evaluated=command->id==MCOMMAND_CURRENTSTATETOOBJECT;
    BaseContainer options;
    if(!settings(*command,std::get<native_call::RealBuffer>(r.arguments[3]),options))return Status::invalid_arguments;
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object)return Status::invalid_receiver;
    auto* source=entry->object;
    if(source->GetDocument()!=doc||!convertible_source(source,evaluated))return Status::invalid_arguments;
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
    ModelingCommandData data;
    data.doc=scratch;
    data.op=clone;
    data.bc=&options;
    data.mode=MODELINGCOMMANDMODE::ALL;
    data.flags=MODELINGCOMMANDFLAGS::NONE;
    invalidate();
    if(!SendModelingCommand(command->id,data)||!data.result)return Status::failed;
    // Adopt each unambiguously detached root before checking result shape.
    // Attached or ambiguous nodes remain in the isolated native process;
    // never free a scene-owned pointer or double-free sibling hierarchies.
    std::vector<OwnedResource<BaseObject,release_object>> detached;
    std::unordered_set<BaseObject*> seen_results;
    bool invalid=false;
    const auto count=data.result->GetCount();
    if(count<1||count>256)return Status::failed;
    for(Int32 i=0;i<count;++i){
        auto* item=static_cast<BaseObject*>(data.result->GetIndex(i));
        if(!item||item==source||!seen_results.insert(item).second||item->GetDocument()||item->GetUp()||item->GetNext()||item->GetPred()){
            invalid=true;continue;
        }
        detached.emplace_back(item);
    }
    if(invalid||count!=1||detached.size()!=1)return Status::failed;
    auto owned=std::move(detached.front());
    auto* result=owned.get();
    if(result->GetType()!=Opolygon||result->GetDown()||result->GetFirstCTrack()||result->GetFirstShader())return Status::failed;
    auto* mesh=static_cast<PolygonObject*>(result);
    if(mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return Status::failed;
    std::size_t seen=0;
    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>2||(tag->GetType()!=Tuvw&&tag->GetType()!=Tphong)||tag->GetFirstCTrack()||tag->GetFirstShader())return Status::failed;
    }
    Scope live;
    Observation current;
    if(!live.collect(doc,&scope)||!scope.same_members(live)||!current.collect(doc,live)||!before.equal(current))return Status::failed;
    return structure.adopt_polygon(std::move(owned),out);
}
}
