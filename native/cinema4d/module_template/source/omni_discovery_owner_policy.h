#pragma once
#include "omni_typed_wire.h"
namespace omni::discovery_owner {
enum class Receiver { object,point,polygon };
enum class Guard { none,point_index,polygon_index };
enum class Value { integer,real };
struct Policy {
    std::string_view id;
    Receiver receiver;
    Guard guard;
    Value value;
    std::size_t components;
    std::int32_t minimum,maximum;
    double result_minimum,result_maximum;
};
inline const Policy* find(std::span<const Policy> rows,std::string_view id) {
    const Policy* found=nullptr;
    for(const auto& row:rows)if(row.id==id) {
        if(found)return nullptr;
        found=&row;
    }
    return found;
}
inline bool arguments(const Policy& p,const typed_wire::Request& r,std::int32_t point_count,std::int32_t polygon_count) {
    if(p.guard==Guard::none)return r.count==0;
    if(r.count!=1)return false;
    const auto* index=std::get_if<std::int32_t>(&r.arguments[0]);
    const auto count=p.guard==Guard::point_index?point_count:polygon_count;
    return index && *index>=0 && *index<count && *index>=p.minimum && *index<=p.maximum;
}
inline bool result(const Policy& p,const native_call::Result& r) {
    return std::visit([&](const auto& value) {
        using T=std::decay_t<decltype(value)>;
        if constexpr(std::is_same_v<T,std::monostate>)return false;
        else {
            constexpr bool integer=std::is_same_v<typename T::value_type,std::int32_t>;
            if(integer!=(p.value==Value::integer) || value.size()!=p.components)return false;
            for(auto x:value)if(!std::isfinite(static_cast<double>(x)) || x<p.result_minimum || x>p.result_maximum)return false;
            return true;
        }
    },r);
}
}
