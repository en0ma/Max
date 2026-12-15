"""Compile JSON schemas and strict models from reviewed Genome wire types."""
from typing import Annotated, Literal
from pydantic import Field, ConfigDict, create_model

TYPES={
    "primitive_kind":Literal["null","cube","sphere"],
    "object_id":Annotated[str,Field(pattern=r"^[a-f0-9]{32}:[1-9][0-9]?$",max_length=35)],
    "root_or_object_id":Annotated[str,Field(pattern=r"^(?:[a-f0-9]{32}:[1-9][0-9]?)?$",max_length=35)],
    "position3":Annotated[list[Annotated[int,Field(strict=True,ge=-10000,le=10000)]],Field(min_length=3,max_length=3)],
    "size3":Annotated[list[Annotated[int,Field(strict=True,ge=1,le=10000)]],Field(min_length=3,max_length=3)],
    "object_count":Annotated[int,Field(strict=True,ge=0,le=64)],
    "verified_true":Literal[True],
}
def compile_models(row):
    config=ConfigDict(extra="forbid",strict=True)
    inputs={name:(TYPES[kind],"" if kind=="root_or_object_id" else ...) for name,kind in row["input_types"].items()}
    output_types=dict(row["output_types"])
    if "native_readback_signature" in row:
        from binding_codegen.typed import scene_bindings
        native=dict(scene_bindings()).get(row["opcode"])
        # Explicit semantic codec: SDK vec3 is restricted to bounded integral scene units.
        if native is None or native[3]!="vec3" or output_types!={"position":"position3"}:
            raise ValueError("unsupported native signature codec")
        output_types={"position":{"vec3":"position3"}[native[3]]}
    outputs={name:(TYPES[kind],...) for name,kind in output_types.items()}
    return (create_model(row["name"]+"_input",__config__=config,**inputs),
            create_model(row["name"]+"_output",__config__=config,**outputs))
