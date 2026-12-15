#pragma once
#include "omni_cinema_parameters.h"
#include "omni_reflection_snapshot.h"
#include "maxon/reflectionbase.h"
#include <type_traits>
#include <utility>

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
// Native reflection invocation for reviewed package/static scalar functions.
// The embedding supplies a compiled contract, never a member ID from a
// request. Match the actual SDK data types, flags and passing convention;
// reject ambiguous overloads. No instance pointers or reference results.
template<class T> inline constexpr bool reflection_scalar =
    std::is_same_v<T,maxon::Bool> || std::is_same_v<T,maxon::Int32> ||
    std::is_same_v<T,maxon::Int64> || std::is_same_v<T,maxon::Float64>;
template<class T>
inline bool reflection_exact_parameter(const maxon::reflection::ParameterType& actual) {
    const auto expected=maxon::reflection::ParameterType::Get<T>();
    return actual.GetType()==expected.GetType() && actual.GetFlags()==expected.GetFlags() &&
           actual.UsesByReferenceArgument()==expected.UsesByReferenceArgument() &&
           !actual.UsesByReferenceArgument();
}
enum class ReflectionInvokeStatus { ok, unavailable, uncertain };
template<class R,class... A>
inline ReflectionInvokeStatus invoke_reviewed_static(const maxon::Id& id,const maxon::Id& enclosing,
                                                       R& out,A... args) {
    static_assert(reflection_scalar<R> && (reflection_scalar<A> && ...));
    if(!cinema::GeIsMainThread()) return ReflectionInvokeStatus::unavailable;
    const maxon::reflection::Function* match=nullptr;
    std::size_t matches=0;
    auto found=maxon::reflection::Function::FindAll(id,[&](const maxon::reflection::Function* f)->maxon::Result<maxon::Bool> {
        if(!f || f->GetKind()!=maxon::reflection::Member::KIND::FUNCTION || !f->IsPure() ||
           !f->GetEnclosingContainer() || f->GetEnclosingContainer()->GetId()!=enclosing ||
           !reflection_exact_parameter<R>(f->GetReturnType())) return true;
        const auto types=f->GetParameterTypes();
        if(types.GetCount()!=static_cast<maxon::Int>(sizeof...(A))) return true;
        std::size_t i=0;
        if(!(reflection_exact_parameter<A>(types[static_cast<maxon::Int>(i++)]) && ...)) return true;
        ++matches; match=f;
        return true;
    });
    if(found==maxon::FAILED || matches!=1 || !match) return ReflectionInvokeStatus::unavailable;
    auto result=match->template Invoke<R(A...)>(std::move(args)...);
    if(result==maxon::FAILED) return ReflectionInvokeStatus::uncertain;
    out=result.GetValue();
    return ReflectionInvokeStatus::ok;
}

// Compile a concrete scalar ABI specialization against the actual SDK.
inline ReflectionInvokeStatus invoke_reviewed_int32(const maxon::Id& id,const maxon::Id& enclosing,
                                                      maxon::Int32& out,maxon::Int32 value) {
    return invoke_reviewed_static(id,enclosing,out,value);
}

// Concrete reviewed SDK reflection contract; the receiver is a borrowed
// Function metadata object returned by the SDK, never a client pointer.
inline ReflectionInvokeStatus verify_reflected_purity_member() {
    using Function=maxon::reflection::Function;
    using Kind=maxon::reflection::Member::KIND;
    if(!cinema::GeIsMainThread()) return ReflectionInvokeStatus::unavailable;
    const maxon::Id method("IsPure");
    const maxon::Id enclosing("net.maxon.reflection.interface.function");
    const Function* match=nullptr;
    std::size_t count=0;
    auto found=maxon::reflection::Member::GetMembers([&](const maxon::reflection::Member& member)->maxon::Result<maxon::Bool> {
        if(member.GetKind()!=Kind::CONST_INSTANCE_FUNCTION || member.GetSimpleName()!=method ||
           !member.GetEnclosingContainer() || member.GetEnclosingContainer()->GetId()!=enclosing) return true;
        const auto& f=static_cast<const Function&>(member);
        if(f.GetParameterTypes().GetCount()!=0 ||
           !reflection_exact_parameter<maxon::Bool>(f.GetReturnType())) return true;
        match=&f;
        ++count;
        return true;
    });
    if(found==maxon::FAILED || count!=1 || !match) return ReflectionInvokeStatus::unavailable;
    const auto expected=match->IsPure();
    auto observed=match->Invoke<maxon::Bool(const Function*)>(match);
    if(observed==maxon::FAILED || observed.GetValue()!=expected) return ReflectionInvokeStatus::uncertain;
    return ReflectionInvokeStatus::ok;
}

inline bool reflection_smoke() {
    const auto snapshot=observe_reflection();
    return snapshot.visited>0 && (snapshot.status==ReflectionStatus::complete ||
                                 snapshot.status==ReflectionStatus::truncated);
}
}
