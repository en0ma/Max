#pragma once
#include "omni_cinema_parameters.h"
#include "omni_container_snapshot.h"

namespace omni {
struct CinemaContainerAccess {
    using Container=BaseContainer;
    const GeData* entry(const Container& c,std::size_t i) const {
        return c.GetIndexData(static_cast<Int32>(i));
    }
    std::int32_t id(const Container& c,std::size_t i) const {
        return c.GetIndexId(static_cast<Int32>(i));
    }
    std::int32_t type(const GeData& data) const { return data.GetType(); }
    Value value(const GeData& data) const { return convert_value(data); }
    const Container* child(const GeData& data) const {
        return data.GetType()==DA_CONTAINER?data.GetContainer():nullptr;
    }
};
inline bool scratch_container_smoke() {
    if(!GeIsMainThread()) return false;
    BaseContainer nested, root;
    nested.SetData(9,GeData(Int32(42)));
    GeData sub;
    sub.SetContainer(nested);
    root.SetData(1,GeData(maxon::String("OmniBridge")));
    root.SetData(2,sub);
    const auto snapshot=observe_container<CinemaContainerAccess>(&root);
    return snapshot.status==ContainerStatus::complete && snapshot.count==3 &&
        snapshot.rows[0].id==1 && snapshot.rows[0].value.kind==ValueKind::text &&
        snapshot.rows[0].value.text_size==10 &&
        snapshot.rows[1].value.kind==ValueKind::container &&
        snapshot.rows[2].parent==1 && snapshot.rows[2].value.integer==42;
}
}
