#pragma once
#include "omni_parameter_value.h"

namespace omni {
enum class ReflectionKind { package, type, function, instance_function, const_instance_function, other };
enum class ReflectionStatus { invalid, complete, truncated, error };
struct ReflectedParameter {
    Value type{};
    std::uint32_t flags=0;
    bool by_reference=false;
};
struct ReflectedMember {
    Value id{};
    Value parent{};
    ReflectionKind kind=ReflectionKind::other;
    ReflectedParameter result{};
    std::array<ReflectedParameter,8> parameters{};
    std::size_t arity=0;
    std::size_t captured=0;
    bool pure_hint=false;
    bool invocation_enabled=false;
};
struct ReflectionSnapshot {
    std::array<ReflectedMember,32> rows{};
    std::array<std::size_t,6> counts{};
    std::size_t visited=0;
    std::size_t captured=0;
    std::size_t incomplete_signatures=0;
    ReflectionStatus status=ReflectionStatus::invalid;
};
// Count a bounded inventory; retain a small sample, prioritizing functions
// by retaining the first function in place of a non-function if needed.
// No reflected function or address is ever retained or invoked.
inline bool reflected_function(ReflectionKind k) {
    return k==ReflectionKind::function || k==ReflectionKind::instance_function ||
        k==ReflectionKind::const_instance_function;
}
class ReflectionCollector {
    ReflectionSnapshot snapshot{};
    std::size_t limit;
public:
    explicit ReflectionCollector(std::size_t max_members=4096):limit(max_members) {}
    bool can_visit() const { return snapshot.visited<limit; }
    bool wants_sample(ReflectionKind kind) const {
        if(snapshot.captured<snapshot.rows.size()) return true;
        if(!reflected_function(kind)) return false;
        for(std::size_t i=0;i<snapshot.captured;++i)
            if(!reflected_function(snapshot.rows[i].kind)) return true;
        return false;
    }
    bool add(ReflectionKind kind,const ReflectedMember* sample=nullptr) {
        const auto index=static_cast<std::size_t>(kind);
        if(index>=snapshot.counts.size() || !can_visit()) return false;
        ++snapshot.visited;
        ++snapshot.counts[index];
        if(sample && sample->kind==kind && wants_sample(kind)) {
            std::size_t slot=snapshot.captured;
            if(slot==snapshot.rows.size()) {
                for(std::size_t i=0;i<snapshot.captured;++i) {
                    if(!reflected_function(snapshot.rows[i].kind)) { slot=i; break; }
                }
            } else ++snapshot.captured;
            snapshot.rows[slot]=*sample;
            snapshot.rows[slot].invocation_enabled=false;
        }
        return true;
    }
    ReflectionSnapshot finish(bool error,bool exhausted) {
        snapshot.status=error?ReflectionStatus::error:
            exhausted?ReflectionStatus::complete:ReflectionStatus::truncated;
        snapshot.incomplete_signatures=0;
        for(std::size_t i=0;i<snapshot.captured;++i)
            if(snapshot.rows[i].arity>snapshot.rows[i].captured) ++snapshot.incomplete_signatures;
        return snapshot;
    }
};
}
