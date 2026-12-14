#pragma once
#include "c4d.h"
#include "omni_parameter_value.h"
#include "omni_cinema_handles.h"

namespace omni {
using namespace cinema;
inline Value convert_value(const GeData& data) {
    Value v;
    // DA_LONG is shared by integer and Boolean data. Preserve integer value
    // and description dtype rather than guessing Boolean or enum semantics.
    switch(data.GetType()) {
        case DA_NIL: v.kind=ValueKind::nil; return v;
        case DA_LONG: return integer_value(data.GetInt32(),false);
        case DA_LLONG: return integer_value(data.GetInt64(),true);
        case DA_REAL: return numeric_value(data.GetFloat());
        case DA_VECTOR: {
            const auto n=data.GetVector();
            return vector_value(n.x,n.y,n.z);
        }
        default: v.kind=ValueKind::unsupported; return v;
    }
}
struct DescriptionGuard {
    Description* desc=Description::Alloc();
    void* cursor=nullptr;
    DescriptionGuard()=default;
    DescriptionGuard(const DescriptionGuard&)=delete;
    DescriptionGuard& operator=(const DescriptionGuard&)=delete;
    ~DescriptionGuard() {
        if(desc) {
            if(cursor) desc->BrowseFree(cursor);
            Description::Free(desc);
        }
    }
};
// Command-local observation only. Unknown/custom getters can have effects;
// this is a manually invoked research probe, not an agent invocation endpoint.
// Enumerate metadata for every bounded row; only fetch visible, supported
// declared primitive values when requested. No SetParameter or UI actions.
inline ParameterSnapshot observe_parameters(BaseDocument* doc,CinemaObjectScope& scope,
                                            Handle object,std::size_t limit=128,
                                            bool read_values=false) {
    ParameterSnapshot result;
    if(!doc || !GeIsMainThread() || !limit || limit>result.rows.size()) return result;
    BaseObject* obj=nullptr;
    if(scope.resolve(doc,object,obj)!=Status::ok || !obj) return result;
    DescriptionGuard guard;
    if(!guard.desc || !obj->GetDescription(guard.desc,DESCFLAGS_DESC::NONE)) {
        result.status=ParameterStatus::description_failed;
        return result;
    }
    guard.cursor=guard.desc->BrowseInit();
    if(!guard.cursor) {
        result.status=ParameterStatus::description_failed;
        return result;
    }
    const BaseContainer* metadata=nullptr;
    DescID id,group;
    std::size_t visited=0;
    // Bound enumeration work as well as output.
    while(guard.desc->GetNext(guard.cursor,&metadata,id,group)) {
        if(visited++>=512 || result.count>=limit) {
            result.status=ParameterStatus::truncated;
            return result;
        }
        const auto depth=id.GetDepth();
        if(depth<=0 || depth>16) { ++result.skipped_depth; continue; }
        if(!metadata) { ++result.skipped_metadata; continue; }
        auto& row=result.rows[result.count++];
        row.depth=static_cast<std::size_t>(depth);
        for(Int32 i=0;i<depth;++i) {
            const auto level=id[i];
            row.path[static_cast<std::size_t>(i)]={level.id,level.dtype,level.creator};
        }
        row.hidden=metadata->GetBool(DESC_HIDE);
        row.read_only=metadata->GetBool(DESC_READONLY);
        const auto dtype=row.path[row.depth-1].dtype;
        if(!read_values || row.hidden) continue;
        if(dtype!=DTYPE_LONG && dtype!=DTYPE_BOOL && dtype!=DTYPE_REAL && dtype!=DTYPE_VECTOR) {
            row.value.kind=ValueKind::unsupported;
            continue;
        }
        GeData data;
        if(obj->GetParameter(id,data,DESCFLAGS_GET::NONE)) {
            row.actual_type=data.GetType();
            row.value=convert_value(data);
        }
    }
    result.status=ParameterStatus::complete;
    return result;
}
}
