#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cmath>

namespace omni {
enum class ValueKind { unavailable, unsupported, nil, integer32, integer64, real, vector3, nonfinite, text, text_too_long, encoding_failed, container };
struct Value {
    ValueKind kind=ValueKind::unavailable;
    std::int64_t integer=0;
    std::array<double,3> numbers{};
    std::array<char,256> text{};
    std::size_t text_size=0;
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
inline Value text_value(const char* data,std::size_t size) {
    Value v;
    if(!data && size) { v.kind=ValueKind::encoding_failed; return v; }
    if(size>v.text.size()) { v.kind=ValueKind::text_too_long; return v; }
    v.kind=ValueKind::text;
    v.text_size=size;
    for(std::size_t i=0;i<size;++i) v.text[i]=data[i];
    return v;
}
struct ParameterLevel { std::int32_t id=0, dtype=0, creator=0; };
inline bool parameter_path_matches(const std::array<ParameterLevel,16>& expected,std::size_t expected_depth,
                                  const std::array<ParameterLevel,16>& actual,std::size_t actual_depth) {
    if(!expected_depth || expected_depth>expected.size() || expected_depth!=actual_depth) return false;
    for(std::size_t i=0;i<expected_depth;++i)
        if(expected[i].id!=actual[i].id || expected[i].dtype!=actual[i].dtype ||
           (expected[i].creator!=-1 && expected[i].creator!=actual[i].creator)) return false;
    return true;
}
struct ParameterRow {
    std::array<ParameterLevel,16> path{};
    std::size_t depth=0;
    std::int32_t actual_type=0;
    bool hidden=false, editable_metadata=false, editable_known=false;
    Value label{};
    struct Choice { std::int32_t id=0; Value label{}; };
    std::size_t choice_start=0, choice_count=0;
    bool choices_truncated=false;
    Value value{};
};
enum class ParameterStatus { complete, truncated, invalid, description_failed };
struct ParameterSnapshot {
    std::array<ParameterRow,128> rows{};
    std::array<ParameterRow::Choice,64> choices{};
    std::size_t choice_count=0;
    std::size_t count=0, skipped_depth=0, skipped_metadata=0;
    ParameterStatus status=ParameterStatus::invalid;
};
}
