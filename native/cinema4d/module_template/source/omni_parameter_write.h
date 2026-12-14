#pragma once
#include "omni_parameter_value.h"

namespace omni {
enum class WriteStatus { applied, unchanged, invalid_value, stale_value, read_failed,
                         prepare_failed, restored, state_uncertain };
inline bool writable_value(const Value& v) noexcept {
    switch(v.kind) {
        case ValueKind::integer32: return v.integer>=INT32_MIN && v.integer<=INT32_MAX;
        case ValueKind::integer64: return true;
        case ValueKind::real: return std::isfinite(v.numbers[0]);
        case ValueKind::vector3: return std::isfinite(v.numbers[0]) &&
            std::isfinite(v.numbers[1]) && std::isfinite(v.numbers[2]);
        default: return false;
    }
}
inline bool same_value(const Value& a,const Value& b) noexcept {
    if(a.kind!=b.kind || !writable_value(a) || !writable_value(b)) return false;
    switch(a.kind) {
        case ValueKind::integer32: case ValueKind::integer64: return a.integer==b.integer;
        case ValueKind::real: return a.numbers[0]==b.numbers[0];
        case ValueKind::vector3: return a.numbers==b.numbers;
        default: return false;
    }
}
// Policy contract: begin registers an undo record BEFORE write; finish closes
// that record; undo is safe only when finish succeeded and the policy guarantees
// that the undo record belongs to this operation. No automatic retries.
// A successful readback proves this value only, not the entire scene state.
template<class Policy>
WriteStatus guarded_write(Policy& p,const Value& expected,const Value& desired) {
    if(!writable_value(expected) || !writable_value(desired) || expected.kind!=desired.kind)
        return WriteStatus::invalid_value;
    Value before;
    if(!p.read(before)) return WriteStatus::read_failed;
    if(!same_value(before,expected)) return WriteStatus::stale_value;
    if(same_value(before,desired)) return WriteStatus::unchanged;
    if(!p.begin()) return WriteStatus::prepare_failed;
    const bool written=p.write(desired);
    Value after;
    const bool matched=p.read(after) && same_value(after,desired);
    if(!p.finish()) return WriteStatus::state_uncertain;
    if(written && matched) return WriteStatus::applied;
    if(!p.undo()) return WriteStatus::state_uncertain;
    Value restored;
    return p.read(restored) && same_value(restored,before)
        ? WriteStatus::restored : WriteStatus::state_uncertain;
}
}
