#pragma once
#include "omni_parameter_value.h"

namespace omni {
enum class RegistryStatus { complete, truncated, repeated_node, invalid };
struct PluginRecord {
    std::int32_t id=0, type=0, flags=0, parent=-1;
    Value name{};
    bool command=false;
    // Discovery never authorizes execution.
    bool invocation_enabled=false;
};
struct RegistrySnapshot {
    std::array<PluginRecord,256> rows{};
    std::size_t count=0, commands=0, duplicate_keys=0;
    RegistryStatus status=RegistryStatus::invalid;
};
template<class Access>
RegistrySnapshot observe_registry(Access access={},std::size_t limit=256) {
    using Node=typename Access::Node;
    struct Pending { Node* node=nullptr; std::int32_t parent=-1; };
    RegistrySnapshot result;
    if(!limit || limit>result.rows.size()) return result;
    std::array<Pending,257> stack{};
    std::array<Node*,256> seen{};
    std::size_t top=0;
    if(auto* first=access.first()) stack[top++]={first,-1};
    while(top) {
        if(result.count==limit) { result.status=RegistryStatus::truncated; return result; }
        auto pending=stack[--top];
        for(std::size_t i=0;i<result.count;++i)
            if(seen[i]==pending.node) { result.status=RegistryStatus::repeated_node; return result; }
        auto row=access.describe(pending.node);
        row.parent=pending.parent;
        row.invocation_enabled=false;
        for(std::size_t i=0;i<result.count;++i) {
            if(result.rows[i].id==row.id && result.rows[i].type==row.type) {
                ++result.duplicate_keys;
                break;
            }
        }
        auto index=static_cast<std::int32_t>(result.count);
        seen[result.count]=pending.node;
        result.rows[result.count++]=row;
        if(row.command) ++result.commands;
        if(auto* next=access.next(pending.node)) {
            if(top==stack.size()) { result.status=RegistryStatus::truncated; return result; }
            stack[top++]={next,pending.parent};
        }
        if(auto* child=access.child(pending.node)) {
            if(top==stack.size()) { result.status=RegistryStatus::truncated; return result; }
            stack[top++]={child,index};
        }
    }
    result.status=RegistryStatus::complete;
    return result;
}
}
