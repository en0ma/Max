#pragma once
// Included inside ParameterOwner. The caller resolves a unique, visible
// supported path on each request. No metadata survives a dynamic change.
static Status property_metadata(BaseList2D* node,const std::string& path,Result& out){
    DescID id;
    BaseContainer info;
    Int32 dtype=0;
    const auto lookup=resolve(node,path,id,info,dtype);
    if(lookup==Lookup::absent){out=VoidValue{};return Status::ok;}
    if(lookup!=Lookup::found)return Status::failed;
    GeData value;
    if(!node->GetParameter(id,value,DESCFLAGS_GET::NONE))return Status::failed;
    native_call::RealBuffer buffer;
    auto& data=buffer.values;
    data={2.,static_cast<double>(dtype),node->GetEnabling(id,value,DESCFLAGS_ENABLE::NONE,&info)?1.:0.};
    // Each optional value carries its width, including absent and vector data.
    for(Int32 key:{DESC_UNIT,DESC_ANIMATE,DESC_EDITABLE,DESC_MINEX,DESC_MAXEX,DESC_MIN,DESC_MAX,DESC_STEP,DESC_MINSLIDER,DESC_MAXSLIDER,DESC_DEFAULT}){
        const auto* entry=info.GetDataPointer(key);
        if(!entry){data.push_back(0.);continue;}
        if(entry->GetType()==DA_LONG){
            data.push_back(1.);
            data.push_back(entry->GetInt32());
        }else if(entry->GetType()==DA_REAL){
            data.push_back(1.);
            data.push_back(entry->GetFloat());
        }else if(entry->GetType()==DA_VECTOR){
            const auto vector=entry->GetVector();
            data.insert(data.end(),{3.,vector.x,vector.y,vector.z});
        }else if(key==DESC_DEFAULT)data.push_back(0.);
        else return Status::failed;
    }
    const auto* choices=info.GetDataPointer(DESC_CYCLE);
    if(!choices)data.push_back(-1.);
    else{
        if(choices->GetType()!=DA_CONTAINER||!choices->GetContainer())return Status::failed;
        const auto* cycle=choices->GetContainer();
        const auto start=data.size();
        data.push_back(0.);
        for(Int32 i=0;cycle->GetIndexData(i);++i){
            if(data.size()>=native_call::bulk_limit)return Status::failed;
            data.push_back(cycle->GetIndexId(i));
            data[start]+=1.;
        }
    }
    if(!native_call::valid_buffer(buffer))return Status::failed;
    out=std::move(buffer);
    return Status::ok;
}
