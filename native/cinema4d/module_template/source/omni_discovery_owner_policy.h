#pragma once
#include "omni_typed_wire.h"
namespace omni::discovery_owner {
enum class Receiver { object,point,polygon,material,standard_material,list_node,spline,line,camera,instance,list_member,atom };
enum class Guard { none,point_index,polygon_index,bounded_values,point_buffer,polygon_buffer,segment_buffer,tangent_buffer };
enum class Value { integer,real,boolean,wide,resource,real_buffer,index_buffer };
struct ArgumentPolicy {
    Value value=Value::integer;
    std::size_t components=0;
    double minimum=0,maximum=0;
    std::int64_t wide_minimum=0,wide_maximum=0;
};
struct Policy {
    std::string_view id;
    Receiver receiver;
    Guard guard;
    Value value;
    std::size_t components;
    std::int32_t minimum,maximum;
    double result_minimum,result_maximum;
    std::int64_t wide_minimum=0,wide_maximum=0;
    std::size_t argument_count=0;
    std::array<ArgumentPolicy,typed_wire::max_args> argument_limits{};
};
struct MutationPolicy {
    std::string_view id,readback;
    Value value;
    std::size_t components;
    double minimum,maximum,result_minimum,result_maximum;
};
inline const MutationPolicy* find_mutation(std::span<const MutationPolicy> rows,std::string_view id) {
    const MutationPolicy* found=nullptr;
    for(const auto& row:rows)if(row.id==id) {
        if(found)return nullptr;
        found=&row;
    }
    return found;
}
inline bool desired(const MutationPolicy& policy,const typed_wire::Request& request,native_call::Result& out) {
    out=std::monostate{};
    if(request.count!=1)return false;
    native_call::Result candidate;
    const auto& value=request.arguments[0];
    if(const auto* v=std::get_if<std::int32_t>(&value))candidate=std::array<std::int32_t,1>{*v};
    else if(const auto* v=std::get_if<double>(&value))candidate=std::array<double,1>{*v};
    else if(const auto* v=std::get_if<native_call::VectorValue>(&value))candidate=*v;
    else if(const auto* v=std::get_if<native_call::MatrixValue>(&value))candidate=*v;
    else return false;
    const bool valid=std::visit([&](const auto& values) {
        using T=std::decay_t<decltype(values)>;
        if constexpr(!native_call::numeric_result<T>)return false;
        else {
            if(values.size()!=policy.components ||
               (std::is_same_v<typename T::value_type,std::int32_t>)!=(policy.value==Value::integer))return false;
            for(auto x:values)if(!std::isfinite(static_cast<double>(x)) || x<policy.minimum || x>policy.maximum ||
                x<policy.result_minimum || x>policy.result_maximum)return false;
            return true;
        }
    },candidate);
    if(valid)out=candidate;
    return valid;
}
inline bool matches(const MutationPolicy& policy,const native_call::Result& wanted,const native_call::Result& actual) {
    if(wanted.index()!=actual.index())return false;
    return std::visit([&](const auto& values) {
        using T=std::decay_t<decltype(values)>;
        if constexpr(!native_call::numeric_result<T>)return false;
        else {
            const auto* got=std::get_if<T>(&actual);
            if(!got || values.size()!=policy.components)return false;
            for(std::size_t i=0;i<values.size();++i) {
                const double a=values[i],b=(*got)[i];
                if(!std::isfinite(b) || b<policy.result_minimum || b>policy.result_maximum ||
                   std::fabs(a-b)>std::max(1e-12,1e-12*std::max(std::fabs(a),std::fabs(b))))return false;
            }
            return true;
        }
    },wanted);
}
inline const Policy* find(std::span<const Policy> rows,std::string_view id) {
    const Policy* found=nullptr;
    for(const auto& row:rows)if(row.id==id) {
        if(found)return nullptr;
        found=&row;
    }
    return found;
}
inline bool argument(const ArgumentPolicy& p,const native_call::Scalar& scalar) {
    auto inside=[&](double v){return std::isfinite(v)&&v>=p.minimum&&v<=p.maximum;};
    return std::visit([&](const auto& value) {
        using T=std::decay_t<decltype(value)>;
        if constexpr(std::is_same_v<T,std::int32_t>)return p.value==Value::integer&&p.components==1&&inside(value);
        else if constexpr(std::is_same_v<T,bool>)return p.value==Value::boolean&&p.components==1&&inside(value);
        else if constexpr(std::is_same_v<T,native_call::Int64Value>)return p.value==Value::wide&&p.components==1&&value.value>=p.wide_minimum&&value.value<=p.wide_maximum;
        else if constexpr(std::is_same_v<T,double>)return p.value==Value::real&&p.components==1&&inside(value);
        else if constexpr(std::is_same_v<T,native_call::VectorValue>||std::is_same_v<T,native_call::MatrixValue>) {
            if(p.value!=Value::real||p.components!=value.size())return false;
            for(auto v:value)if(!inside(v))return false;
            return true;
        } else return false;
    },scalar);
}
inline bool counted(Guard guard){
    return guard==Guard::point_buffer||guard==Guard::polygon_buffer||guard==Guard::segment_buffer||guard==Guard::tangent_buffer;
}
inline bool arguments(const Policy& p,const typed_wire::Request& r,std::int32_t point_count,std::int32_t polygon_count,
                      std::int32_t spline_count=-1) {
    if(p.guard==Guard::none)return r.count==0;
    if(p.guard==Guard::bounded_values||counted(p.guard)) {
        if(!p.argument_count||r.count!=p.argument_count||r.count>p.argument_limits.size())return false;
        for(std::size_t i=0;i<r.count;++i)if(!argument(p.argument_limits[i],r.arguments[i]))return false;
        if(counted(p.guard)){
            if(r.count!=2||!std::holds_alternative<std::int32_t>(r.arguments[0])||!std::holds_alternative<std::int32_t>(r.arguments[1]))return false;
            const auto offset=std::get<std::int32_t>(r.arguments[0]);
            const auto count=std::get<std::int32_t>(r.arguments[1]);
            const auto live=p.guard==Guard::point_buffer?point_count:p.guard==Guard::polygon_buffer?polygon_count:spline_count;
            return offset>=0&&count>0&&offset<=live&&count<=live-offset&&p.components&&static_cast<std::size_t>(count)<=native_call::bulk_limit/p.components;
        }
        return true;
    }
    if(r.count!=1)return false;
    const auto* index=std::get_if<std::int32_t>(&r.arguments[0]);
    const auto count=p.guard==Guard::point_index?point_count:polygon_count;
    return index && *index>=0 && *index<count && *index>=p.minimum && *index<=p.maximum;
}
inline bool result(const Policy& p,const native_call::Result& r) {
    return std::visit([&](const auto& value) {
        using T=std::decay_t<decltype(value)>;
        if constexpr(std::is_same_v<T,bool>)return p.value==Value::boolean&&p.components==1&&value>=p.result_minimum&&value<=p.result_maximum;
        else if constexpr(std::is_same_v<T,native_call::Int64Value>)
            return p.value==Value::wide&&p.components==1&&value.value>=p.wide_minimum&&value.value<=p.wide_maximum;
        else if constexpr(std::is_same_v<T,native_call::ResourceValue>)
            return p.value==Value::resource&&p.components==1&&value.id>=p.result_minimum&&value.id<=p.result_maximum;
        else if constexpr(std::is_same_v<T,native_call::RealBuffer>||std::is_same_v<T,native_call::IndexBuffer>){
            constexpr bool real=std::is_same_v<T,native_call::RealBuffer>;
            if(p.value!=(real?Value::real_buffer:Value::index_buffer)||!p.components||value.values.empty()||
               value.values.size()%p.components||!native_call::valid_buffer(value))return false;
            for(auto x:value.values)if(x<p.result_minimum||x>p.result_maximum)return false;
            return true;
        }
        else if constexpr(!native_call::numeric_result<T>)return false;
        else {
            constexpr bool integer=std::is_same_v<typename T::value_type,std::int32_t>;
            if(p.value==Value::boolean||p.value==Value::wide||p.value==Value::resource||p.value==Value::real_buffer||p.value==Value::index_buffer||integer!=(p.value==Value::integer) || value.size()!=p.components)return false;
            for(auto x:value)if(!std::isfinite(static_cast<double>(x)) || x<p.result_minimum || x>p.result_maximum)return false;
            return true;
        }
    },r);
}
}
