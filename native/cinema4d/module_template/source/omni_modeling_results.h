#pragma once
namespace omni::external::modeling {
// Make Editable consumes its input in some SDK versions. Run on a clone in a
// temporary document and lease the actual native result; never consume the
// live source or dereference the old clone after the command.
template<class Invalidate>
Status convert(BaseDocument* doc,const Scope& scope,const typed_wire::Request& r,
               Result& out,StructureOwner& structure,Invalidate invalidate){
    if(!GeIsMainThread()||structure.pending())return Status::invalid_arguments;
    if(r.count!=4||!valid_arg<TextValue>(r.arguments[0])||
       std::get<TextValue>(r.arguments[0]).value!="MCOMMAND_MAKEEDITABLE"||
       !valid_arg<std::int32_t>(r.arguments[1])||std::get<std::int32_t>(r.arguments[1])!=0||
       !valid_arg<native_call::IndexBuffer>(r.arguments[2])||!std::get<native_call::IndexBuffer>(r.arguments[2]).values.empty()||
       !valid_arg<native_call::RealBuffer>(r.arguments[3])||!std::get<native_call::RealBuffer>(r.arguments[3]).values.empty())return Status::invalid_arguments;
    const auto* entry=scope.get(r.receiver);
    if(!entry||!entry->object)return Status::invalid_receiver;
    auto* source=entry->object;
    // Start with a known self-contained public primitive family. General
    // generators need dependency cloning and result-hierarchy ownership.
    if(source->GetType()!=Ocube||source->GetDocument()!=doc||source->GetDown()||
       source->GetFirstShader()||source->GetFirstCTrack())return Status::invalid_arguments;
    std::size_t seen=0;
    for(auto* tag=source->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>1||tag->GetType()!=Tphong||tag->GetFirstCTrack()||tag->GetFirstShader())return Status::invalid_arguments;
    }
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
    BaseContainer settings;
    ModelingCommandData data;
    data.doc=scratch;
    data.op=clone;
    data.bc=&settings;
    data.mode=MODELINGCOMMANDMODE::ALL;
    data.flags=MODELINGCOMMANDFLAGS::NONE;
    invalidate();
    if(!SendModelingCommand(MCOMMAND_MAKEEDITABLE,data)||!data.result||data.result->GetCount()!=1)return Status::failed;
    auto* result=static_cast<BaseObject*>(data.result->GetIndex(0));
    if(!result||result==source||result->GetDocument()||result->GetUp()||result->GetNext()||result->GetPred())return Status::failed;
    OwnedResource<BaseObject,release_object> owned(result);
    if(result->GetType()!=Opolygon||result->GetDown()||result->GetFirstCTrack()||result->GetFirstShader())return Status::failed;
    auto* mesh=static_cast<PolygonObject*>(result);
    if(mesh->GetNgonCount()!=0||mesh->GetPointCount()<3||mesh->GetPolygonCount()<1)return Status::failed;
    seen=0;
    for(auto* tag=mesh->GetFirstTag();tag;tag=tag->GetNext()){
        if(++seen>2||(tag->GetType()!=Tuvw&&tag->GetType()!=Tphong)||tag->GetFirstCTrack()||tag->GetFirstShader())return Status::failed;
    }
    Scope live;
    Observation current;
    if(!live.collect(doc,&scope)||!scope.same_members(live)||!current.collect(doc,live)||!before.equal(current))return Status::failed;
    return structure.adopt_polygon(std::move(owned),out);
}
}
