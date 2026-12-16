#pragma once
// Generated from canonical managed SDK identities; do not edit.
#include "omni_signature_wire.h"
namespace omni::signature_wire {
inline constexpr Route managed_routes[] = {
    {"a982e0b5a39cdfeb010f6f2cf0191042", 5},
    {"fbd8eec68439a534b0b03b37b5f5c7d1", 6},
    {"035c43ee7fbe15df7bd1aaf7b11ebea9", 11},
    {"bb654304b6fa1823e1a5ecf2e4c78493", 12},
    {"4983778fc7e898bf76372272fa51175a", 13},
    {"f0eaee08e679263a08531546b00fffa7", 14},
    {"13a46c8cea9338e52e0728b7e0ae3183", 15},
    {"765d3c0a6957913bcead42c1d4dd2997", 25},
    {"29de6f0d09a10cddc6f5069afca242b7", 37},
    {"4505ae4369b80b7ebc009ca3a27ff199", 38},
    {"31fb5b8b50204c9ba6d6134003d24b12", 39},
    {"d62c4b278b5fc3b9bf798107bfa34e17", 40},
    {"159e962e3f63dc2b76c144549d9db136", 41},
    {"a52368b81effe72994924ec4da9a4654", 42},
    {"dae5a0ee74d73eea860284489dce72dd", 43},
    {"007bcd13c9f0b646464126b7ad95a06b", 44},
    {"b0b32373567dad8af361b8158209b8bf", 45},
    {"8ee89e931c8fd2e4c0a64144c5ae0a3e", 46},
    {"75e2a5d95bd851cfedfa41f1470628cf", 47},
};
inline constexpr ReadPolicy direct_reads[] = {
    {"fbd8eec68439a534b0b03b37b5f5c7d1","BaseObject::GetRelPos() const -> Vector", ReceiverKind::object, ResultKind::vector, 0, 3, 0, 20000, 10000, 1},
    {"035c43ee7fbe15df7bd1aaf7b11ebea9","BaseObject::GetAbsPos() const -> Vector", ReceiverKind::object, ResultKind::vector, 0, 3, 0, 20000, 10000, 1},
    {"4983778fc7e898bf76372272fa51175a","BaseObject::GetRelRot() const -> Vector", ReceiverKind::object, ResultKind::vector, 0, 3, 0, 2000, 1000, 1000},
    {"13a46c8cea9338e52e0728b7e0ae3183","BaseObject::GetRelScale() const -> Vector", ReceiverKind::object, ResultKind::vector, 0, 3, 100, 10000, 0, 1000},
    {"765d3c0a6957913bcead42c1d4dd2997","PointObject::GetPointCount() const -> Int32", ReceiverKind::point, ResultKind::integer, 384, 1, 2, 16, 0, 1},
    {"29de6f0d09a10cddc6f5069afca242b7","PolygonObject::GetPolygonCount() const -> Int32", ReceiverKind::polygon, ResultKind::integer, 128, 1, 0, 14, 0, 1},
    {"4505ae4369b80b7ebc009ca3a27ff199","BaseDocument::GetFps() const -> Int32", ReceiverKind::document, ResultKind::integer, 0, 1, 1, 240, 0, 1},
    {"31fb5b8b50204c9ba6d6134003d24b12","BaseObject::GetMg() const -> Matrix", ReceiverKind::object, ResultKind::numeric, 0, 12, -1000000000, 1000000000, 0, 1},
    {"d62c4b278b5fc3b9bf798107bfa34e17","BaseObject::GetMl() const -> const Matrix&", ReceiverKind::object, ResultKind::numeric, 0, 12, -1000000000, 1000000000, 0, 1},
    {"159e962e3f63dc2b76c144549d9db136","BaseObject::GetRelMl() const -> Matrix", ReceiverKind::object, ResultKind::numeric, 0, 12, -1000000000, 1000000000, 0, 1},
    {"a52368b81effe72994924ec4da9a4654","BaseTime::Get() const -> Float", ReceiverKind::frame24, ResultKind::numeric, 0, 1, 0, 10, 0, 1},
    {"dae5a0ee74d73eea860284489dce72dd","BaseContainer::GetInt32(Int32,Int32) const -> Int32", ReceiverKind::container_int, ResultKind::numeric, 0, 1, 0, 10000, 0, 1},
    {"007bcd13c9f0b646464126b7ad95a06b","BaseContainer::GetFloat(Int32,Float) const -> Float", ReceiverKind::container_float, ResultKind::numeric, 0, 1, 0, 10000, 0, 1},
    {"b0b32373567dad8af361b8158209b8bf","BaseObject::GetUp() const -> const BaseObject*", ReceiverKind::object, ResultKind::borrowed, 0, 0, 0, 0, 0, 1},
    {"8ee89e931c8fd2e4c0a64144c5ae0a3e","BaseObject::GetDown() const -> const BaseObject*", ReceiverKind::object, ResultKind::borrowed, 0, 0, 0, 0, 0, 1},
    {"75e2a5d95bd851cfedfa41f1470628cf","BaseObject::GetNext() const -> const BaseObject*", ReceiverKind::object, ResultKind::borrowed, 0, 0, 0, 0, 0, 1},
};
inline constexpr WritePolicy direct_writes[] = {
    {"a982e0b5a39cdfeb010f6f2cf0191042","BaseObject::SetRelPos(const Vector&) -> void","BaseObject::GetRelPos() const -> Vector", 0, 20000, 10000, 1},
    {"bb654304b6fa1823e1a5ecf2e4c78493","BaseObject::SetRelRot(const Vector&) -> void","BaseObject::GetRelRot() const -> Vector", 0, 2000, 1000, 1000},
    {"f0eaee08e679263a08531546b00fffa7","BaseObject::SetRelScale(const Vector&) -> void","BaseObject::GetRelScale() const -> Vector", 100, 10000, 0, 1000},
};
}
