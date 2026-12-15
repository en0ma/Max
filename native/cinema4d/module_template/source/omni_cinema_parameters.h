#pragma once
#include "c4d.h"
#include "omni_parameter_value.h"
#include "omni_cinema_handles.h"

namespace omni {
using namespace cinema;
inline Value convert_text(const maxon::String& text) {
    // UTF-8 needs at most four bytes per Unicode scalar. Bound allocation and
    // avoid silently truncating a code point. Embedded NULs are length tracked.
    Value v;
    if(text.GetLength()>256) { v.kind=ValueKind::text_too_long; return v; }
    std::array<maxon::Char,1025> bytes{};
    auto converted=text.GetCStringBlock(maxon::Block<maxon::Char>(bytes.data(),static_cast<maxon::Int>(bytes.size())));
    if(converted == maxon::FAILED) { v.kind=ValueKind::encoding_failed; return v; }
    const auto n=converted.GetValue();
    if(n<0 || n>=static_cast<maxon::Int>(bytes.size())) { v.kind=ValueKind::encoding_failed; return v; }
    return text_value(bytes.data(),static_cast<std::size_t>(n));
}
inline Value convert_value(const GeData& data) {
    Value v;
    // DA_LONG is shared by integer and Boolean data. Preserve integer value
    // and description dtype rather than guessing Boolean or enum semantics.
    switch(data.GetType()) {
        case DA_NIL: v.kind=ValueKind::nil; return v;
        case DA_LONG: return integer_value(data.GetInt32(),false);
        case DA_LLONG: return integer_value(data.GetInt64(),true);
        case DA_REAL: return numeric_value(data.GetFloat());
        case DA_STRING: return convert_text(data.GetString());
        case DA_CONTAINER: v.kind=ValueKind::container; return v;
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
// Resolve a reviewed complete parameter path against the current description.
// Metadata never authorizes a new selector. Duplicate matching paths, incomplete
// enumeration and description failures are distinct from a missing parameter.
enum class ReviewedDescriptionStatus { found, missing, uncertain };
inline ReviewedDescriptionStatus reviewed_description(BaseObject* object,const std::array<ParameterLevel,16>& path,
                                                      std::size_t depth,DescID& resolved,bool& writable) {
    writable=false;
    if(!object || !GeIsMainThread()) return ReviewedDescriptionStatus::uncertain;
    DescriptionGuard guard;
    if(!guard.desc || !object->GetDescription(guard.desc,DESCFLAGS_DESC::NONE))
        return ReviewedDescriptionStatus::uncertain;
    guard.cursor=guard.desc->BrowseInit();
    if(!guard.cursor) return ReviewedDescriptionStatus::uncertain;
    const BaseContainer* metadata=nullptr;
    DescID id,group;
    bool matched=false,visible=false;
    std::size_t visited=0;
    while(guard.desc->GetNext(guard.cursor,&metadata,id,group)) {
        if(visited++>=512) return ReviewedDescriptionStatus::uncertain;
        const auto actual_depth=id.GetDepth();
        if(actual_depth<=0 || actual_depth>16 || static_cast<std::size_t>(actual_depth)!=depth) continue;
        std::array<ParameterLevel,16> actual{};
        for(Int32 i=0;i<actual_depth;++i) actual[static_cast<std::size_t>(i)]={id[i].id,id[i].dtype,id[i].creator};
        if(!parameter_path_matches(path,depth,actual,static_cast<std::size_t>(actual_depth))) continue;
        if(matched || !metadata) return ReviewedDescriptionStatus::uncertain;
        matched=true;
        if(metadata->GetBool(DESC_HIDE)) continue;
        visible=true;
        resolved=id;
        // An explicitly disabled edit is a denial, absent metadata is not a grant.
        const auto* editable=metadata->GetDataPointer(DESC_EDITABLE);
        writable=!editable || (editable->GetType()==DA_LONG && editable->GetInt32()!=0);
    }
    return visible?ReviewedDescriptionStatus::found:ReviewedDescriptionStatus::missing;
}

// Reviewed built-in vector subchannels can be implicit rather than rows in
// BrowseInit/GetNext. Complete each exact reviewed two-level path using the
// SDK description and verify the returned levels before reading the value.
// The parent must already have passed reviewed_description.
inline bool reviewed_vector_components(BaseObject* object,const DescID& parent,
                                        std::array<std::uint32_t,3>& out) {
    if(!object || !GeIsMainThread() || parent.GetDepth()!=1 ||
       parent[0].dtype!=DTYPE_VECTOR) return false;
    DescriptionGuard guard;
    if(!guard.desc || !object->GetDescription(guard.desc,DESCFLAGS_DESC::NONE)) return false;
    AutoAlloc<AtomArray> objects;
    if(objects==nullptr) return false;
    const Int32 axes[]={VECTOR_X,VECTOR_Y,VECTOR_Z};
    for(std::size_t i=0;i<3;++i) {
        DescID requested=parent;
        requested.PushId(DescLevel(axes[i]));
        DescID complete;
        if(!guard.desc->CheckDescID(requested,objects,&complete) ||
           complete.GetDepth()!=2 ||
           complete[0].id!=parent[0].id || complete[0].dtype!=parent[0].dtype ||
           complete[0].creator!=parent[0].creator ||
           complete[1].id!=axes[i] || complete[1].dtype!=DTYPE_REAL) return false;
        GeData value;
        if(!object->GetParameter(complete,value,DESCFLAGS_GET::NONE) || value.GetType()!=DA_REAL) return false;
        const double v=value.GetFloat();
        if(!std::isfinite(v) || v<1 || v>10000 || std::floor(v)!=v) return false;
        out[i]=static_cast<std::uint32_t>(v);
    }
    return true;
}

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
        // DESC_EDITABLE is metadata, not permission to write a parameter.
        if(const auto* editable=metadata->GetDataPointer(DESC_EDITABLE)) {
            if(editable->GetType()==DA_LONG) {
                row.editable_known=true;
                row.editable_metadata=editable->GetInt32()!=0;
            }
        }
        if(const auto* label=metadata->GetDataPointer(DESC_NAME))
            if(label->GetType()==DA_STRING) row.label=convert_text(label->GetString());
        row.choice_start=result.choice_count;
        if(const auto* cycleData=metadata->GetDataPointer(DESC_CYCLE)) {
            if(cycleData->GetType()==DA_CONTAINER) {
                if(const auto* cycle=cycleData->GetContainer()) {
                    for(Int32 i=0;i<17;++i) {
                        const auto* choice=cycle->GetIndexData(i);
                        if(!choice) break;
                        if(i>=16 || result.choice_count>=result.choices.size()) {
                            row.choices_truncated=true; break;
                        }
                        auto& entry=result.choices[result.choice_count++];
                        entry.id=cycle->GetIndexId(i);
                        entry.label=convert_value(*choice);
                        ++row.choice_count;
                    }
                }
            }
        }
        const auto dtype=row.path[row.depth-1].dtype;
        if(!read_values || row.hidden) continue;
        if(dtype!=DTYPE_LONG && dtype!=DTYPE_BOOL && dtype!=DTYPE_REAL && dtype!=DTYPE_VECTOR && dtype!=DTYPE_STRING) {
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
