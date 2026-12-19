"""Reviewed scene capability contracts and SDK syntax evidence, not route authorization.

The research registry remains non-executable. These explicit lab contracts are
a bridge to it, not a claim that arbitrary discovered functions are callable.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

REGISTRY=runpy.run_path(str(Path(__file__).with_name("registry.py")))
# Composite operations have semantic IDs; exact generated operations use canonical signatures.
# Native names are syntax discovery hints, not proof of exact overload identity.
SPECS=(
    ("create_object",4,"write",("Alloc","InsertObject"),"Create a reviewed primitive under a managed parent."),
    ("set_position",5,"write",("SetRelPos","GetRelPos"),"Set local position and read back."),
    ("get_position",6,"read",("GetRelPos",),"Read local position."),
    ("set_cube_dimensions",7,"write",("SetParameter","GetParameter","CheckDescID"),"Set reviewed cube dimensions and verify whole vector and nested XYZ components."),
    ("get_cube_dimensions",8,"read",("GetParameter","CheckDescID"),"Read reviewed cube dimensions and verify nested XYZ components."),
    ("inspect_object",9,"read",("GetType","GetUp"),"Inspect stable object identity, type and parent."),
    ("save_scene",10,"write",(),"Save and reopen the isolated scene; close the session."),
    ("get_absolute_position",11,"read",("GetAbsPos",),"Read absolute local position within the parent, including frozen transforms, in integer scene units. For world position use the translation of get_global_matrix (GetMg)."),
    ("set_rotation",12,"write",("SetRelRot","GetRelRot"),"Set local HPB rotation in milliradians and read back."),
    ("get_rotation",13,"read",("GetRelRot",),"Read local HPB rotation in milliradians."),
    ("set_scale",14,"write",("SetRelScale","GetRelScale"),"Set positive local scale in thousandths (1000 is 1.0) and read back."),
    ("get_scale",15,"read",("GetRelScale",),"Read positive local scale in thousandths (1000 is 1.0)."),
    ("delete_object",16,"write",("GetDown","Remove","Free"),"Delete a managed object and its descendants only when the expected subtree count matches; identities are not reused."),
    ("set_scalar_parameter",17,"write",("SetParameter","GetParameter"),"Set a reviewed scalar parameter and verify readback."),
    ("get_scalar_parameter",18,"read",("GetParameter",),"Read a reviewed scalar parameter."),
    ("create_mesh",19,"write",("Alloc","InsertObject","GetPointW","GetPolygonW","Message"),"Create an editable triangle mesh with bounded point and face counts."),
    ("create_spline",20,"write",("Alloc","InsertObject","GetPointW","Message"),"Create an editable linear spline with bounded point count."),
    ("set_point",21,"write",("GetPointW","GetPointR","GetPointCount","Message"),"Set a mesh or spline point by zero-based index and read it back."),
    ("get_point",22,"read",("GetPointR","GetPointCount"),"Read a mesh or spline point by zero-based index."),
    ("set_triangle",23,"write",("GetPolygonW","GetPolygonR","GetPolygonCount","GetPointCount","Message"),"Set three distinct point indices of a mesh triangle."),
    ("get_triangle",24,"read",("GetPolygonR","GetPolygonCount"),"Read the three indices of a mesh triangle."),
    ("create_material",26,"write",("Alloc","InsertMaterial","SetParameter","GetParameter"),"Create a managed standard material with RGB color in thousandths."),
    ("set_material_color",27,"write",("SetParameter","GetParameter"),"Set and verify a managed standard material RGB color in thousandths."),
    ("get_material_color",28,"read",("GetParameter",),"Read a managed standard material RGB color in thousandths."),
    ("assign_material",29,"write",("Alloc","InsertTag","SetMaterial","GetMaterial"),"Assign a managed standard material to a mesh or primitive."),
    ("get_material_assignment",30,"read",("GetTag","GetMaterial"),"Read a managed object material assignment."),
    ("set_scalar_keyframe",31,"write",("FindCTrack","Alloc","InsertTrackSorted","GetCurve","AddKey","FindKey","SetValue","GetValue"),"Set an exact reviewed floating-point scalar animation key at a frame (24 fps)."),
    ("get_scalar_keyframe",32,"read",("FindCTrack","GetCurve","FindKey","GetValue"),"Read an exact reviewed floating-point scalar animation key at a frame (24 fps)."),
    ("begin_edit_transaction",33,"write",("StartUndo","AddUndo"),"Begin an isolated native scene edit transaction."),
    ("commit_edit_transaction",34,"write",("EndUndo",),"Commit the active native scene edit transaction."),
    ("rollback_edit_transaction",35,"write",("EndUndo","DoUndo"),"Undo the active reversible edit transaction and independently verify its original state."),
    ("render_preview",36,"read",("GetType",),"Render a bounded PNG preview using a managed camera; return verified image dimensions."),
    ("discover_parameters",48,"read",("GetDescription","GetNext"),"Discover visible reviewed scalar and vector parameters and editing metadata on this object."),
    ("delete_material",49,"write",("GetTag","GetMaterial","Remove","Free"),"Delete a managed unassigned material; reject remaining references."),
    ("detach_material",50,"write",("GetTag","GetMaterial","Remove","Free"),"Detach the expected managed material from a supported object; preserve the material resource."),
    ("set_boolean_parameter",51,"write",("GetParameter","SetParameter"),"Set a reviewed Boolean description parameter and verify readback."),
    ("get_boolean_parameter",52,"read",("GetParameter",),"Read a reviewed Boolean description parameter."),
    ("verify_reflection_invocation",53,"read",("IsPure","Invoke"),"Verify actual typed invocation of the reviewed SDK Function::IsPure metadata member against direct SDK readback."),
)
# Reviewed Int32 getter family. Receiver kinds are checked before native casts.
# None denotes the trusted session document, never an arbitrary caller pointer.
SCALAR_READS={
    25: ("get_point_count","PointObject","GetPointCount",(7,8),2,16,"points"),
    37: ("get_polygon_count","PolygonObject","GetPolygonCount",(7,),0,14,"faces"),
    38: ("get_document_fps","BaseDocument","GetFps",None,1,240,"fps"),
}
# Wide numeric results are transported as complete little-endian IEEE binary64
# arrays, not lossy integer vectors or separate component requests.
NUMERIC_READS={
    39: ("get_global_matrix","BaseObject","GetMg","Matrix","mat12","matrix",12,-1000000000,1000000000,"object"),
    40: ("get_local_matrix","BaseObject","GetMl","const Matrix&","mat12","matrix",12,-1000000000,1000000000,"object"),
    41: ("get_relative_matrix","BaseObject","GetRelMl","Matrix","mat12","matrix",12,-1000000000,1000000000,"object"),
    42: ("get_time_seconds","BaseTime","Get","Float","f64","seconds",1,0,10,"frame24"),
    43: ("get_stored_int","BaseContainer","GetInt32","Int32","i32","value",1,0,10000,"container"),
    44: ("get_stored_float","BaseContainer","GetFloat","Float","f64","value",1,0,10000,"container"),
}
# Borrowed pointers are never exported; only current managed scene IDs.
RESOURCE_READS={
    45: ("get_parent","GetUp"),
    46: ("get_first_child","GetDown"),
    47: ("get_next_sibling","GetNext"),
}
# Explicit reviewed lifetime contracts. Compiler checks types; document
# membership and transfer/readback are independently checked by the owner.
RESOURCE_FACTORIES={
    4:{"name":"primitive","allocator":"BaseObject","owner_type":"BaseObject","arguments":["Int32"],"transfer":"InsertObject"},
    19:{"name":"mesh","allocator":"PolygonObject","owner_type":"BaseObject","arguments":["Int32","Int32"],"transfer":"InsertObject"},
    20:{"name":"spline","allocator":"SplineObject","owner_type":"BaseObject","arguments":["Int32","SPLINETYPE"],"transfer":"InsertObject"},
    26:{"name":"material","allocator":"BaseMaterial","owner_type":"BaseMaterial","arguments":["Int32"],"transfer":"InsertMaterial"},
    29:{"name":"texture_tag","allocator":"TextureTag","owner_type":"BaseTag","arguments":[],"transfer":"InsertTag"},
}
# Resource identity / sequence capacity is independent of fixture length.
SCENE_LIMIT=1024
SPECS=tuple(sorted(SPECS+tuple((name,op,"read",(method,),f"Read reviewed {cls}::{method}.")
    for op,(name,cls,method,kinds,lo,hi,field) in SCALAR_READS.items())+
    tuple((name,op,"read",(method,),f"Read reviewed {cls}::{method}; complete native numeric result.")
    for op,(name,cls,method,ret,wire,field,count,lo,hi,receiver) in NUMERIC_READS.items())+
    tuple((name,op,"read",(method,),f"Read managed hierarchy relationship via BaseObject::{method}; empty if absent.")
    for op,(name,method) in RESOURCE_READS.items()),key=lambda r:r[1]))
# The reviewed wire contract is the single source of MCP schemas and codecs.
# Field types encode the semantic boundary, not arbitrary SDK types.
WIRE_CONTRACTS={
    4: ({"kind":"primitive_kind","parent_id":"root_or_object_id"},{"object_id":"object_id","kind":"object_kind","parent_id":"root_or_object_id"}),
    5: ({"object_id":"object_id","position":"position3"},{"position":"position3"}),
    6: ({"object_id":"object_id"},{"position":"position3"}),
    7: ({"object_id":"object_id","dimensions":"size3"},{"dimensions":"size3"}),
    8: ({"object_id":"object_id"},{"dimensions":"size3"}),
    9: ({"object_id":"object_id"},{"object_id":"object_id","kind":"object_kind","parent_id":"root_or_object_id"}),
    10: ({},{"objects":"object_count","verified":"verified_true"}),
    11: ({"object_id":"object_id"},{"position":"position3"}),
    12: ({"object_id":"object_id","rotation_mrad":"rotation3"},{"rotation_mrad":"rotation3"}),
    13: ({"object_id":"object_id"},{"rotation_mrad":"rotation3"}),
    14: ({"object_id":"object_id","scale_permille":"scale3"},{"scale_permille":"scale3"}),
    15: ({"object_id":"object_id"},{"scale_permille":"scale3"}),
    16: ({"object_id":"object_id","expected_count":"subtree_count"},{"object_id":"object_id","deleted_count":"subtree_count","verified":"verified_true"}),
    17: ({"object_id":"object_id","parameter":"scalar_parameter","value":"scalar_value"},{"parameter":"scalar_parameter","value":"scalar_value"}),
    18: ({"object_id":"object_id","parameter":"scalar_parameter"},{"parameter":"scalar_parameter","value":"scalar_value"}),
    19: ({"parent_id":"root_or_object_id","points":"mesh_point_count","faces":"face_count"},{"object_id":"object_id","kind":"object_kind","parent_id":"root_or_object_id"}),
    20: ({"parent_id":"root_or_object_id","points":"spline_point_count"},{"object_id":"object_id","kind":"object_kind","parent_id":"root_or_object_id"}),
    21: ({"object_id":"object_id","index":"geometry_index","position":"position3"},{"position":"position3"}),
    22: ({"object_id":"object_id","index":"geometry_index"},{"position":"position3"}),
    23: ({"object_id":"object_id","index":"geometry_index","vertices":"triangle3"},{"vertices":"triangle3"}),
    24: ({"object_id":"object_id","index":"geometry_index"},{"vertices":"triangle3"}),
    26: ({"rgb_permille":"color3"},{"material_id":"material_id"}),
    27: ({"material_id":"material_id","rgb_permille":"color3"},{"rgb_permille":"color3"}),
    28: ({"material_id":"material_id"},{"rgb_permille":"color3"}),
    29: ({"object_id":"object_id","material_id":"material_id"},{"material_id":"material_id"}),
    30: ({"object_id":"object_id"},{"material_id":"material_id"}),
    31: ({"object_id":"object_id","parameter":"animatable_parameter","frame":"animation_frame","value":"scalar_value"},{"parameter":"animatable_parameter","frame":"animation_frame","value":"scalar_value"}),
    32: ({"object_id":"object_id","parameter":"animatable_parameter","frame":"animation_frame"},{"parameter":"animatable_parameter","frame":"animation_frame","value":"scalar_value"}),
    33: ({},{"verified":"verified_true"}),
    34: ({},{"verified":"verified_true"}),
    35: ({},{"verified":"verified_true"}),
    36: ({"object_id":"object_id","width":"preview_dimension","height":"preview_dimension"},{"width":"preview_dimension","height":"preview_dimension","verified":"verified_true"}),
    48: ({"object_id":"object_id"},{"kind":"object_kind","parameters":"parameter_list","writable_parameters":"parameter_list"}),
    49: ({"material_id":"material_id"},{"material_id":"material_id","verified":"verified_true"}),
    50: ({"object_id":"object_id","material_id":"material_id"},{"material_id":"material_id","verified":"verified_true"}),
    51: ({"object_id":"object_id","parameter":"boolean_parameter","value":"boolean"},{"parameter":"boolean_parameter","value":"boolean"}),
    52: ({"object_id":"object_id","parameter":"boolean_parameter"},{"parameter":"boolean_parameter","value":"boolean"}),
    53: ({},{"verified":"verified_true"}),
}
# Native value = (wire integer - bias) / factor. Bounds are reviewed semantic
# units, not limits of the native SDK. Rotation is intentionally limited to
# avoid ambiguous HPB decompositions in the first isolated scene contract.
VECTOR_CODECS={
    "position3":{"minimum":-10000,"maximum":10000,"bias":10000,"factor":1},
    "size3":{"minimum":1,"maximum":10000,"bias":0,"factor":1},
    "rotation3":{"minimum":-1000,"maximum":1000,"bias":1000,"factor":1000},
    "scale3":{"minimum":100,"maximum":10000,"bias":0,"factor":1000},
    "color3":{"minimum":0,"maximum":1000,"bias":0,"factor":1000},
}
NATIVE_READBACKS={5:"GetRelPos",6:"GetRelPos",11:"GetAbsPos",12:"GetRelRot",13:"GetRelRot",14:"GetRelScale",15:"GetRelScale"}
NATIVE_SETTERS={5:"SetRelPos",12:"SetRelRot",14:"SetRelScale"}

# Reviewed selectors, not arbitrary resource IDs. The code generator emits
# actual SDK identifiers into the native parameter table.
SCALAR_PARAMETERS={
    "sphere.radius":{"selector":1,"object_kind":"sphere","object_symbol":"Osphere","sdk_symbol":"PRIM_SPHERE_RAD","native_type":"Float","minimum":1,"maximum":10000,"factor":1},
    "sphere.segments":{"selector":2,"object_kind":"sphere","object_symbol":"Osphere","sdk_symbol":"PRIM_SPHERE_SUB","native_type":"Int32","minimum":4,"maximum":128,"factor":1},
    "camera.focal_length":{"selector":3,"object_kind":"camera","object_symbol":"Ocamera","sdk_symbol":"CAMERA_FOCUS","native_type":"Float","minimum":15,"maximum":300,"factor":1},
    "light.intensity_permille":{"selector":4,"object_kind":"light","object_symbol":"Olight","sdk_symbol":"LIGHT_BRIGHTNESS","native_type":"Float","minimum":1,"maximum":1000,"factor":1000},
    "bend.strength_mrad":{"selector":6,"object_kind":"bend","object_symbol":"Obend","sdk_symbol":"BENDOBJECT_STRENGTH","native_type":"Float","minimum":1,"maximum":1000,"factor":1000},
    "extrude.offset":{"selector":5,"object_kind":"extrude","object_symbol":"Oextrude","sdk_symbol":"EXTRUDEOBJECT_EXTRUSIONOFFSET","native_type":"Float","minimum":1,"maximum":10000,"factor":1},
}

# Description access does not imply BaseContainer storage (notably lights).
# Raw GetInt32/GetFloat receivers are restricted independently of description
# parameters and still require a present entry with the exact native type.
CONTAINER_PARAMETERS=frozenset({"sphere.radius","sphere.segments"})

# A single reviewed description catalog includes the vector parameter as well.
PARAMETERS={**SCALAR_PARAMETERS,
    "cube.dimensions":{"selector":7,"object_kind":"cube","object_symbol":"Ocube",
                       "sdk_symbol":"PRIM_CUBE_LEN","native_type":"Vector","minimum":1,"maximum":10000,"factor":1},
    "cube.fillet":{"selector":8,"object_kind":"cube","object_symbol":"Ocube",
                   "sdk_symbol":"PRIM_CUBE_DOFILLET","native_type":"Bool","minimum":0,"maximum":1,"factor":1}}
BOOLEAN_PARAMETERS={k:p for k,p in PARAMETERS.items() if p["native_type"]=="Bool"}
DESCRIPTION_DTYPES={"Float":"DTYPE_REAL","Int32":"DTYPE_LONG","Vector":"DTYPE_VECTOR","Bool":"DTYPE_BOOL"}
def parameter_path(p):
    # Creator -1 matches the unique live creator, never a synthesized DescID.
    return p.get("path",[(p["sdk_symbol"],DESCRIPTION_DTYPES[p["native_type"]],-1)])
ANIMATABLE_PARAMETERS=("sphere.radius",)
TRANSACTION_WRITES=frozenset({4,5,7,12,14,16,17,19,20,21,23,26,27,29,31,49,50,51})
TRANSACTION_READS=frozenset({6,8,9,11,13,15,18,22,24,28,30,32})|frozenset(SCALAR_READS)|frozenset(NUMERIC_READS)|frozenset(RESOURCE_READS)|{48,52,53}

def scalar_parameter(selector):
    return next((p for p in SCALAR_PARAMETERS.values() if p["selector"]==selector),None)

def parameter_mask(kind):
    """Only reviewed selectors for the given object kind can be advertised."""
    return sum(1<<(p["selector"]-1) for p in PARAMETERS.values() if p["object_kind"]==kind)

def parameter_names(mask):
    return [name for name,p in sorted(PARAMETERS.items(),key=lambda item:item[1]["selector"])
            if mask & (1<<(p["selector"]-1))]

# Stable object-kind codes; geometry kinds require the sized allocation contract.
OBJECT_KINDS={"null":1,"cube":2,"sphere":3,"camera":4,"light":5,"extrude":6,"mesh":7,"spline":8,"bend":9}
ALLOCATABLE_KINDS={k:v for k,v in OBJECT_KINDS.items() if v<=6 or v==9}
GEOMETRY_MAX=16
def vector_codec(row):
    fields=[(name,kind) for name,kind in row["output_types"].items() if kind in VECTOR_CODECS]
    if not fields: return None
    if len(fields)!=1: raise ValueError("ambiguous vector codec")
    name,kind=fields[0]
    return name,VECTOR_CODECS[kind]

def reviewed_getter_contracts():
    """Derive the binding compiler's complete reviewed value surface from the Genome."""
    vector=[("BaseObject",method,"Vector","vec3",()) for method in dict.fromkeys(NATIVE_READBACKS.values())]
    scalar=[(cls,method,"Int32","i32",()) for _,cls,method,*_ in SCALAR_READS.values()]
    numeric=[(cls,method,ret,wire,("Int32",ret) if receiver=="container" else ())
             for _,cls,method,ret,wire,field,count,lo,hi,receiver in NUMERIC_READS.values()]
    return tuple(vector+scalar+numeric)

def setter_signature(method):
    # Documented 2027 BaseObject API: void SetRel*(const Vector&).
    if method not in NATIVE_SETTERS.values(): raise ValueError("unreviewed setter")
    return "BaseObject::"+method+"(const Vector&) -> void"

def contracts():
    out=[]
    for name,op,effect,methods,description in SPECS:
        row={"id":REGISTRY["key_for"]("scene.lab.v1:"+name),"name":name,"opcode":op,
             "effect":effect,"native_symbols":list(methods),"description":description,
             "review_scope":"isolated_scene_lab","runtime_enabled":False,"execution_strategy":"registered_command"}
        if op in SCALAR_READS:
            _,cls,method,kinds,lo,hi,field=SCALAR_READS[op]
            sig=REGISTRY["signature"](cls,method,"Int32",())
            ident=REGISTRY["key_for"](sig)
            row.update(id=ident,execution_strategy="generated_cpp",
                       related_signature_id=ident,native_readback_signature=sig,
                       native_scalar_read={"receiver":cls,"kinds":kinds,"minimum":lo,"maximum":hi,"field":field})
            # JSON manifests must roundtrip without tuple/list drift.
            if kinds is not None: row["native_scalar_read"]["kinds"]=list(kinds)
            inputs,outputs=({"object_id":"object_id"} if kinds is not None else {}),{field:"native_i32"}
        elif op in NUMERIC_READS:
            _,cls,method,ret,wire,field,count,lo,hi,receiver=NUMERIC_READS[op]
            args=("Int32",ret) if receiver=="container" else ()
            sig=REGISTRY["signature"](cls,method,ret,args)
            ident=REGISTRY["key_for"](sig)
            row.update(id=ident,execution_strategy="generated_cpp",related_signature_id=ident,
                       native_readback_signature=sig,
                       native_numeric_read={"receiver":receiver,"wire":wire,"field":field,
                                            "count":count,"minimum":lo,"maximum":hi})
            if receiver=="container":
                row["native_numeric_read"]["parameter_type"]=ret
                row["scalar_parameters"]={k:dict(v) for k,v in SCALAR_PARAMETERS.items()
                                          if k in CONTAINER_PARAMETERS and v["native_type"]==ret}
                inputs={"object_id":"object_id","parameter":"stored_parameter"}
            else:
                inputs=({"object_id":"object_id"} if receiver=="object" else {"frame":"animation_frame"})
            outputs={field:"native_numeric"}
        elif op in RESOURCE_READS:
            _,method=RESOURCE_READS[op]
            sig=REGISTRY["signature"]("BaseObject",method,"const BaseObject*",())
            ident=REGISTRY["key_for"](sig)
            row.update(id=ident,execution_strategy="generated_cpp",related_signature_id=ident,
                       native_readback_signature=sig,native_resource_read={"method":method,"ownership":"borrowed_managed_object"})
            inputs,outputs={"object_id":"object_id"},{"object_id":"root_or_object_id"}
        else:
            inputs,outputs=WIRE_CONTRACTS[op]
        row["input_types"]=dict(inputs)
        row["output_types"]=dict(outputs)
        if op==53:
            row["execution_strategy"]="reflection"
            row["reflection_member"]={"member":"IsPure","enclosing":"net.maxon.reflection.interface.function",
                                      "kind":"const_instance_function","return_type":"Bool","arguments":[],
                                      "receiver":"borrowed_sdk_function_metadata","verification":"direct_sdk_readback"}
        if op in (7,8,17,18,48,51,52):
            row["execution_strategy"]="dynamic_parameter"
            row["native_symbols"]=sorted(set(row["native_symbols"])|{"GetDescription","GetNext"})
        if op in (17,18,31,32):
            row["scalar_parameters"]={k:dict(v) for k,v in SCALAR_PARAMETERS.items() if op in (17,18) or k in ANIMATABLE_PARAMETERS}
        if op in (7,8,17,18,31,32,48,51,52):
            names=("cube.dimensions",) if op in (7,8) else tuple(PARAMETERS) if op==48 else tuple(BOOLEAN_PARAMETERS) if op in (51,52) else tuple(row["scalar_parameters"])
            row["parameter_names"]=list(names)
        policy={4:("object","allocate_insert"),19:("object","allocate_insert"),20:("object","allocate_insert"),
                26:("material","allocate_insert"),16:("object","delete_subtree"),49:("material","delete_unassigned"),
                29:("material","attach_reference"),50:("material","detach_reference")}
        if op in policy:
            resource,action=policy[op]
            row["resource_policy"]={"resource":resource,"action":action,"scope":"session","undoable":True}
        if op in RESOURCE_FACTORIES:
            row["ownership_contract"]=dict(RESOURCE_FACTORIES[op])
        if op in (33,34,35):
            row["transaction_write_opcodes"]=sorted(TRANSACTION_WRITES)
            row["transaction_read_opcodes"]=sorted(TRANSACTION_READS)
        if op==36:
            row["host_api_symbols"]=["c4d.documents.RenderDocument","c4d.bitmaps.AllocateRenderBitmap","c4d.bitmaps.BaseBitmap.Save"]
            row["host_api_verification"]="live_nonuniform_png_required"
        if name=="save_scene":
            # Persistence is performed by the trusted Python host adapter, not a native C++ call.
            row["host_api_symbols"]=["c4d.documents.SaveDocument","c4d.documents.LoadDocument"]
            row["host_api_verification"]="live_save_reopen_required"
        if op in NATIVE_READBACKS:
            sig=REGISTRY["signature"]("BaseObject",NATIVE_READBACKS[op],"Vector",())
            row["related_signature_id"]=REGISTRY["key_for"](sig)
            row["native_readback_signature"]=sig
            if effect=="read":
                row.update(id=row["related_signature_id"],execution_strategy="generated_cpp")
        if op in NATIVE_SETTERS:
            sig=setter_signature(NATIVE_SETTERS[op])
            row["native_setter_signature"]=sig
            row["native_setter_signature_id"]=REGISTRY["key_for"](sig)
            row.update(id=row["native_setter_signature_id"],execution_strategy="generated_cpp")
        out.append(row)
    return out

def discovered_symbols(records):
    wanted={m for _,_,_,methods,_ in SPECS for m in methods}
    seen=set()
    pattern=re.compile(r"(?:[A-Za-z_][A-Za-z0-9_]*::)*("+"|".join(sorted(wanted))+r")(?:\s*\(.*)?",re.DOTALL)
    for record in records:
        header=record["header"]
        cinema="cinema.framework" in header.split("/")
        reflection="core.framework" in header.split("/") and header.endswith("/reflectionbase.h")
        if not cinema and not reflection: continue
        for symbol in record["symbols"]:
            if symbol["kind"] not in ("function_declarator","function_definition"): continue
            # The inventory stores the named declarator child: often a bare
            # identifier, not a complete signature with parentheses.
            match=pattern.fullmatch(symbol["label"].strip())
            if match:
                name=match.group(1)
                if name in {"IsPure","Invoke"}:
                    if reflection: seen.add(name)
                elif cinema: seen.add(name)
    return seen

def build(records,sdk_hash):
    if not isinstance(sdk_hash,str) or not re.fullmatch("[0-9a-f]{64}",sdk_hash): raise ValueError("SDK digest required")
    seen=discovered_symbols(records)
    rows=contracts()
    for row in rows:
        row["syntax_symbols_observed"]=all(s in seen for s in row["native_symbols"]) if row["native_symbols"] else None
    return {"schema_version":1,"evidence":"scene_reviewed_contracts_sdk_syntax",
            "sdk_archive_sha256":sdk_hash,"runtime_enabled":False,"capabilities":rows}

def lab_catalog(manifest=None):
    rows=contracts()
    if manifest is None: return rows # explicitly license-free fixture only
    if not isinstance(manifest,dict) or manifest.get("evidence")!="scene_reviewed_contracts_sdk_syntax" or manifest.get("runtime_enabled") is not False:
        raise ValueError("invalid scene catalog")
    if not re.fullmatch("[0-9a-f]{64}",str(manifest.get("sdk_archive_sha256",""))): raise ValueError("invalid SDK fingerprint")
    observed=manifest.get("capabilities")
    if observed!=[{**row,"syntax_symbols_observed":True if row["native_symbols"] else None} for row in rows]:
        raise ValueError("reviewed SDK symbols incomplete or catalog changed")
    return observed

def load_manifest(path,archive=None):
    if not path: raise ValueError("scene catalog required before native execution")
    with Path(path).open("rb") as f:
        data=f.read(131073)
    if len(data)>131072: raise ValueError("scene catalog too large")
    manifest=json.loads(data.decode("utf-8-sig"))
    if manifest is None: raise ValueError("scene catalog must be a manifest")
    lab_catalog(manifest)
    if archive:
        with Path(archive).open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
        if digest!=manifest["sdk_archive_sha256"]: raise ValueError("scene catalog SDK mismatch")
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--index",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    with a.archive.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    manifest=build(json.loads(a.index.read_text(encoding="utf-8")),digest)
    # Report only our reviewed symbol labels, never private SDK declarations.
    seen=discovered_symbols(json.loads(a.index.read_text(encoding="utf-8")))
    missing={row["name"]:[name for name in row["native_symbols"] if name not in seen]
             for row in manifest["capabilities"] if row["syntax_symbols_observed"] is False}
    if missing:
        print(json.dumps({"missing_reviewed_symbol_hints":missing},sort_keys=True),flush=True)
    lab_catalog(manifest)
    a.out.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps({"evidence":manifest["evidence"],"contracts":len(manifest["capabilities"]),
                      "runtime_enabled":False,"sdk_archive_sha256":digest}))
if __name__=="__main__": main()
