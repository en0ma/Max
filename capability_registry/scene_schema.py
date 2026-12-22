"""Compile JSON schemas and strict models from reviewed Genome wire types."""
from typing import Annotated, Literal
from pydantic import Field, ConfigDict, create_model
from capability_registry.scene_catalog import VECTOR_CODECS, SCALAR_PARAMETERS, OBJECT_KINDS, ALLOCATABLE_KINDS, GEOMETRY_MAX, ANIMATABLE_PARAMETERS, SCENE_LIMIT, PARAMETERS, BOOLEAN_PARAMETERS

TYPES={
    "primitive_kind":Literal[tuple(ALLOCATABLE_KINDS)],
    "object_kind":Literal[tuple(OBJECT_KINDS)],
    "mesh_point_count":Annotated[int,Field(strict=True,ge=3,le=GEOMETRY_MAX)],
    "spline_point_count":Annotated[int,Field(strict=True,ge=2,le=GEOMETRY_MAX)],
    "face_count":Annotated[int,Field(strict=True,ge=0,le=GEOMETRY_MAX-2)],
    "geometry_index":Annotated[int,Field(strict=True,ge=0,lt=GEOMETRY_MAX)],
    "triangle3":Annotated[list[Annotated[int,Field(strict=True,ge=0,lt=GEOMETRY_MAX)]],Field(min_length=3,max_length=3)],
    "material_id":Annotated[str,Field(pattern=rf"^[a-f0-9]{{32}}:m[1-9][0-9]{{0,{len(str(SCENE_LIMIT))-1}}}$",max_length=34+len(str(SCENE_LIMIT)))],
    "object_id":Annotated[str,Field(pattern=rf"^[a-f0-9]{{32}}:[1-9][0-9]{{0,{len(str(SCENE_LIMIT))-1}}}$",max_length=33+len(str(SCENE_LIMIT)))],
    "root_or_object_id":Annotated[str,Field(pattern=rf"^(?:[a-f0-9]{{32}}:[1-9][0-9]{{0,{len(str(SCENE_LIMIT))-1}}})?$",max_length=33+len(str(SCENE_LIMIT)))],
    "object_count":Annotated[int,Field(strict=True,ge=0,le=SCENE_LIMIT)],
    "subtree_count":Annotated[int,Field(strict=True,ge=1,le=SCENE_LIMIT)],
    "verified_true":Literal[True],
    "animatable_parameter":Literal[ANIMATABLE_PARAMETERS],
    "preview_dimension":Annotated[int,Field(strict=True,ge=64,le=256)],
    "animation_frame":Annotated[int,Field(strict=True,ge=0,le=240)],
    "scalar_parameter":Literal[tuple(SCALAR_PARAMETERS)],
    "boolean_parameter":Literal[tuple(BOOLEAN_PARAMETERS)],
    "boolean":Annotated[bool,Field(strict=True)],
    "parameter_list":Annotated[list[Literal[tuple(PARAMETERS)]],Field(max_length=len(PARAMETERS))],
    "scalar_value":Annotated[int,Field(strict=True,ge=1,le=10000)],
}
for kind,codec in VECTOR_CODECS.items():
    TYPES[kind]=Annotated[list[Annotated[int,Field(strict=True,ge=codec["minimum"],le=codec["maximum"])]],Field(min_length=3,max_length=3)]

def compile_models(row):
    config=ConfigDict(extra="forbid",strict=True)
    inputs={name:(Literal[tuple(row["scalar_parameters"])] if kind=="stored_parameter" else TYPES[kind],
                  "" if kind=="root_or_object_id" else ...) for name,kind in row["input_types"].items()}
    output_types=dict(row["output_types"])
    numeric=row.get("native_numeric_read")
    if numeric is not None:
        from binding_codegen.typed import scene_numeric_bindings
        if row["opcode"] not in dict(scene_numeric_bindings()) or output_types!={numeric["field"]:"native_numeric"}:
            raise ValueError("unsupported numeric signature codec")
        value=(Annotated[int,Field(strict=True,ge=numeric["minimum"],le=numeric["maximum"])]
               if numeric["wire"]=="i32" else Annotated[float,Field(strict=True,allow_inf_nan=False,ge=numeric["minimum"],le=numeric["maximum"])])
        count=numeric["count"]
        output=value if count==1 else Annotated[list[value],Field(min_length=count,max_length=count)]
        return (create_model(row["name"]+"_input",__config__=config,**inputs),
                create_model(row["name"]+"_output",__config__=config,**{numeric["field"]:(output,...)}))
    scalar=row.get("native_scalar_read")
    if scalar is not None:
        from binding_codegen.typed import scene_scalar_bindings
        if row["opcode"] not in dict(scene_scalar_bindings()) or output_types!={scalar["field"]:"native_i32"}:
            raise ValueError("unsupported scalar signature codec")
        outputs={scalar["field"]:(Annotated[int,Field(strict=True,ge=scalar["minimum"],le=scalar["maximum"])],...)}
        return (create_model(row["name"]+"_input",__config__=config,**inputs),
                create_model(row["name"]+"_output",__config__=config,**outputs))
    if "native_resource_read" in row:
        from binding_codegen.typed import scene_resource_bindings
        if row["opcode"] not in dict(scene_resource_bindings()) or output_types!={"object_id":"root_or_object_id"}:
            raise ValueError("unsupported resource signature codec")
    elif "native_readback_signature" in row:
        from binding_codegen.typed import scene_bindings
        native=dict(scene_bindings()).get(row["opcode"])
        # Explicit semantic codec: SDK vec3 is restricted to bounded integral scene units.
        if native is None or native[3]!="vec3" or len(output_types)!=1 or next(iter(output_types.values())) not in VECTOR_CODECS:
            raise ValueError("unsupported native signature codec")
    outputs={name:(TYPES[kind],...) for name,kind in output_types.items()}
    return (create_model(row["name"]+"_input",__config__=config,**inputs),
            create_model(row["name"]+"_output",__config__=config,**outputs))
