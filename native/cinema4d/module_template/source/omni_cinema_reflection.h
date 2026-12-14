#pragma once
#include "omni_cinema_parameters.h"
#include "omni_reflection_snapshot.h"
#include "maxon/reflectionbase.h"

namespace omni {
inline ReflectionKind reflection_kind(maxon::reflection::Member::KIND k) {
    using K=maxon::reflection::Member::KIND;
    switch(k) {
        case K::PACKAGE: return ReflectionKind::package;
        case K::CLASS: return ReflectionKind::type;
        case K::FUNCTION: return ReflectionKind::function;
        case K::INSTANCE_FUNCTION: return ReflectionKind::instance_function;
        case K::CONST_INSTANCE_FUNCTION: return ReflectionKind::const_instance_function;
        default: return ReflectionKind::other;
    }
}
inline ReflectedParameter reflection_parameter(const maxon::reflection::ParameterType& p) {
    ReflectedParameter out;
    out.type=convert_text(p.ToString());
    out.flags=static_cast<std::uint32_t>(p.GetFlags());
    out.by_reference=p.UsesByReferenceArgument();
    return out;
}
inline ReflectionSnapshot observe_reflection(std::size_t limit=4096) {
    if(!cinema::GeIsMainThread() || !limit || limit>4096) return {};
    ReflectionCollector collector(limit);
    auto result=maxon::reflection::Member::GetMembers(
        [&collector](const maxon::reflection::Member& member) -> maxon::Result<maxon::Bool> {
            if(!collector.can_visit()) return false;
            const auto kind=reflection_kind(member.GetKind());
            if(!collector.wants_sample(kind)) return collector.add(kind);
            ReflectedMember row;
            row.kind=kind;
            row.id=convert_text(member.GetId().ToString());
            if(const auto* parent=member.GetEnclosingContainer())
                row.parent=convert_text(parent->GetId().ToString());
            if(reflected_function(kind)) {
                const auto& f=static_cast<const maxon::reflection::Function&>(member);
                row.result=reflection_parameter(f.GetReturnType());
                const auto parameters=f.GetParameterTypes();
                row.arity=static_cast<std::size_t>(parameters.GetCount());
                for(const auto& p:parameters) {
                    if(row.captured==row.parameters.size()) break;
                    row.parameters[row.captured++]=reflection_parameter(p);
                }
                row.pure_hint=f.IsPure();
            }
            return collector.add(kind,&row);
        });
    if(result==maxon::FAILED) return collector.finish(true,false);
    return collector.finish(false,result.GetValue());
}
inline bool reflection_smoke() {
    const auto snapshot=observe_reflection();
    return snapshot.visited>0 && (snapshot.status==ReflectionStatus::complete ||
                                 snapshot.status==ReflectionStatus::truncated);
}
}
