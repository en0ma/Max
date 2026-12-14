#pragma once
#include "omni_handle_scope.h"
#include <array>
#include <cstddef>
#include <cstdint>

namespace omni {
// Read-only, bounded preorder observation. All handles are valid only inside
// the supplied live command scope. Raw pointers never enter the snapshot.
enum class SnapshotStatus { complete, truncated, invalid, repeated_node, handle_failure };
struct SceneRow {
    Handle handle{};
    std::int32_t parent=-1;
    std::uint32_t depth=0;
    std::int32_t type=0;
};
template<std::size_t Capacity=64>
struct SceneSnapshot {
    std::array<SceneRow,Capacity> rows{};
    std::size_t count=0;
    SnapshotStatus status=SnapshotStatus::invalid;
};
template<class Access,class Scope,std::size_t Capacity=64>
SceneSnapshot<Capacity> observe_scene(typename Access::Document* doc, Scope& scope, Access access={},
                                     std::size_t limit=Capacity) {
    using Object=typename Access::Object;
    struct Pending { Object* object=nullptr; std::int32_t parent=-1; std::uint32_t depth=0; };
    SceneSnapshot<Capacity> result;
    static_assert(Capacity>0 && Capacity<=1024);
    if(!doc || limit==0 || limit>Capacity) return result;
    // At most one pending sibling per level, plus the next child.
    std::array<Pending,Capacity+1> pending{};
    std::array<Object*,Capacity> seen{};
    std::size_t top=0;
    if(auto* root=access.first(doc)) pending[top++]={root,-1,0};
    auto stop=[&](SnapshotStatus why) {
        if(why!=SnapshotStatus::complete && why!=SnapshotStatus::truncated) {
            for(std::size_t i=0;i<result.count;++i) scope.release(result.rows[i].handle);
            result.count=0;
        }
        result.status=why;
        return result;
    };
    while(top) {
        auto p=pending[--top];
        if(result.count==limit) return stop(SnapshotStatus::truncated);
        for(std::size_t i=0;i<result.count;++i)
            if(seen[i]==p.object) return stop(SnapshotStatus::repeated_node);
        Handle h;
        if(scope.insert(doc,p.object,h)!=Status::ok) return stop(SnapshotStatus::handle_failure);
        Object* resolved=nullptr;
        if(scope.resolve(doc,h,resolved)!=Status::ok || resolved!=p.object) {
            scope.release(h);
            return stop(SnapshotStatus::handle_failure);
        }
        const auto index=static_cast<std::int32_t>(result.count);
        seen[result.count]=resolved;
        result.rows[result.count++]={h,p.parent,p.depth,access.type(resolved)};
        if(auto* sibling=access.next(resolved)) {
            if(top==pending.size()) return stop(SnapshotStatus::truncated);
            pending[top++]={sibling,p.parent,p.depth};
        }
        if(auto* child=access.child(resolved)) {
            if(top==pending.size()) return stop(SnapshotStatus::truncated);
            pending[top++]={child,index,p.depth+1};
        }
    }
    return stop(SnapshotStatus::complete);
}
}
