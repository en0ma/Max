#pragma once
#include "omni_parameter_value.h"

namespace omni {
enum class ContainerStatus { complete, truncated, invalid };
struct ContainerRow {
    std::int32_t parent=-1;
    std::int32_t id=0;
    std::int32_t native_type=0;
    Value value{};
};
struct ContainerSnapshot {
    std::array<ContainerRow,64> rows{};
    std::size_t count=0;
    ContainerStatus status=ContainerStatus::invalid;
};
// Policy supplies read-only borrowed entries. No pointer persists in output.
// Duplicate IDs are retained in insertion order, not collapsed into a map.
template<class Access>
bool visit_container(const typename Access::Container& container,Access& access,
                     ContainerSnapshot& result,std::int32_t parent,std::size_t depth) {
    for(std::size_t i=0;;++i) {
        const auto* data=access.entry(container,i);
        if(!data) return true;
        if(result.count==result.rows.size()) return false;
        const auto index=static_cast<std::int32_t>(result.count);
        auto& row=result.rows[result.count++];
        row.parent=parent;
        row.id=access.id(container,i);
        row.native_type=access.type(*data);
        row.value=access.value(*data);
        if(const auto* child=access.child(*data)) {
            if(depth>=4 || !visit_container(*child,access,result,index,depth+1)) return false;
        }
    }
}
template<class Access>
ContainerSnapshot observe_container(const typename Access::Container* container,Access access={}) {
    ContainerSnapshot result;
    if(!container) return result;
    result.status=visit_container(*container,access,result,-1,0)?
        ContainerStatus::complete:ContainerStatus::truncated;
    return result;
}
}
