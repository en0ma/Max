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
    outputs={name:(TYPES[kind],...) for name,kind in row["output_types"].items()}
    return (create_model(row["name"]+"_input",__config__=config,**inputs),
            create_model(row["name"]+"_output",__config__=config,**outputs))
