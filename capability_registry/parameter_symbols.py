"""Reviewed public enum constants; values come from the compiled SDK."""
CHOICES = {
    ('Oskin', 'ID_CA_SKIN_OBJECT_TYPE'): ('ID_CA_SKIN_OBJECT_TYPE_LINEAR',),
    ('Oskin', 'ID_CA_SKIN_OBJECT_COORD'): ('ID_CA_SKIN_OBJECT_COORD_MESH',),
    ('Oskin', 'ID_CA_SKIN_OBJECT_TRANSFORM'): ('ID_CA_SKIN_OBJECT_TRANSFORM_OBJECT','ID_CA_SKIN_OBJECT_TRANSFORM_BONES'),
    ('Oskin', 'ID_CA_SKIN_OBJECT_SCALING'): ('ID_CA_SKIN_OBJECT_SCALING_NONE','ID_CA_SKIN_OBJECT_SCALING_UNIFORM',
                                         'ID_CA_SKIN_OBJECT_SCALING_BONE_AXIS','ID_CA_SKIN_OBJECT_SCALING_BONE_VOLUME'),
    ('Tcaik', 'ID_CA_IK_TAG_SOLVER'): ('ID_CA_IK_TAG_SOLVER_2D','ID_CA_IK_TAG_SOLVER_3D'),
}
SYMBOLS = tuple(symbol for choices in CHOICES.values() for symbol in choices)
OBJECT_SYMBOLS = tuple(symbol for (owner,_),choices in CHOICES.items() if owner.startswith('O') for symbol in choices)
TAG_SYMBOLS = tuple(symbol for (owner,_),choices in CHOICES.items() if owner.startswith('T') for symbol in choices)


def generated_header():
    lines = ['#pragma once', '// Generated from capability_registry/parameter_symbols.py.',
             '#if __has_include("description/ocaskin.h")', '#include "description/ocaskin.h"',
             '#else', '#include "ca/description/ocaskin.h"', '#endif',
             '#if __has_include("description/tcaik.h")', '#include "description/tcaik.h"',
             '#else', '#include "ca/description/tcaik.h"', '#endif',
             '#include "omni_enum_choice.h"', 'namespace omni::external {',
             'inline constexpr EnumChoice parameter_symbols[]={']
    for (owner, parameter), choices in CHOICES.items():
        lines.extend('    {"'+symbol+'",'+owner+','+parameter+','+symbol+'},' for symbol in choices)
    return '\n'.join([*lines, '};', '}', ''])
