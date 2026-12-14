#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cmath>

namespace omni {
enum class ValueKind { unavailable, unsupported, nil, integer32, integer64, real, vector3, nonfinite };
struct Value {
    ValueKind kind=ValueKind::unavailable;
    std::int64_t integer=0;
    std::array<double,3> numbers{};
};
inline Value integer_value(std::int64_t n,bool wide) {
    Value v;
    v.kind=wide?ValueKind::integer64:ValueKind::integer32;
    v.integer=n;
    return v;
}
inline Value numeric_value(double x) {
    Value v;
    v.kind=std::isfinite(x)?ValueKind::real:ValueKind::nonfinite;
    if(v.kind==ValueKind::real) v.numbers[0]=x;
    return v;
}
inline Value vector_value(double x,double y,double z) {
    Value v;
    v.kind=std::isfinite(x)&&std::isfinite(y)&&std::isfinite(z)?ValueKind::vector3:ValueKind::nonfinite;
    if(v.kind==ValueKind::vector3) v.numbers={x,y,z};
    return v;
}
struct ParameterLevel { std::int32_t id=0, dtype=0, creator=0; };
struct ParameterRow {
    std::array<ParameterLevel,16> path{};
    std::size_t depth=0;
    std::int32_t actual_type=0;
    bool hidden=false, read_only=false;
    Value value{};
};
enum class ParameterStatus { complete, truncated, invalid, description_failed };
struct ParameterSnapshot {
    std::array<ParameterRow,128> rows{};
    std::size_t count=0, skipped_depth=0, skipped_metadata=0;
    ParameterStatus status=ParameterStatus::invalid;
};
}
