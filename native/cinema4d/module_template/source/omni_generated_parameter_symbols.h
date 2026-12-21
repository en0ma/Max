#pragma once
// Generated from capability_registry/parameter_symbols.py.
#if __has_include("description/ocaskin.h")
#include "description/ocaskin.h"
#else
#include "ca/description/ocaskin.h"
#endif
#if __has_include("description/tcaik.h")
#include "description/tcaik.h"
#else
#include "ca/description/tcaik.h"
#endif
#include "omni_enum_choice.h"
namespace omni::external {
inline constexpr EnumChoice parameter_symbols[]={
    {"ID_CA_SKIN_OBJECT_TYPE_LINEAR",Oskin,ID_CA_SKIN_OBJECT_TYPE,ID_CA_SKIN_OBJECT_TYPE_LINEAR},
    {"ID_CA_SKIN_OBJECT_COORD_MESH",Oskin,ID_CA_SKIN_OBJECT_COORD,ID_CA_SKIN_OBJECT_COORD_MESH},
    {"ID_CA_SKIN_OBJECT_TRANSFORM_OBJECT",Oskin,ID_CA_SKIN_OBJECT_TRANSFORM,ID_CA_SKIN_OBJECT_TRANSFORM_OBJECT},
    {"ID_CA_SKIN_OBJECT_SCALING_NONE",Oskin,ID_CA_SKIN_OBJECT_SCALING,ID_CA_SKIN_OBJECT_SCALING_NONE},
    {"ID_CA_IK_TAG_SOLVER_2D",Tcaik,ID_CA_IK_TAG_SOLVER,ID_CA_IK_TAG_SOLVER_2D},
};
}
