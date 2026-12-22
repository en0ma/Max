"""External document scope through the same four MCP tools and OB03 transport."""
import math
import re
from capability_registry.external import OBJECT_TYPES, rows
from capability_registry.parameter_symbols import OBJECT_SYMBOLS,TAG_SYMBOLS
from capability_registry.modeling_commands import (
    COMMANDS, COMPONENT_MODES, ENUM_VALUES, MAX_INDEX, SELECTION_POSTS, request as modeling_request,
)
from host.cinema4d.native_wire import BULK_LIMIT,IndexBufferArgument,RealBufferArgument
from host.cinema4d.native_wire import ResourceArgument,ResourceArrayArgument,Int64Argument,TimeArgument,Utf8Argument,FlaggedLinksArgument,valid_time,text_bytes,utf8_bytes
from host.cinema4d.native_checkpoints import digest
from host.cinema4d.property_metadata import decode_metadata
from host.cinema4d import description_pages,curve_values
from capability_registry.scene_catalog import SCENE_LIMIT
from host.cinema4d.contextual_session import DOCUMENT

PARAMETER_TYPES={"bool":{"type":"boolean"},"int32":{"type":"integer","minimum":-2147483648,"maximum":2147483647},"real":{"type":"number","minimum":-1e12,"maximum":1e12},"vector":{"type":"array","items":{"type":"number","minimum":-1e12,"maximum":1e12},"minItems":3,"maxItems":3},"text":{"type":"string","maxLength":94}}
PARAMETER_TYPES.update({"shader_link":{"type":"string"},"link":{"type":["string","null"]},"int64":{"type":"string","pattern":"^-?(0|[1-9][0-9]{0,18})$"},
    "matrix":{"type":"array","items":{"type":"number","minimum":-1e12,"maximum":1e12},"minItems":12,"maxItems":12},
    "time":{"type":"object","properties":{"numerator":{"type":"integer","minimum":-(2**53-1),"maximum":2**53-1},"denominator":{"type":"integer","minimum":1,"maximum":2**53-1}},"required":["numerator","denominator"],"additionalProperties":False}})
PARAMETER_TYPES["flagged_links"]={"type":"object","properties":{
    "flag_count":{"type":"integer","minimum":0,"maximum":32},
    "default_flags":{"type":"integer","minimum":-2147483648,"maximum":2147483647},
    "items":{"type":"array","maxItems":8,"items":{"type":"object","properties":{
        "receiver_id":{"type":"string"},"flags":{"type":"integer","minimum":-2147483648,"maximum":2147483647}},
        "required":["receiver_id","flags"],"additionalProperties":False}}},
    "required":["flag_count","default_flags","items"],"additionalProperties":False}
PARAMETER_VALUE={"oneOf":[{"type":"object","properties":{"kind":{"const":kind},"value":schema},"required":["kind","value"],"additionalProperties":False} for kind,schema in PARAMETER_TYPES.items()]}
PATH=r"-?[0-9]+:-?[0-9]+:-?[0-9]+(?:/-?[0-9]+:-?[0-9]+:-?[0-9]+){0,15}"
MODELING_FIELDS=("BENDOBJECT_STRENGTH","ID_REMESH_GUIDE_SPLINES","ID_REMESHALGORITHM")
IDENT=r"ident:[A-Za-z_][A-Za-z0-9_]{0,87}"
DESCRIPTION_LIMIT=4096
ARG={"key_frame":{"type":"integer","minimum":0,"maximum":1000000},"description_message":{"type":"string","const":"MSG_DESCRIPTION_COMMAND"},"plugin_family":{"type":"integer","enum":[0,1,2,3],"description":"0=object, 1=material, 2=tag, 3=shader"},"plugin_index":{"type":"integer","minimum":0,"maximum":65535},
     "object_type":{"oneOf":[{"type":"integer","minimum":1,"maximum":2147483647},{"type":"string","enum":list(OBJECT_TYPES)}]},
     "matrix":PARAMETER_TYPES["matrix"],
     "bool":PARAMETER_TYPES["bool"],"int32":PARAMETER_TYPES["int32"],
     "instance_index":{"type":"integer","minimum":0,"maximum":174761},
     "positive_int32":{"type":"integer","minimum":1,"maximum":2147483647},
     "shader_ref":{"type":"string"},"shader_or_null":{"type":["string","null"]},"tag_or_null":{"type":["string","null"]},"detached_ref":{"type":"string"},"element_or_null":{"type":["string","null"]},"text":{"type":"string","maxLength":94,"pattern":"^[ -~]*$"},"true":{"type":"boolean","const":True},
     "vector":{"type":"array","items":{"type":"number","minimum":-1e7,"maximum":1e7},"minItems":3,"maxItems":3},
     "seconds":{"type":"number","minimum":0,"maximum":3600},
     "real":{"type":"number","minimum":-1e9,"maximum":1e9},"index":{"type":"integer","minimum":0,"maximum":511},
     "port_dir":{"type":"integer","enum":[0,1],"description":"0=input, 1=output"},
     "graph_ref":{"type":"string"},"wire_mode":{"type":"integer","enum":[0,1,2,3],"description":"Value wire priority 0 default, 1 minimum, 2 normal, 3 maximum"},
     "false":{"type":"boolean","const":False},"null":{"type":"null"},
     "evaluation_flags":{"type":"integer","enum":[0,1],"description":"0=NONE, 1=INTERNALRENDERER"},
     "sdk_id":{"type":"string","minLength":1,"maxLength":94,"pattern":"^[A-Za-z0-9._@-]+$"},
     "take_index":{"type":"integer","minimum":0,"maximum":1023},
     "asset_index":{"type":"integer","minimum":0,"maximum":65535},
     "graph_array":{"type":"array","minItems":1,"maxItems":16,"uniqueItems":True,"items":{"type":"string"}},
     "description_index":{"oneOf":[{"type":"integer","minimum":0,"maximum":DESCRIPTION_LIMIT-1},{"type":"string","enum":list(MODELING_FIELDS)},
         {"type":"string","pattern":"^"+IDENT+"$"},
         {"type":"object","properties":{"identifier_at":{"type":"integer","minimum":0,"maximum":DESCRIPTION_LIMIT-1}},
          "required":["identifier_at"],"additionalProperties":False}]},"none_flags":{"type":"integer","const":0},
     "desc_path":{"type":"string","maxLength":94,"pattern":"^"+PATH+"$"},"parameter_value":PARAMETER_VALUE}
ARG["read_desc_path"]={"oneOf":[ARG["desc_path"],{"type":"string","enum":["MULTIPASSOBJECT_TYPE"]}]}
INDEX = {"type":"integer","minimum":0,"maximum":MAX_INDEX}
PAGE_MODES=(*COMPONENT_MODES,"hidden_polygon","hidden_point","phong_break")
COMPONENT = {"type":"string","enum":list(COMPONENT_MODES)}
SELECTION = {"type":"array","items":INDEX,"maxItems":BULK_LIMIT,"uniqueItems":True}
PAGED_SELECTION = {"type":"object","properties":{
    "count":{"type":"integer","minimum":BULK_LIMIT+1,"maximum":MAX_INDEX},"mode":COMPONENT},
    "required":["count","mode"],"additionalProperties":False}
ARG["description_index"]["oneOf"].append({"type":"object","properties":{"metadata":ARG["desc_path"]},
    "required":["metadata"],"additionalProperties":False})
ARG["description_index"]["oneOf"].extend(description_pages.schema(ARG["desc_path"]))
ARG["track_path"]={"oneOf":[ARG["desc_path"],{"type":"object","properties":{
    "path":ARG["desc_path"],"component":{"type":"string","enum":["x","y","z","r","g","b"]}},
    "required":["path","component"],"additionalProperties":False}]}
ARG.update({"point_loop":{**SELECTION,"minItems":3},"component_mode":{"type":"string","enum":list(PAGE_MODES)},"selection_page_size":{"type":"integer","minimum":1,"maximum":BULK_LIMIT-1}})
PROJECTIONS=("TEXTURETAG_PROJECTION_FLAT","TEXTURETAG_PROJECTION_CUBIC",
             "TEXTURETAG_PROJECTION_CYLINDRICAL","TEXTURETAG_PROJECTION_SPHERICAL")
ARG.update({"texture_projection":{"type":"string","enum":list(PROJECTIONS)},
            "projection_scale":{"type":"array","minItems":3,"maxItems":3,
                                "items":{"type":"number","minimum":1e-6,"maximum":1e7}}})
ARG.update({"mesh_offset":INDEX,"mesh_slice_count":{"type":"integer","minimum":1,"maximum":4096}})
SPLINE_TYPES=("LINEAR","CUBIC","AKIMA","BSPLINE","BEZIER")
SPLINE_XYZ={"type":"array","minItems":6,"maxItems":4095,"items":{"type":"number","minimum":-1e7,"maximum":1e7}}
SPLINE_PROFILE={"type":"object","additionalProperties":False,"required":["points","segments"],
    "properties":{"points":SPLINE_XYZ,
        "segments":{"type":"array","minItems":1,"maxItems":682,"items":{
            "type":"object","additionalProperties":False,"required":["count","closed"],
            "properties":{"count":{"type":"integer","minimum":2,"maximum":1365},"closed":{"type":"boolean"}}}},
        "handles":{**SPLINE_XYZ,"minItems":12,"maxItems":4092}}}
ARG.update({"spline_points":{"oneOf":[SPLINE_XYZ,SPLINE_PROFILE]},
            "spline_type":{"type":"string","enum":list(SPLINE_TYPES)}})
TAG_ARRAYS={f"mesh_{family}_{action}" for family in ("normal","weight","uv") for action in ("slice","write")}
ATTRIBUTE_WRITES={"mesh_normal_write":("normal_corners",12),"spline_segment_write":("segment_pairs",2),"spline_tangent_write":("tangents",6),
                  "mesh_uv_write":("uv_corners",12),"mesh_weight_write":("weights",1)}
for name,width in ATTRIBUTE_WRITES.values():
    bounds={"segment_pairs":{"type":"integer","minimum":0,"maximum":MAX_INDEX},
            "weights":{"type":"number","minimum":0,"maximum":1}}
    ARG[name]={"type":"array","minItems":width,"maxItems":BULK_LIMIT//width*width,
               "items":bounds.get(name,{"type":"number","minimum":-1e7,"maximum":1e7})}

def attribute_write(method,offset,values):
    name,width=ATTRIBUTE_WRITES[method]
    if (type(offset) is not int or offset<0 or type(values) is not list or not 0<len(values)<=BULK_LIMIT
            or len(values)%width or offset+len(values)//width>MAX_INDEX):raise ValueError("attribute slice")
    if name=="segment_pairs":
        if any(type(x) is not int for x in values) or any(closed not in (0,1) or not 2+closed<=count<=MAX_INDEX
                for count,closed in zip(values[::2],values[1::2])):raise ValueError("segment count and closure")
        return [offset,IndexBufferArgument(tuple(values))]
    lo,hi=(0,1) if name=="weights" else (-1e7,1e7)
    if any(type(x) not in (int,float) or not lo<=x<=hi for x in values):raise ValueError("attribute value")
    if name=="normal_corners" and any(abs(math.hypot(*values[i:i+3])-1)>1e-4 for i in range(0,len(values),3)):
        raise ValueError("expected unit corner normals")
    return [offset,RealBufferArgument(tuple(map(float,values)))]

ARG.update({"mesh_write_coordinates":{"type":"array","minItems":3,"maxItems":4095,"items":{"type":"number","minimum":-1e7,"maximum":1e7}}})
MESH_BUDGET = 2*1024*1024
MAX_POINTS = (MESH_BUDGET-17)//3
MAX_FACES = (MESH_BUDGET-20)//6
POINTS_PER_FRAME = BULK_LIMIT//3
FACES_PER_FRAME = BULK_LIMIT//4
ARG.update({"mesh_points":{"type":"integer","minimum":3,"maximum":MAX_POINTS},
    "mesh_faces":{"type":"integer","minimum":1,"maximum":MAX_FACES},
    "mesh_coordinates":{"type":"array","minItems":9,"maxItems":3*MAX_POINTS,"items":{"type":"number","minimum":-1e7,"maximum":1e7}},
    "mesh_indices":{"type":"array","minItems":4,"maxItems":4*MAX_FACES,"items":{"type":"integer","minimum":0,"maximum":MAX_POINTS-1}}})
ARG.update({"modeling_symbol":{"type":"string","enum":list(COMMANDS)},
    "modeling_mode":{"type":"string","enum":["all",*COMPONENT_MODES]},
    "modeling_selection":{"oneOf":[SELECTION,{"const":"current"}]},
    "modeling_settings":{"type":"object","additionalProperties":{"anyOf":[{"type":["boolean","integer","number","string"]},{"type":"array","minItems":3,"maxItems":3,"items":{"type":"number"}},
        {"type":"array","maxItems":32,"items":{"type":"array","minItems":2,"maxItems":2,
            "items":{"type":"number","minimum":0,"maximum":1}}}]}}})
RESULT={"plugin_type":{"type":["integer","null"]},"description":description_pages.output_schema(ARG["desc_path"]),
        "parameter_value":PARAMETER_VALUE,"optional_text":{"type":["string","null"]},"text":{"type":"string"},"int32":{"type":"integer"},"resource":{"type":["string","null"]},
        "void":{"type":"null"},"vector":{"type":"array","items":{"type":"number"},"minItems":3,"maxItems":3},
        "seconds":{"type":"number"},"real":{"type":"number"},"bool":{"type":"boolean"},
        "real_buffer":{"type":"array","items":{"type":"number"},"maxItems":4096},
        "index_buffer":{"type":"array","items":INDEX,"maxItems":BULK_LIMIT}}
ARG["channel"]={"type":"string","enum":["CHANNEL_COLOR", "CHANNEL_DIFFUSION", "CHANNEL_LUMINANCE", "CHANNEL_TRANSPARENCY", "CHANNEL_REFLECTION", "CHANNEL_ENVIRONMENT", "CHANNEL_FOG", "CHANNEL_BUMP", "CHANNEL_NORMAL", "CHANNEL_ALPHA", "CHANNEL_GLOW", "CHANNEL_DISPLACEMENT"]}
ARG["mo_index"]={"type":"integer","minimum":0,"maximum":255}
MOTION_WIDTH={}
ARG["mo_matrix"]={"type":"string","enum":["MODATA_MATRIX", "MODATA_LASTMAT", "MODATA_STARTMAT"]}
MOTION_WIDTH["mo_matrix"]=12
ARG["mo_vector"]={"type":"string","enum":["MODATA_COLOR", "MODATA_SIZE", "MODATA_UVW"]}
MOTION_WIDTH["mo_vector"]=3
ARG["mo_real"]={"type":"string","enum":["MODATA_WEIGHT", "MODATA_CLONE", "MODATA_TIME", "MODATA_FALLOFF_WGT", "MODATA_GROWTH"]}
MOTION_WIDTH["mo_real"]=1
ARG["mo_long"]={"type":"string","enum":["MODATA_FLAGS", "MODATA_ALT_INDEX"]}
MOTION_WIDTH["mo_long"]=1
ARG["material_type"]={"oneOf":[ARG["positive_int32"],{"const":"Mmaterial"}]}
ARG["tag_type"]={"oneOf":[ARG["positive_int32"],{"enum":["Tweights","Trigidbody","Ttexture","Tcaconstraint","Tcaik","Tphong"]}]}
ARG["node_asset_index"]={"oneOf":[ARG["asset_index"],curve_values.record(version=ARG["asset_index"])]}
ARG["pass_layer_type"]={"type":"string","enum":["VPBUFFER_REFLECTION_LAYER","VPBUFFER_SPECULAR_LAYER"]}
ARG["blend_channel"]={"type":"string","enum":["MULTIPASSOBJECT_DIFFUSE","MULTIPASSOBJECT_SHADOW"]}
ARG["pass_type"]={"type":"string","enum":["VPBUFFER_BLEND","VPBUFFER_MAT_NORMAL","VPBUFFER_MAT_UV","VPBUFFER_MOTIONVECTOR","VPBUFFER_RGBA","VPBUFFER_ALPHA","VPBUFFER_DEPTH","VPBUFFER_DIFFUSE","VPBUFFER_SPECULAR","VPBUFFER_SHADOW","VPBUFFER_REFLECTION_FOLDER","VPBUFFER_SPECULAR_FOLDER"]}
ARG.update(joint_index={"type":"integer","minimum":0,"maximum":1023},point_index=INDEX,
           joint_ref={"type":"string"},weight={"type":"number","minimum":0,"maximum":1})
ARG["graph_int64"]=PARAMETER_TYPES["int64"]
RESULT["int64"]=PARAMETER_TYPES["int64"]
RESULT["sdk_id"]=ARG["sdk_id"]
ARG["field_offset"]={"type":"integer","minimum":0,"maximum":1024}
ARG["field_count"]={"type":"integer","minimum":1,"maximum":128}
field_row=curve_values.record(index=ARG["field_offset"],parent={"type":["integer","null"]},
    branch={"enum":["root","child","mask"]},sibling=ARG["field_offset"],type=ARG["positive_int32"],
    has_mask={"type":"boolean"},flags=ARG["int32"],channels=ARG["int32"],strength={"type":"number"},blending_mode=ARG["int32"],
    linked={"type":["string","null"]},secondary_type=ARG["int32"])
RESULT["field_page"]=curve_values.record(count=ARG["field_offset"],offset=ARG["field_offset"],flags=ARG["int32"],
    layers={"type":"array","maxItems":128,"items":field_row})
ARG["field_prior"]=RESULT["field_page"]
ARG["field_folder_request"]={"oneOf":[ARG["field_prior"],curve_values.record(parent=ARG["field_offset"],prior=ARG["field_prior"])]}
ARG["field_object_layer_request"]=curve_values.record(target={"type":"string"},prior=ARG["field_folder_request"])
ARG["field_blend"]={"enum":["normal","multiply","add","screen","overlay","min","max","subtract","clip"]}
ARG["field_channel"]={"enum":["enable","value","color"]}
ARG["joint_rest"]={"type":"array","minItems":49,"maxItems":49,"items":PARAMETER_TYPES["real"]|{"minimum":-1e12,"maximum":1e12},
                   "description":"Bone global, bone inverse, joint global, joint inverse matrices, then bone length. Each matrix is offset, v1, v2, v3."}
RESULT["joint_rest"]=ARG["joint_rest"]
ARG["joint_map_offset"]=INDEX
ARG["joint_map_count"]={"type":"integer","minimum":1,"maximum":BULK_LIMIT-2}
ARG["sparse_count"]={"type":"integer","minimum":1,"maximum":2046}
RESULT["sparse_weights"]=curve_values.record(count=INDEX,offset=INDEX,points=INDEX,
    entries={"type":"array","maxItems":2046,"items":curve_values.record(point=INDEX,weight=ARG["weight"])})
RESULT["joint_map_page"]=curve_values.record(count=INDEX,offset=ARG["joint_map_offset"],
    weights={"type":"array","maxItems":BULK_LIMIT-2,"items":ARG["weight"]})
map_array={"type":"array","minItems":1,"maxItems":2048,"items":ARG["weight"]}
ARG["joint_maps"]=curve_values.record(joints={"type":"array","minItems":1,"maxItems":1024,"uniqueItems":True,"items":ARG["joint_ref"]},
    total_points={"type":"integer","minimum":1,"maximum":524288},joint_index={"type":"integer","minimum":0,"maximum":1023},
    offset=ARG["joint_map_offset"],before=map_array,after=map_array)
ARG["joint_maps"]["properties"]["normalize"]={"type":"boolean","default":False}
for name,width,limit in (("instance_colors",3,2046),("instance_matrices",12,2040)):
    ARG[name]={"type":"array","items":{"type":"number","minimum":0 if width==3 else -1e12,
                                     "maximum":1 if width==3 else 1e12},"maxItems":limit}
ARG["snapshot_count"]={"type":"integer","minimum":1,"maximum":454}
cache_path={"type":"array","minItems":1,"maxItems":32,"items":{"type":"integer","minimum":0,"maximum":255}}
ARG["cache_request"]={"oneOf":[ARG["snapshot_count"],curve_values.record(faces=ARG["snapshot_count"]),
    curve_values.record(path=cache_path,faces=ARG["snapshot_count"]),curve_values.record(path=cache_path,points=ARG["snapshot_count"]),curve_values.record(tree=ARG["snapshot_count"]),
    curve_values.record(transforms={"type":"integer","minimum":1,"maximum":240})]}
snapshot_xyz={"type":"array","items":{"type":"number"},"maxItems":1362}
cache_node=curve_values.record(index=INDEX,parent={"type":["integer","null"]},sibling=INDEX,type=ARG["positive_int32"],point_count={"type":["integer","null"]},face_count={"type":["integer","null"]})
RESULT["cache_page"]={"oneOf":[{"type":"null"},curve_values.record(frame=INDEX,fps=INDEX,count=INDEX,offset=INDEX,points=snapshot_xyz),
    curve_values.record(frame=INDEX,fps=INDEX,count=INDEX,offset=INDEX,point_count=INDEX,
                        faces={"type":"array","items":INDEX,"maxItems":1816}),
    curve_values.record(frame=INDEX,fps=INDEX,count=INDEX,offset=INDEX,nodes={"type":"array","maxItems":454,"items":cache_node})]}
RESULT["cache_page"]["oneOf"].append(curve_values.record(frame=INDEX,fps=INDEX,count=INDEX,offset=INDEX,
    transforms={"type":"array","maxItems":240,"items":curve_values.record(**cache_node["properties"],local_matrix=PARAMETER_TYPES["matrix"])}))
RESULT["pla_page"]=curve_values.record(time=PARAMETER_TYPES["time"],count=INDEX,offset=INDEX,points=snapshot_xyz,
    handles={"type":"array","items":{"type":"number"},"maxItems":2724})
RESULT["matrix"]=PARAMETER_TYPES["matrix"]
RESULT["selection_page"]={"type":"object","properties":{"count":INDEX,"indices":{**SELECTION,"maxItems":BULK_LIMIT-1}},
                          "required":["count","indices"],"additionalProperties":False}

RESULT["modeling_description"]={"type":"object","properties":{"registered_description_loaded":{"type":"boolean"},"description_source":{"enum":["tool_plugin","registered_resource"]},"settings":{"type":"array","items":{"type":"object","properties":{"symbol":{"type":"string"},"type_status":{"enum":["missing","matches","mismatch"]},"hidden":{"type":["boolean","null"]},"editable":{"type":["boolean","null"]},"choices_match":{"type":["boolean","null"]}},"required":["symbol","type_status","hidden","editable","choices_match"],"additionalProperties":False}}},"required":["registered_description_loaded","settings"],"additionalProperties":False}

curve_values.schemas(ARG,RESULT,PARAMETER_TYPES["time"])
CONTAINER=curve_values.record(id={"type":"integer"},entries={"type":"array","maxItems":256,
    "items":curve_values.record(id={"type":"integer"},kind={"type":"string"},value={})})
RESULT["parameter_value"]={"oneOf":[PARAMETER_VALUE,curve_values.record(kind={"const":"filename"},value={"type":"string","maxLength":94}),curve_values.record(kind={"const":"container"},value=CONTAINER)]}
PATCH_TYPES=("int32","int64","real","time","vector","matrix","text")
ARG["parameter_value"]={"oneOf":[PARAMETER_VALUE,curve_values.record(kind={"const":"container_edit"},value=curve_values.record(
    before=CONTAINER,indices={"type":"array","minItems":1,"maxItems":3,"items":{"type":"integer","minimum":0,"maximum":255}},
    after={"oneOf":[curve_values.record(kind={"const":k},value=PARAMETER_TYPES[k]) for k in PATCH_TYPES]}))]}
ARG["parameter_value"]["oneOf"].append(curve_values.record(kind={"const":"constraint_link_edit"},
    value=curve_values.record(before=ARG["element_or_null"],after=ARG["element_or_null"])))
def target_prior_schema(target):
    row=curve_values.record(target=target,weight={'type':'number','minimum':0,'maximum':1},
                            flags={'type':'array','items':{'type':'boolean'},'maxItems':16})
    row['properties']['fields']={'type':'array','maxItems':8,'items':{'oneOf':[
        curve_values.record(path={'type':'string','pattern':rf'^-?[0-9]+:{dtype}:-?[0-9]+$','maxLength':94},
                            kind={'const':kind},value=PARAMETER_TYPES[kind])
        for kind,dtype in (('int32',15),('vector',23))]}}
    return {'type':'array','minItems':2,'maxItems':16,'items':row}


def target_payload(prior):
    # Existing weight/flag frames remain byte-identical. Extended rows
    # include each path and explicit row boundaries in the numeric buffer.
    extended=any(row.get('fields') for row in prior)
    values=[-1.] if extended else []
    for row in prior:
        fields=row.get('fields',[])
        if type(fields) is not list or len(fields)>8:raise ValueError('target field count')
        if extended:values.extend((len(row['flags']),len(fields)))
        values.extend((row['weight'],*row['flags']))
        seen=set()
        for field in fields:
            if type(field) is not dict or field.keys()!={'path','kind','value'}:raise ValueError('target field shape')
            path,kind,value=field['path'],field['kind'],field['value']
            if type(path) is not str or len(path)>94 or not re.fullmatch(r'-?[0-9]+:(15|23):-?[0-9]+',path):
                raise ValueError('target field path')
            parts=tuple(map(int,path.split(':')))
            if parts in seen or any(not -2**31<=x<2**31 for x in parts) or path!=':'.join(map(str,parts)):
                raise ValueError('duplicate or invalid target field path')
            seen.add(parts)
            values.extend(parts)
            if parts[1]==15 and kind=='int32' and type(value) is int and -2**31<=value<2**31:
                values.append(value)
            elif (parts[1]==23 and kind=='vector' and type(value) is list and len(value)==3 and
                  all(type(x) in (float,int) and -1e12<=x<=1e12 for x in value)):
                values.extend(value)
            else:raise ValueError('typed target field required')
    return RealBufferArgument(tuple(map(float,values)))


ARG['parameter_value']['oneOf'].append(curve_values.record(kind={'const':'constraint_reorder'},value=curve_values.record(
    before=target_prior_schema({"type":"string"}),
    order={'type':'array','minItems':2,'maxItems':16,'items':{'type':'integer','minimum':0,'maximum':15},'uniqueItems':True})))
ARG["parameter_value"]["oneOf"].append(curve_values.record(kind={"const":"enum_symbol"},value={"enum":list(OBJECT_SYMBOLS)}))
TAG_SCALAR_TYPES=("bool","real","vector","int32")
TAG_SCALAR={"oneOf":[curve_values.record(kind={"const":kind},value=PARAMETER_TYPES[kind]) for kind in TAG_SCALAR_TYPES]}
ARG["parameter_value"]["oneOf"].append(curve_values.record(kind={"const":"tag_parameter_edit"},
    value=curve_values.record(before=TAG_SCALAR,after={"oneOf":[*TAG_SCALAR['oneOf'],curve_values.record(kind={"const":"enum_symbol"},value={"enum":list(TAG_SYMBOLS)})]})))
EDITOR_CAMERA=0x1fffffff
ARG['description_button']={'oneOf':[ARG['desc_path'],curve_values.record(action={'enum':['constraint_add_target','constraint_remove_target']},path=ARG['desc_path']),
    curve_values.record(action={'const':'constraint_delete_target'},path=ARG['desc_path'],before=target_prior_schema(ARG['element_or_null']),index={'type':'integer','minimum':0,'maximum':15})]}
ARG["take_target"]=ARG["element_or_null"]
RESULT["take_info"]={"oneOf":[{"type":"null"},curve_values.record(index=ARG["take_index"],
    parent={"type":["integer","null"],"minimum":0,"maximum":1023},name={"type":["string","null"]},current={"type":"boolean"})]}
RESULT["effective_camera"]=curve_values.record(camera={"type":"string"},source_take=ARG["take_index"])
SLICE_WIDTH={"instance_colors":3,"instance_local_slice":12,"instance_original_slice":12,"instance_deformed_slice":12,"instance_matrix_slice":12,"mesh_normal_slice":12,"mesh_weight_slice":1,"spline_segment_slice":2,"spline_tangent_slice":6,"mesh_point_slice":3,"mesh_face_slice":4,"mesh_group_slice":1,"mesh_uv_slice":12}

TRACK_PARENTS=("first_track","alloc_track","insert_track")

class ExternalSession:
    def __init__(self,worker):
        self.worker=worker;self.scene=self;self.namespace=worker.namespace
        self.closed=False;self.evaluated=False;self.cache_changed=False;self.rows={}
        for row in rows():
            if (row["method"]=="get_graph" or row["method"].startswith("graph_")) and not getattr(worker,"graph_available",False):continue
            receiver={"type":"string","const":self.namespace+":document"} if row["receiver"]=="document" else {
                "type":"string","pattern":"^"+self.namespace+r":e[1-9][0-9]{0,3}$"}
            if row["receiver"] in ("graph","graph_node"):receiver={"type":"string","pattern":"^"+self.namespace+r":g[0-9]{10}$"}
            if row["receiver"]=="detached_shader":receiver={"type":"string","pattern":"^"+self.namespace+r":d[0-9]{10}$"}
            if row["receiver"]=="tag":receiver={"type":"string","pattern":"^"+self.namespace+r":t[0-9]{9}$"}
            if row["receiver"] in ("shader","track"):receiver={"type":"string","pattern":"^"+self.namespace+(":s" if row["receiver"]=="shader" else ":a")+r"[0-9]{9}$"}
            if row["method"] in ("get_type","description_at","parameter_get"):receiver={"type":"string","pattern":"^"+self.namespace+r":(e[1-9][0-9]{0,3}|[tsa][0-9]{9})$"}
            if row["method"]=="parameter_set":receiver={"type":"string","pattern":"^"+self.namespace+r":(e[1-9][0-9]{0,3}|t[0-9]{9})$"}
            if row["receiver"]=="render":receiver={"type":"string","pattern":"^"+self.namespace+r":r[0-9]{9}$"}
            if row["method"] in ("description_at","parameter_get","parameter_set"):
                receiver={"oneOf":[receiver,{"type":"string","pattern":"^"+self.namespace+r":r[0-9]{9}$"}]}
            if row["method"] in TAG_ARRAYS:
                receiver={"type":"string","pattern":"^"+self.namespace+r":(e[1-9][0-9]{0,3}|t[0-9]{9})$"}
            if row["method"] in TRACK_PARENTS:
                receiver={"type":"string","pattern":"^"+self.namespace+r":(e[1-9][0-9]{0,3}|[ts][0-9]{9})$"}
            args=[ARG[a] for a in row["arguments"]]
            row["input_schema"]={"type":"object","properties":{"receiver_id":receiver,
                "arguments":{"type":"array",**({"prefixItems":args} if args else {}),"items":False,"minItems":len(args),"maxItems":len(args)}},
                "required":["receiver_id","arguments"],"additionalProperties":False}
            row["output_schema"]={"type":"object","properties":{"value":RESULT[row["result_type"]]},
                "required":["value"],"additionalProperties":False}
            if row["method"] in ("save_copy","polygonize"):
                row["output_schema"]["properties"]["artifact"]={"type":"object","properties":{
                    "path":{"type":"string"},"sha256":{"type":"string"}},"required":["path","sha256"],"additionalProperties":False}
                row["output_schema"]["required"].append("artifact")
                row["verification_scope"]="element names, types, hierarchy, local/frozen transforms, bounded polygon geometry, nested shader topology, track identities, document time, FPS and edited graph port defaults/connections; not full scene equivalence"
                row["terminal"]=True
            if row["method"]=="save_copy":row["verification_scope"]+="; after verified bake, separate cache-bearing artifact with all-frame cached-object transform playback comparison, no authored checkpoint"
            if row["method"]=="polygonize":
                row["verification_scope"]="static polygonized copy: polygon points/indices, hierarchy, transforms and names; not live solver state"
                row["result_projection"]="artifact receipt for a native-owned polygonized document, not a pointer"
            if row["method"]=="cache_message":row["verification_scope"]="A string path invokes the reviewed rigid-body bake/clear policy. Explicit constraint_add_target/constraint_remove_target actions invoke the matching enabled visible public PSR button on a PSR-only Constraint tag. Add discovers one new empty target and journals its primitive shape. Remove requires the last session-created target to remain empty and unedited. Preserve retained projected values, links and scene membership; compare shape on save/reopen. constraint_delete_target additionally requires complete priors for 2-16 rows and a zero-based index (null and repeated targets allowed): compact whole rows in survivor order, remove the final slot, preserve remaining fields and journal links/scalars/shape across reopen. Include extra named Int32 and Vector fields in description order with exact paths, kinds and prior values. Opaque fields block grouped edits. These actions keep authored mode. No arbitrary buttons or native solver-state serialization."
            if row["method"]=="evaluate":row["execution_constraint"]="start at frame 0, advance sequentially; at most frame 240; authored save disabled after evaluation"
            if row["method"]=="plugin_name":row["result_projection"]="Installed name by positive plugin ID and family (0 objects, 1 materials, 2 tags, 3 shaders). Use the numeric ID for allocation."
            if row["method"]=="plugin_at":row["result_projection"]="native registered plugin ID by index; 0=objects, 1=materials, 2=tags, 3=shaders; null at end"
            if row["method"]=="alloc_object":row["execution_constraint"]="Registered object types only. Newly inserted Plain Effectors receive public MSG_MENUPREPARE initialization to expose Fields. Discover the visible FIELDS path before editing its tree."
            if row["method"] in ("alloc_spline","alloc_polygon","alloc_object","alloc_material","alloc_tag","alloc_shader","alloc_track","remove_element"):row["ownership"]="detached resource; transfer or free before further edits"
            if row["method"] in ("insert_object","insert_material","insert_tag","insert_shader","insert_track","insert_under"):row["ownership_transfer_receipt"]=True
            if row["method"]=="description_at":row["native_symbols"]=list(MODELING_FIELDS)
            if row["method"]=="alloc_track":row["execution_constraint"]="Pass the visible description path or {path, component} for an animatable object, material, tag or shader vector (x/y/z) or color (r/g/b)."
            if row["method"] in ("take_render_data","effective_take_render_data"):
                row["result_projection"]="Render settings by take index. Direct reads return null on inheritance. Effective reads follow parent takes. Edits affect all takes sharing those settings."
            if row["method"]=="take_at":row["result_projection"]="Depth-first take by index, parent index, current flag and name. Stop at null. Unrepresentable names return null."
            if row["method"] in ("take_camera","set_take_camera","effective_take_camera"):
                row["execution_constraint"]="Zero-based depth-first take index starting at Main. Null on a child clears its local camera override. Use the session :editor token for the editor camera. Effective reads include the source take index."
            if row["method"]=="scene_camera":row["result_projection"]="Render view camera ID or null for the editor camera."
            if row["method"]=="set_scene_camera":row["execution_constraint"]="Pass a document camera or null for the editor camera. Save checks the selection on reopen."
            if row["method"] in ("track_move_key","track_delete_key"):
                row["execution_constraint"]="Pass a complete current track_curve key. For large PLA keys concatenate all pla_slice points and handles in order with the same time. Moving also requires unoccupied rational seconds. Reacquire the track after editing."
                row["result_projection"]="Verified removal" if row["method"]=="track_delete_key" else "Before and after keys with the new time"
            if row["method"]=="track_set_key":
                row["execution_constraint"]="Pass a complete key from track_curve and its edited copy at the same time. Reacquire the track after each edit."
                row["result_projection"]="Verified before and after keys. Reverse their order to undo on a fresh track lease."
            if row["method"] in ("cache_points","deform_cache_points"):
                row["result_projection"]="Evaluated local geometry. Supply offset and point count, or {faces: count}. For descendants use {path: [child indices], points: count} or replace points with faces. Use {tree: count} to discover root and descendants by parent ordinal and child index. Use {transforms: count} for up to 240 nodes with local matrices in offset, v1, v2, v3 order. Parent ordinals refer to the full traversal. Null if the root is absent."
            if row["method"]=="pla_slice":
                row["result_projection"]="Key index, point offset and maximum count. Returns exact time, total points, XYZ triples and optional left/right handle pairs."
            if row["method"].startswith("instance_") and row["method"].endswith("_slice"):
                row["result_projection"]="Twelve scalars per instance in offset, v1, v2, v3 order. Read instance_count first."
            if row["method"]=="track_curve":
                row["result_projection"]="Read-only numeric or typed int32, int64, real, vector, matrix, text, filename, container, element link, PLA and time data key CCURVE::CURVE snapshot by key offset and count. Times and tangent time offsets are rational seconds."
            if row["method"]=="track_add_key":
                row["execution_constraint"]="Insert at an integer frame or rational seconds on a real object, material, tag or shader track or verified component. Optional tangent offsets are relative to the key. Existing keys are protected. Reacquire the track after each write."
                row["result_projection"]="Native key value read back at the exact document frame"
            if row["method"]=="description_at":row["result_projection"]="Visible supported path and label by index or ident:RESOURCE_NAME. Use {identifier_at: index} for the SDK identifier instead of the label. Use {metadata: path} for live dtype, unit and animation IDs, enabled/editable flags, exclusive bounds, slider limits, numeric defaults, step and cycle IDs. Use {offset,count} for visible rows; add groups:true (count <= 8) for full parent-group paths. Add choices: path and optional group indices for cycle labels, SDK help symbols, native type IDs and typed integer, real, vector, matrix, filename or time payloads. Follow next_offset until null before editing. Null for absent properties."
            if row["method"]=="parameter_get":row["result_projection"]="copied typed GeData value from a visible path or the reviewed read-only MULTIPASSOBJECT_TYPE selector on a render lease; includes ordered container entries with duplicate IDs"
            if row["method"]=="parameter_set":row["verification_scope"]="Native enabling, declared/runtime type, readback and reopen checks. container_edit requires the full prior container. enum_symbol selects a reviewed compiled SDK constant for the exact owner/property and live cycle. On Constraint/IK tags, tag_parameter_edit requires typed priors/replacements for reviewed settings or an unambiguous grouped PSR weight. constraint_link_edit requires prior/replacement scoped IDs or null on a visible link. constraint_reorder requires complete target/weight/Boolean snapshots and a nonidentity permutation of 2-16 assigned distinct target rows; Include named Int32/vector fields in description order with full paths and exact values. Logical payloads move while slot IDs stay fixed. A fresh native null slot can be initialized. IK tips end a scoped joint chain; only 3D admits joint-only side subtrees bounded to depth four and 64 nodes. Goal/pole/constraint targets cannot descend from the driven owner. Reacquire tag leases after writes."
            if row["method"]=="graph_node_asset_at":row["result_projection"]="Pass an ordinal for the asset ID or {version: ordinal} for its version. Null at end."
            if row["method"] in ("set_instance_matrices","set_instance_colors"):
                row["execution_constraint"]="Pass the complete current and replacement flat arrays. Resize only uncolored instances. RGB in [0,1]. Max 170 matrices or 682 colors."
            if row["method"]=="blend_channel":row["execution_constraint"]="Read diffuse or shadow from a top-level Blend pass in active render settings."
            if row["method"]=="set_blend_channel":row["execution_constraint"]="Supply channel, prior diffuse, prior shadow and replacement Boolean. Requires a unique unanimated top-level Blend pass without recorded property dependencies. Keep at least one reviewed channel enabled."
            if row["method"]=="insert_multipass":row["execution_constraint"]="Append a unique top-level pass or reflection/specular folder to the active settings. Blend starts with diffuse on and shadow off. Preserve nested groups. A created folder may then receive its matching layer. Returns its render lease."
            if row["method"]=="insert_multipass_child":row["execution_constraint"]="Append one matching reflection or specular layer to an existing active-settings folder. Returns child lease. No duplicate layer kind."
            if row["method"]=="free_multipass":row["execution_constraint"]="Only the most recently appended unedited pass can be removed. Use its render lease."
            if row["method"] in ("set_camera_focus","set_camera_zoom","set_camera_aperture"):
                row["execution_constraint"]="Supply the current reading and a new positive value for a static camera."
            if row["method"]=="set_material_channel":row["execution_constraint"]="Supply a standard material channel, current enabled state and new state."
            if row["method"]=="set_texture_material":row["execution_constraint"]="Supply current and replacement material leases, or null for an unassigned slot. Reacquire the texture tag after assignment."
            if row["method"]=="set_joint_weight":row["execution_constraint"]="Supply joint ordinal, point index, prior weight and new weight. Reacquire tag leases after changes."
            if row["method"]=="field_layers":row["result_projection"]="Depth-first field layer page by visible FieldList description path, with separate child and mask branches, native layer/channel flags, strength, blend mode and scoped links. No borrowed layer pointers."
            if row["method"]=="append_field_folder":row["execution_constraint"]="Supply the visible FieldList path and a complete prior page (up to 128 layers), optionally naming an existing folder parent. Appends after its existing children and before its mask branch. Re-read ordinals after writing."
            if row["method"]=="append_field_object_layer":row["execution_constraint"]="Supply the visible FieldList path, a complete prior page, optional existing folder parent and a scoped FieldObject. Reject non-field targets and dependency cycles. Re-read ordinals after writing."
            if row["method"]=="append_field_solid_layer":row["execution_constraint"]="Supply the visible FieldList path and a complete prior page (up to 128 layers), optionally naming an existing folder parent. Appends a public FLsolid layer with its native defaults. Re-read ordinals after writing."
            if row["method"] in ("field_move_before","field_move_after"):
                row["execution_constraint"]="Supply the visible FieldList path, source ordinal, complete prior page (up to 128 layers), and destination ordinal. Move the whole subtree before or after an existing layer, including across parents and root, child or mask branches. Descendant destinations and trees exceeding depth 32 are rejected. Re-read ordinals after writing."
            if row["method"]=="free_field_subtree":
                row["execution_constraint"]="Supply the visible FieldList path, layer ordinal and complete prior page (up to 128 layers). Removes the selected layer and all its children and masks from a copied list, then publishes and verifies the surviving tree. Linked scene objects retain their ownership. Re-read ordinals after writing."
            if row["method"]=="joint_rest_state":row["result_projection"]="49 scalars: bone global and inverse matrices, joint global and inverse matrices, bone length. Matrix order offset,v1,v2,v3."
            if row["method"]=="set_joint_rest_state":row["execution_constraint"]="Joint ordinal, exact joint object identity, observed 49 scalars and replacement. Both inverse pairs must compose to identity. Reacquire tag lease after writing."
            if row["method"]=="set_weight_geometry_matrix":row["execution_constraint"]="Pass the observed bind geometry matrix and an invertible replacement; all joint states and weights stay unchanged."
            if row["method"]=="joint_index_weight":row["execution_constraint"]="Joint ordinal, stored influence offset and page size (1..2046). Entries carry mesh point indices in native order. An offset equal to the influence count returns an empty page."
            if row["method"]=="joint_weight_map":row["execution_constraint"]="Joint ordinal, zero-based point offset and page size (1..4094, reserving two wire values for count and offset). Pages maps through 524,288 points using the public native map reader, then verifies every returned value against the individual native weight."
            if row["method"]=="set_bind_pose":
                row["execution_constraint"]="Native document is inferred from the attached weight tag. Pass false for SDK Undo. Requires exactly one weight tag on a static point object, scoped unanimated joints and a geometry bind matrix already matching the mesh global matrix. Binds the current joint pose; unavailable after evaluation."
                row["verification_scope"]="Preserve points, joint identities, weights and geometry bind matrix; validate inverse rest/bone matrices, current joint object matrices and all other supported scene observations. Save/reload independently compares the authored bind state."
            if row["method"]=="set_joint_weight_maps":row["execution_constraint"]="Stage non-overlapping pages of up to 2,048 points for every joint, using the same ordered joint identities and total point count. Every page supplies exact observed before and replacement after values. Keep normalize identical across pages. By default each point must sum to one or zero. With normalize=true the complete upload divides each positive column by its sum, leaving unweighted points at zero. All prior values must match before publication. Full native map readback allows at most one UInt16 weight bin (1/65535) plus Float32 projection error per authored weight; joint identities and bind/rest state remain exact. Returns false while staging and true only after publication. Reacquire tag leases."
            if row["method"]=="remove_joint":row["execution_constraint"]="Only an attached joint with zero weights can be removed."
            if row["method"]=="set_instance_matrix":row["execution_constraint"]="Multi-instance index, exact prior global matrix from instance_matrix_slice and replacement. The whole array is checked after writing."
            if row["method"]=="graph_asset_at":row["result_projection"]="asset ID at zero-based native callback index; null at end"
            if row["method"]=="graph_add_child":row["execution_constraint"]="supported asset ID, explicit child ID, null for empty native DataDictionary; all prior graph leases expire"
            if row["method"]=="graph_connection_at":row["result_projection"]="Connected port by direction and zero-based native callback index, including implicit connections. Null at end."
            if row["method"]=="graph_child_at":row["result_projection"]="zero-based child selected by native callback; null at end"
            if row["method"] in ("graph_set_id","graph_set_int64","graph_set_bool","graph_set_int32","graph_set_string","graph_set_vector","graph_set_color","graph_set_matrix","graph_set_real","graph_disconnect","graph_connect","graph_add_child","graph_remove","graph_group"):row["transaction"]="native begin/commit; readback; leases expire"
            if row["method"]=="graph_group":row["execution_constraint"]="selected live sibling nodes at any editable depth; journaled crossing wires require separate route verification"
            if row["method"]=="graph_remove":row["execution_constraint"]="editable nested node; subtree and affected journal entries removed; root is protected"
            if row["method"]=="graph_disconnect":row["execution_constraint"]="Supply the input port on this graph. Only the exact value wire is removed. All other peer connections must remain intact."
            if row["method"]=="graph_wires":row["result_projection"]="SDK value wire mode, not the full Wires struct"
            if row["method"]=="mesh_selection_slice":
                row["result_projection"]="Live selection count and up to 4095 selected indices from a zero-based selection offset. Read consecutive pages before any mutation."
                row["execution_constraint"]="Use a component mode. Edge IDs are unique representative half-edges. N-gon groups must be wholly selected or unselected."
            if row["method"]=="alloc_spline":
                row["execution_constraint"]="Flat XYZ triples or a profile with points and ordered segments covering every point. Closed segments need at least three points. Optional BEZIER handles are relative incoming then outgoing XYZ offsets per point (max 682 points). Insert the lease under a generator or before linking a guide."
                row["native_symbols"]=["SPLINETYPE::"+key for key in SPLINE_TYPES]
            if row["method"]=="alloc_object":row["native_symbols"]=list(OBJECT_TYPES)
            if row["method"]=="mesh_create_ngon":
                row["execution_constraint"]="One ordered loop of 3 to 4096 distinct current point indices. Do not repeat the first point."
                row["result_projection"]="Verified native commit. Read mesh_group_slice again for current group indices."
                row["verification_scope"]="Exact point positions, original face and group membership, and the requested oriented boundary"
            if row["method"]=="mesh_project_uv":
                row["native_symbols"]=list(PROJECTIONS)
                row["execution_constraint"]="Native texture projection, local position, rotation in radians, and positive scale. Static mesh with at most one UVW tag and no pins."
                row["verification_scope"]="Finite nondegenerate UVs, unchanged geometry, preserved non-UV tags and reload comparison"
            if row["method"]=="mesh_weld_points":
                row["execution_constraint"]="Two distinct point indices in source, destination order on a static untagged mesh"
                row["verification_scope"]="Destination position, unaffected points and every surviving oriented face"
            if row["method"] in ATTRIBUTE_WRITES:
                name,width=ATTRIBUTE_WRITES[row["method"]]
                row["execution_constraint"]=f"Zero-based offset and flat {name} with {width} numbers per record. Existing arrays only. Segment pairs are count and closed (0 or 1). Use a matching tag lease or an object with one matching tag. Normals must be unit vectors."
            if row["method"]=="mesh_point_write":
                row["result_projection"]="Write a bounded XYZ slice through native writable points; offset/count inferred from typed buffer"
                row["execution_constraint"]="Static polygon leaf; only UVW/Phong/normal/vertex map tags, no unobserved custom tag data; preserves topology and component state"
                row["verification_scope"]="Complete mesh readback against expected coordinates; exact observed topology, selection and supported tag data preservation"
            if row["method"] in MOTION_WIDTH or row["method"]=="mo_count":
                row["execution_constraint"]="Evaluate first. Use motion data index 0 for the main set or another available set. Read count before paging."
                if row["method"] in MOTION_WIDTH:row["result_projection"]="Flat evaluated channel, "+str(MOTION_WIDTH[row["method"]])+" values per clone. Matrix order is offset, v1, v2, v3."
            if row["method"] in SLICE_WIDTH:
                row["result_projection"]="Counted slice of current native data; point=3 components, face=4 indices (triangle repeats c), group=canonical N-gon group per face, UV and normal=12 components in a/b/c/d order, weight=1. Select a matching tag lease or an object with one matching tag"
                row["execution_constraint"]="Use current point/face count before slicing; component indices expire when topology changes; no native pointers returned"
            if row["method"] in ("alloc_polygon","resize_polygon"):
                row["native_symbols"]=["PolygonObject::Alloc" if row["method"]=="alloc_polygon" else "PolygonObject::ResizeObject","GetPointW","GetPolygonW","Message","GetPointR","GetPolygonR"]
                row["result_projection"]="Complete point and triangle/quad buffers with automatic chunking. Allocation returns a detached lease."
                row["execution_constraint"]="11 + 3*points + 6*faces <= 2097152. The host reserves all frames before upload. Resize requires a clean static mesh."
                row["verification_scope"]="Exact geometry dimensions, finite coordinates and valid triangle/quad indices; independent scene reopen after insertion"
            if row["method"]=="modeling_description":
                row["native_command_policies"]=COMMANDS
                row["result_projection"]="Runtime tool-plugin description with registered-resource fallback for reviewed public settings; contradictory native type/enum evidence blocks execution"
            if row["method"]=="modeling_command":
                row["native_command_policies"]=COMMANDS
                row["native_enum_choices"]=ENUM_VALUES
                row["setting_defaults"]={"MCOMMAND_SUBDIVIDE":{"MDATA_SUBDIVIDE_PATTERN":"MDATA_SUBDIVIDE_PATTERN_CATMULL_CLARK"},
                    "ID_XBEVELTOOL":{"MDATA_BEVEL_SHAPING_SPLINE":[]}}
                row["setting_constraints"]=[
                    "Supply all settings except listed defaults. Subdivision values are whole numbers and extrusion offsets must have magnitude at least 0.001.",
                    "User bevel profiles require 2 through 32 normalized [x,y] knots with strictly increasing x from 0 to 1. Round bevel uses an empty profile.",
                    "Mirror uses a unit plane normal. Polygon restriction flags must agree with mode for UV unwrap, weld/relax and plane cuts."]
                row["output_schema"]["properties"]["value"]={"oneOf":[{"type":"boolean"},{"type":"string","pattern":"^"+self.namespace+r":d[0-9]{10}$"},SELECTION,PAGED_SELECTION]}
                row["selection_projection"]="Point/polygon/N-gon group IDs or edges 4*face+side. Use current for the live selection except all mode, loop/ring seeds and ordered Bridge operands. Edge Bridge takes one seed per disjoint equal-length boundary loop with MDATA_BRIDGE_RESTRICT true. Selection commands return indices through 4096, otherwise {count,mode}. Read larger results with mesh_selection_slice. Use hidden_point or hidden_polygon to inspect visibility. Use phong_break to read unique broken edges. PHONGTOSELECTION, HIDEINVERT and UNHIDE require empty operands."
                row["execution_constraint"]="Spline reorder and break take one explicit nonzero point, join takes adjacent segment endpoints, add takes a normalized position. Other spline sequence commands require all mode and an untagged static single spline with no selected or hidden points. Native policy-specific input, ownership, tag and topology verification; selected/all triangulation observes component state and supported corner/point tags, loop/ring use native edge seeds, other operations admit only reviewed remaps. Explicit settings; fail closed. See public-sdk-parity.md for outstanding restrictions."
                row["verification_scope"]="Native geometry readback, command postconditions and independently reopened mesh comparison"
            self.rows[row["id"]]=row
    @property
    def seq(self):return self.worker.sequence
    def reserve(self,count):
        if self.closed or not 1<=count<=8 or self.seq+count>=SCENE_LIMIT:raise ValueError("external document sequence unavailable")
    def receiver(self,row,value):
        if type(value) is not str:raise ValueError("invalid external receiver")
        if row["receiver"]=="document":
            if value==self.namespace+":document":return DOCUMENT
        elif row["receiver"]=="render" or (row.get("method") in ("description_at","parameter_get","parameter_set") and value.startswith(self.namespace+":r")):
            if re.fullmatch(self.namespace+r":r[0-9]{9}",value):
                n=int(value.split(":r")[1])
                if 0x10000000<n<=0x10000200:return n
        elif row["receiver"]=="detached_shader":
            n=self.detached(value)
            if 0x60000000<n<0x6fffffff:return n
        elif row["receiver"] in ("graph","graph_node"):
            if re.fullmatch(self.namespace+r":g[0-9]{10}",value):
                n=int(value.split(":g")[1])
                if 0x80000000<n<=0xffffffff:return n
        elif re.fullmatch(self.namespace+r":t[0-9]{9}",value):
            n=int(value.split(":t")[1])
            if (row["receiver"]=="tag" or row.get("method") in TAG_ARRAYS or row.get("method") in TRACK_PARENTS or row.get("method") in ("get_type","description_at","parameter_get","parameter_set")) and 0x20000000<n<0x30000000:return n
        elif re.fullmatch(self.namespace+r":[sa][0-9]{9}",value):
            prefix=value[len(self.namespace)+1];n=int(value[len(self.namespace)+2:])
            family="shader" if prefix=="s" else "track"
            bounds=(0x30000000,0x34000000) if prefix=="s" else (0x34000000,0x38000000)
            if (row["receiver"]==family or (prefix=="s" and row.get("method") in TRACK_PARENTS) or row.get("method") in ("get_type","description_at","parameter_get")) and bounds[0]<n<bounds[1]:return n
        elif row["receiver"] not in ("tag","shader","track") and re.fullmatch(self.namespace+r":e[1-9][0-9]{0,3}",value):
            n=int(value.split(":e")[1])
            if 1<=n<=9999:return n
        raise ValueError("foreign external receiver")
    def detached(self,value):
        if type(value) is str and re.fullmatch(self.namespace+r":d[0-9]{10}",value):
            n=int(value.split(":d")[1])
            if 0x40000000<n<0x7ffffffe:return n
        raise ValueError("foreign or invalid detached resource")
    def target_prior(self,prior,*,deleting=False):
        if (type(prior) is not list or not 2<=len(prior)<=16 or
            any(type(x) is not dict or x.keys() not in ({'target','weight','flags'},{'target','weight','flags','fields'}) or
                (type(x['target']) is not str and not (deleting and x['target'] is None)) or
                type(x['weight']) not in (int,float) or not 0<=x['weight']<=1 or not math.isfinite(x['weight']) or
                type(x['flags']) is not list or len(x['flags'])>16 or any(type(f) is not bool for f in x['flags']) for x in prior) or
            (not deleting and len(set(x['target'] for x in prior))!=len(prior))):
            raise ValueError('complete target priors required for deletion' if deleting else 'complete assigned distinct target priors required')
        target_payload(prior)
        for target in prior:
            if target['target'] is not None:self.receiver({'receiver':'object'},target['target'])
    def prepare(self,ident,args):
        row=self.rows.get(ident)
        if self.closed or row is None or type(args) is not dict or set(args)!={"receiver_id","arguments"}:raise ValueError("external call fields")
        self.receiver(row,args["receiver_id"])
        if self.evaluated and row["method"]=="save_copy":raise ValueError("evaluated state cannot be saved as authored or cache-bearing state")
        if (self.evaluated or self.cache_changed) and row["effect"]=="write" and row["method"] not in ("evaluate","polygonize","set_time","cache_message","save_copy"):
            raise ValueError("simulation cache state cannot be saved as authored state")
        if self.evaluated and row["method"]=="cache_message":
            raise ValueError("evaluated document cannot be saved as authored state")
        if row["method"]=="polygonize" and not self.evaluated:raise ValueError("evaluation required before polygonized export")
        values=args["arguments"]
        if type(values) is not list or len(values)!=len(row["arguments"]):raise ValueError("external argument arity")
        if row["method"] in ("track_move_key","track_delete_key"):
            curve_values.timeline_edit(values[0],values[1:],self.namespace)
            return ident,args
        if row["method"]=="track_set_key":
            curve_values.replacement(*values)
            return ident,args
        if row["method"]=="track_add_key":
            curve_values.encode(*values)
            return ident,args
        if row["method"]=="alloc_spline":
            self.spline_values(*values)
            return ident,args
        if row["method"] in ("alloc_polygon","resize_polygon"):
            self.mesh_values(*values)
            return ident,args
        if row["method"]=="modeling_description":
            if type(values[0]) is not str or values[0] not in COMMANDS:raise ValueError("unsupported public modeling description")
            return ident,args
        if row["method"]=="modeling_command":
            modeling_request(*values)
            return ident,args
        if row["method"]=="mesh_selection_slice":
            mode,offset,size=values
            if (type(mode) is not str or mode not in PAGE_MODES or type(offset) is not int
                    or not 0<=offset<=MAX_INDEX or type(size) is not int or not 1<=size<BULK_LIMIT):
                raise ValueError("native selection page bounds")
            return ident,args
        if row["method"]=="mesh_create_ngon":
            loop=values[0]
            if (type(loop) is not list or not 3<=len(loop)<=BULK_LIMIT or
                    any(type(x) is not int or not 0<=x<=MAX_INDEX for x in loop) or len(set(loop))!=len(loop)):
                raise ValueError("ordered loop of distinct point indices required")
            return ident,args
        if row["method"]=="mesh_weld_points":
            if any(type(x) is not int or not 0<=x<=MAX_INDEX for x in values) or values[0]==values[1]:
                raise ValueError("two distinct point indices required")
            return ident,args
        if row["method"] in ATTRIBUTE_WRITES:
            attribute_write(row["method"],*values)
            return ident,args
        if row["method"]=="mesh_point_write":
            self.point_write_values(*values)
            return ident,args
        if row["result_type"] in ("cache_page","pla_page"):
            if row["result_type"]=="cache_page" and not self.evaluated:raise ValueError("evaluate before reading a cache")
            if len(values)==3 and (type(values[0]) is not int or not 0<=values[0]<curve_values.MAX_KEYS):raise ValueError("key index")
            offset,count=values[-2:]
            if row["result_type"]=="cache_page" and type(count) is dict:
                if count.keys() not in ({"faces"},{"path","faces"},{"path","points"},{"tree"},{"transforms"}):raise ValueError("cache request")
                if "path" in count:
                    path=count["path"]
                    if type(path) is not list or not 1<=len(path)<=32 or any(type(i) is not int or not 0<=i<=255 for i in path):
                        raise ValueError("cache child indices")
                if "transforms" in count:
                    if type(offset) is not int or not 0<=offset<=1024 or type(count["transforms"]) is not int or not 1<=count["transforms"]<=240:
                        raise ValueError("cache transform page bounds")
                    return ident,args
                count=count.get("faces",count.get("points",count.get("tree")))
            if type(offset) is not int or not 0<=offset<=MAX_INDEX or type(count) is not int or not 1<=count<=454:
                raise ValueError("snapshot bounds")
            return ident,args
        if row["method"]=="mo_count" or row["method"] in MOTION_WIDTH:
            if not self.evaluated or type(values[0]) is not int or not 0<=values[0]<=255:raise ValueError("MoData evaluation or set index")
            if row["method"] in MOTION_WIDTH:
                _,channel,offset,count=values
                if (channel not in ARG[row["method"]]["enum"] or type(offset) is not int or type(count) is not int or
                        not 1<=count<=4096//MOTION_WIDTH[row["method"]] or not 0<=offset<=MAX_INDEX-count):
                    raise ValueError("MoData channel or bounds")
            return ident,args
        if row["method"] in SLICE_WIDTH:
            offset,count=values
            width=SLICE_WIDTH[row["method"]]
            if type(offset) is not int or not 0<=offset<=MAX_INDEX or type(count) is not int or not 1<=count<=4096//width or offset+count>MAX_INDEX:
                raise ValueError("native mesh slice bounds")
            return ident,args
        for k,v in zip(row["arguments"],values):
            if k=="description_message":valid=type(v) is str and v=="MSG_DESCRIPTION_COMMAND"
            elif k=="text":text_bytes(v);valid=True
            elif k=="graph_int64":valid=self.valid_parameter({"kind":"int64","value":v})
            elif k=="sdk_id":valid=type(v) is str and len(v)<=94 and re.fullmatch(r"[A-Za-z0-9._@-]+",v) is not None
            elif k=="node_asset_index":
                index=v["version"] if type(v) is dict and v.keys()=={"version"} else v
                valid=type(index) is int and 0<=index<65536
            elif k in ("asset_index","plugin_index"):valid=type(v) is int and 0<=v<65536
            elif k=="plugin_family":valid=type(v) is int and v in (0,1,2,3)
            elif k=="shader_ref":self.receiver({"receiver":"shader"},v);valid=True
            elif k=="shader_or_null":
                if v is not None:self.receiver({"receiver":"shader"},v)
                valid=True
            elif k=="tag_or_null":
                if v is not None:self.receiver({"receiver":"tag"},v)
                valid=True
            elif k=="texture_projection":valid=type(v) is str and v in PROJECTIONS
            elif k=="projection_scale":valid=type(v) is list and len(v)==3 and all(type(x) in (int,float) and 1e-6<=x<=1e7 for x in v)
            elif k=="object_type":valid=(type(v) is str and v in OBJECT_TYPES) or (type(v) is int and 1<=v<2**31)
            elif k in ("bool","int32","matrix"):valid=self.valid_parameter({"kind":k,"value":v})
            elif k in ("pass_type","pass_layer_type","blend_channel"):valid=type(v) is str and v in ARG[k]["enum"]
            elif k=="joint_ref":self.receiver({"receiver":"object"},v);valid=True
            elif k in ("joint_index","point_index"):valid=type(v) is int and 0<=v<=(1023 if k=="joint_index" else MAX_INDEX)
            elif k in ("field_offset","field_count"):valid=type(v) is int and ARG[k]["minimum"]<=v<=ARG[k]["maximum"]
            elif k in ("field_prior","field_folder_request","field_object_layer_request"):
                if k=="field_object_layer_request":
                    if type(v) is not dict or v.keys()!={"target","prior"}:
                        raise ValueError("field object layer request")
                    self.receiver({"receiver":"object"},v["target"])
                    v=v["prior"]
                if k in ("field_folder_request","field_object_layer_request") and type(v) is dict and "prior" in v:
                    if v.keys()!={"prior","parent"} or type(v["parent"]) is not int or not 0<=v["parent"]<128:
                        raise ValueError("field folder parent")
                    v=v["prior"]
                valid=(type(v) is dict and v.keys()=={"count","offset","flags","layers"} and
                       type(v["count"]) is int and 0<=v["count"]<=128 and type(v["offset"]) is int and v["offset"]==0 and
                       type(v["flags"]) is int and -2**31<=v["flags"]<2**31 and
                       type(v["layers"]) is list and len(v["layers"])==v["count"])
                if valid:
                    for i,l in enumerate(v["layers"]):
                        if (type(l) is not dict or l.keys()!=field_row["properties"].keys() or
                            type(l["index"]) is not int or l["index"]!=i or
                            l["branch"] not in ("root","child","mask") or
                            (l["parent"] is None)!=(l["branch"]=="root") or
                            (l["parent"] is not None and (type(l["parent"]) is not int or not 0<=l["parent"]<i)) or
                            type(l["sibling"]) is not int or not 0<=l["sibling"]<1024 or
                            type(l["type"]) is not int or not 0<l["type"]<2**31 or
                            type(l["has_mask"]) is not bool or
                            any(type(l[x]) is not int or not -2**31<=l[x]<2**31 for x in ("flags","channels","blending_mode","secondary_type")) or
                            type(l["strength"]) not in (int,float) or not math.isfinite(l["strength"])):
                            valid=False;break
                        if l["linked"] is not None:self.receiver({"receiver":"element"},l["linked"])
            elif k in ("field_channel","field_blend"):valid=v in ARG[k]["enum"]
            elif k=="sparse_count":valid=type(v) is int and 1<=v<=2046
            elif k=="joint_map_offset":valid=type(v) is int and 0<=v<=MAX_INDEX
            elif k=="joint_map_count":valid=type(v) is int and 1<=v<=BULK_LIMIT-2
            elif k=="joint_rest":valid=type(v) is list and len(v)==49 and all(type(x) in (int,float) and -1e12<=x<=1e12 for x in v)
            elif k=="joint_maps":
                valid=(type(v) is dict and type(v.get("normalize",False)) is bool and
                       v.keys()-{"normalize"}=={"joints","total_points","joint_index","offset","before","after"} and
                       type(v["joints"]) is list and 1<=len(v["joints"])<=1024 and
                       all(type(x) is str for x in v["joints"]) and len(set(v["joints"]))==len(v["joints"]) and
                       type(v.get("total_points")) is int and 1<=v["total_points"]<=524288 and
                       type(v.get("joint_index")) is int and 0<=v["joint_index"]<len(v["joints"]) and
                       type(v.get("offset")) is int and 0<=v["offset"]<v["total_points"] and
                       all(type(v[k]) is list and 1<=len(v[k])<=2048 and all(type(x) in (int,float) and 0<=x<=1 for x in v[k]) for k in ("before","after")) and
                       len(v["before"])==len(v["after"]) and v["offset"]+len(v["after"])<=v["total_points"])
                if valid:
                    for joint in v["joints"]:self.receiver({"receiver":"object"},joint)
            elif k=="weight":valid=type(v) in (float,int) and 0<=v<=1
            elif k in ("instance_colors","instance_matrices"):
                width=3 if k=="instance_colors" else 12
                limits=ARG[k]["items"]
                valid=(type(v) is list and len(v)<=ARG[k]["maxItems"] and len(v)%width==0 and
                       all(type(x) in (float,int) and limits["minimum"]<=x<=limits["maximum"] for x in v))
            elif k=="instance_index":valid=type(v) is int and 0<=v<174762
            elif k=="channel":valid=v in ARG["channel"]["enum"]
            elif k=="material_type":valid=(type(v) is int and 1<=v<2**31) or v=="Mmaterial"
            elif k=="tag_type":valid=(type(v) is int and 1<=v<2**31) or v in ("Tweights","Trigidbody","Ttexture","Tcaconstraint","Tcaik","Tphong")
            elif k=="positive_int32":valid=type(v) is int and 1<=v<2**31
            elif k=="detached_ref":self.detached(v);valid=True
            elif k=="take_target":
                if v is not None and v!=self.namespace+":editor":self.receiver({"receiver":"element"},v)
                valid=True
            elif k=="element_or_null":
                if v is not None:self.receiver({"receiver":"element"},v)
                valid=True
            elif k=="take_index":valid=type(v) is int and 0<=v<1024
            elif k=="key_offset":valid=type(v) is int and 0<=v<=curve_values.MAX_KEYS
            elif k=="key_count":valid=type(v) is int and 1<=v<=curve_values.PAGE
            elif k=="description_index":
                valid=(description_pages.valid(v,PATH) or type(v) is int and 0<=v<DESCRIPTION_LIMIT or
                       type(v) is str and (v in MODELING_FIELDS or re.fullmatch(IDENT,v)) or
                       type(v) is dict and v.keys()=={"metadata"} and type(v["metadata"]) is str and len(v["metadata"])<=94 and re.fullmatch(PATH,v["metadata"]) or
                       type(v) is dict and v.keys()=={"identifier_at"} and type(v["identifier_at"]) is int and 0<=v["identifier_at"]<DESCRIPTION_LIMIT)
            elif k=="track_path":
                path=v.get("path") if type(v) is dict else v
                valid=(type(path) is str and len(path)<=94 and re.fullmatch(PATH,path) and
                       (type(v) is str or v.keys()=={"path","component"} and v["component"] in ("x","y","z","r","g","b")))
            elif k=="none_flags":valid=type(v) is int and v==0
            elif k=="description_button":
                if type(v) is dict and v.get('action')=='constraint_delete_target':
                    if (v.keys()!={'action','path','before','index'} or not args['receiver_id'].startswith(self.namespace+':t') or
                        type(v['path']) is not str or len(v['path'])>94 or re.fullmatch(PATH,v['path']) is None):
                        raise ValueError('target deletion requires a current tag, public button path and complete prior')
                    self.target_prior(v['before'],deleting=True)
                    valid=type(v['index']) is int and 0<=v['index']<len(v['before'])
                else:valid=(type(v) is str and len(v)<=94 and re.fullmatch(PATH,v) is not None or
                       type(v) is dict and v.keys()=={'action','path'} and v['action'] in ('constraint_add_target','constraint_remove_target') and
                       type(v['path']) is str and len(v['path'])<=94 and re.fullmatch(PATH,v['path']) is not None)
            elif k in ("desc_path","read_desc_path"):
                valid=type(v) is str and len(v)<=94 and re.fullmatch(PATH,v) is not None
                if k=="read_desc_path" and v=="MULTIPASSOBJECT_TYPE":
                    valid=type(args.get("receiver_id")) is str and args["receiver_id"].startswith(self.namespace+":r")
            elif k=="parameter_value":
                if type(v) is dict and v.get('kind')=='constraint_reorder':
                    edit=v.get('value')
                    if (row['method']!='parameter_set' or not args['receiver_id'].startswith(self.namespace+':t') or v.keys()!={'kind','value'} or
                        type(edit) is not dict or edit.keys()!={'before','order'}):
                        raise ValueError('complete assigned target prior and nonidentity permutation required')
                    self.target_prior(edit['before'])
                    if (type(edit['order']) is not list or len(edit['order'])!=len(edit['before']) or any(type(x) is not int for x in edit['order']) or sorted(edit['order'])!=list(range(len(edit['before']))) or
                        edit['order']==list(range(len(edit['before'])))):
                        raise ValueError('complete assigned target prior and nonidentity permutation required')
                    continue
                if type(v) is dict and v.get("kind")=="tag_parameter_edit":
                    if row["method"]!="parameter_set" or not args["receiver_id"].startswith(self.namespace+":t") or v.keys()!={"kind","value"}:
                        raise ValueError("tag parameter edit requires a current tag lease")
                    edit=v["value"]
                    symbolic=(type(edit) is dict and type(edit.get('after')) is dict and edit['after'].keys()=={'kind','value'}
                              and edit['after']['kind']=='enum_symbol' and edit['after']['value'] in TAG_SYMBOLS)
                    if (type(edit) is not dict or edit.keys()!={"before","after"} or edit["before"]==edit["after"] or
                            not self.valid_parameter(edit['before']) or edit['before']['kind'] not in TAG_SCALAR_TYPES or
                            (edit['before']['kind']!='int32' if symbolic else
                             not self.valid_parameter(edit['after']) or edit['after']['kind']!=edit['before']['kind'])):
                        raise ValueError("tag parameter prior and replacement must have the same reviewed scalar type")
                    continue
                if type(v) is dict and v.get("kind")=="enum_symbol":
                    if (row["method"]!="parameter_set" or v.keys()!={"kind","value"} or v["value"] not in OBJECT_SYMBOLS
                            or not args["receiver_id"].startswith(self.namespace+":e")):
                        raise ValueError("reviewed enum symbol requires an object lease")
                    continue
                if type(v) is dict and v.get("kind")=="constraint_link_edit":
                    if row["method"]!="parameter_set" or not args["receiver_id"].startswith(self.namespace+":t") or v.keys()!={"kind","value"}:
                        raise ValueError("constraint target edit requires a tag lease")
                    edit=v["value"]
                    if type(edit) is not dict or edit.keys()!={"before","after"} or edit["before"]==edit["after"]:
                        raise ValueError("constraint target prior and replacement")
                    for link in edit.values():
                        if link is not None:self.receiver({"receiver":"object"},link)
                    continue
                if row["method"]=="parameter_set" and args["receiver_id"].startswith(self.namespace+":t"):
                    raise ValueError("tag writes require a guarded target or parameter edit")
                if type(v) is dict and v.get("kind")=="container_edit":
                    self.container_patch(v)
                    continue
                valid=self.valid_parameter(v)
                if valid and v["kind"]=="shader_link":self.receiver({"receiver":"shader"},v["value"])
                if valid and v["kind"]=="link" and v["value"] is not None:self.receiver({"receiver":"element"},v["value"])
                if valid and v["kind"]=="flagged_links":
                    for item in v["value"]["items"]:self.receiver({"receiver":"object"},item["receiver_id"])
            elif k=="true":valid=v is True
            elif k=="false":valid=v is False
            elif k=="null":valid=v is None
            elif k=="evaluation_flags":valid=type(v) is int and v in (0,1)
            elif k=="wire_mode":valid=type(v) is int and 0<=v<=3
            elif k=="graph_ref":self.receiver({"receiver":"graph_node"},v);valid=True
            elif k=="graph_array":
                valid=type(v) is list and 1<=len(v)<=16 and all(type(x) is str for x in v) and len(set(v))==len(v)
                if valid:
                    for x in v:self.receiver({"receiver":"graph_node"},x)
            elif k=="seconds":valid=type(v) in (int,float) and 0<=v<=3600 and math.isfinite(v)
            elif k=="real":valid=type(v) in (int,float) and abs(v)<=1e9 and math.isfinite(v)
            elif k=="index":valid=type(v) is int and 0<=v<512
            elif k=="port_dir":valid=type(v) is int and v in (0,1)
            else:valid=type(v) is list and len(v)==3 and all(type(x) in (int,float) and abs(x)<=1e7 and math.isfinite(x) for x in v)
            if not valid:raise ValueError("external argument codec")
        if row["method"]=="set_blend_channel":
            channel,diffuse,shadow,desired=values
            prior,other=(diffuse,shadow) if channel=="MULTIPASSOBJECT_DIFFUSE" else (shadow,diffuse)
            if prior==desired or not (desired or other):raise ValueError("unchanged or empty blend channels")
        return ident,args
    @classmethod
    def spline_values(cls,payload,kind):
        if type(kind) is not str or kind not in SPLINE_TYPES:raise ValueError("invalid spline interpolation")
        profile=type(payload) is dict
        xyz=payload.get("points") if profile else payload
        points=cls.point_write_values(0,xyz)[1]
        if len(xyz)<6:raise ValueError("spline needs two points")
        values=[points,kind]
        if not profile:return values
        segments=payload.get("segments")
        if payload.keys()-{"points","segments","handles"} or type(segments) is not list or not 1<=len(segments)<=682:
            raise ValueError("invalid spline profile")
        layout=[]
        for segment in segments:
            if type(segment) is not dict or segment.keys()!={"count","closed"}:raise ValueError("invalid spline segment")
            count,closed=segment["count"],segment["closed"]
            if type(count) is not int or type(closed) is not bool or not 2+closed<=count<=1365:
                raise ValueError("invalid spline segment size")
            layout.extend((count,int(closed)))
        if sum(layout[::2])*3!=len(xyz):raise ValueError("segments must cover all spline points")
        values.append(IndexBufferArgument(tuple(layout)))
        if "handles" in payload:
            handles=cls.point_write_values(0,payload["handles"])[1]
            if kind!="BEZIER" or len(handles.values)!=2*len(xyz):raise ValueError("expected two BEZIER handles per point")
            values.append(handles)
        return values

    @staticmethod
    def point_write_values(offset,values):
        if type(offset) is not int or not 0<=offset<=MAX_INDEX or type(values) is not list or not 3<=len(values)<=4095 or len(values)%3 or offset+len(values)//3>MAX_INDEX or not all(type(v) in (int,float) and -1e7<=v<=1e7 and math.isfinite(v) for v in values):
            raise ValueError("native writable point slice")
        return [offset,RealBufferArgument(tuple(float(v) for v in values))]
    @staticmethod
    def mesh_values(points,faces,coordinates,indices):
        if type(points) is not int or points<3 or type(faces) is not int or faces<1 or 11+3*points+6*faces>MESH_BUDGET:
            raise ValueError("native mesh dimensions")
        if type(coordinates) is not list or len(coordinates)!=3*points or not all(type(v) in (int,float) and -1e7<=v<=1e7 and math.isfinite(v) for v in coordinates):
            raise ValueError("native mesh coordinate buffer")
        if type(indices) is not list or len(indices)!=4*faces or not all(type(i) is int and 0<=i<points for i in indices):
            raise ValueError("native mesh polygon buffer")
        for i in range(0,len(indices),4):
            a,b,c,d=indices[i:i+4]
            if len({a,b,c})!=3 or d in (a,b):raise ValueError("degenerate native polygon indices")
    def frame_count(self,ident,args):
        if self.rows[ident]["method"] in ("track_move_key","track_delete_key"):
            key,*destination=args["arguments"]
            width=len(curve_values.timeline_edit(key,destination,self.namespace)[0].values)
            return (width+BULK_LIMIT-1)//BULK_LIMIT
        if self.rows[ident]["method"] not in ("alloc_polygon","resize_polygon"):return 1
        points,faces=args["arguments"][:2]
        return max((points+POINTS_PER_FRAME-1)//POINTS_PER_FRAME,(faces+FACES_PER_FRAME-1)//FACES_PER_FRAME)

    def pla_exchange(self,ident,receiver,values):
        data=values[0].values
        if self.seq+(len(data)+BULK_LIMIT-1)//BULK_LIMIT>=SCENE_LIMIT:raise ValueError("insufficient key upload budget")
        for start in range(0,len(data),BULK_LIMIT):
            expected=self.seq+1
            frame=[RealBufferArgument(data[start:start+BULK_LIMIT]),*values[1:],len(data),start]
            status,result=self.worker.exchange_contextual(ident,receiver,frame)
            if status!="verified":return status,result
            if self.seq!=expected or (start+BULK_LIMIT<len(data) and
                    (len(result)!=1 or type(result[0]) is not int or result[0]!=expected)):
                raise RuntimeError("key staging acknowledgement")
        return status,result

    def mesh_exchange(self,ident,receiver,args):
        points,faces,coordinates,indices=args["arguments"]
        frames=self.frame_count(ident,args)
        if self.seq+frames>=SCENE_LIMIT:raise ValueError("insufficient native mesh upload budget")
        for page in range(frames):
            po=min(points,page*POINTS_PER_FRAME)
            fo=min(faces,page*FACES_PER_FRAME)
            xyz=coordinates[3*po:3*(po+POINTS_PER_FRAME)]
            ids=indices[4*fo:4*(fo+FACES_PER_FRAME)]
            values=[points,faces,RealBufferArgument(tuple(map(float,xyz))),IndexBufferArgument(tuple(ids))]
            if frames>1:values.extend((po,fo))
            expected=self.seq+1
            try:status,result=self.worker.exchange_contextual(ident,receiver,values)
            except RuntimeError as exc:
                exc.native_transfer={"method":self.rows[ident]["method"],"page":page+1,
                                     "pages":frames,"sequence":expected}
                raise
            if status!="verified":return status,result
            if self.seq!=expected:raise RuntimeError("native mesh sequence mismatch")
            if page+1<frames and (len(result)!=1 or type(result[0]) is not int or result[0]!=expected):
                raise RuntimeError("native mesh staging acknowledgement")
        return status,result

    @staticmethod
    def valid_parameter(item):
        if type(item) is not dict or set(item)!={"kind","value"}:return False
        k,v=item["kind"],item["value"]
        if k=="flagged_links":
            if type(v) is not dict or set(v)!={"flag_count","default_flags","items"}:return False
            if type(v["flag_count"]) is not int or not 0<=v["flag_count"]<=32 or type(v["default_flags"]) is not int or not -(2**31)<=v["default_flags"]<2**31:return False
            items=v["items"]
            if type(items) is not list or len(items)>8:return False
            if not all(type(x) is dict and set(x)=={"receiver_id","flags"} and type(x["receiver_id"]) is str and
                re.fullmatch(r"[a-f0-9]{32}:e[1-9][0-9]{0,3}",x["receiver_id"]) and type(x["flags"]) is int and -(2**31)<=x["flags"]<2**31 for x in items):return False
            return len({x["receiver_id"] for x in items})==len(items)
        if k=="bool":return type(v) is bool
        if k=="shader_link":return type(v) is str and re.fullmatch(r"[a-f0-9]{32}:s[0-9]{9}",v) is not None
        if k=="link":return v is None or (type(v) is str and re.fullmatch(r"[a-f0-9]{32}:e[1-9][0-9]{0,3}",v) is not None)
        if k=="int32":return type(v) is int and -(2**31)<=v<2**31
        if k=="real":return type(v) in (int,float) and abs(v)<=1e12 and math.isfinite(v)
        if k=="int64":return type(v) is str and re.fullmatch(r"-?(0|[1-9][0-9]{0,18})",v) is not None and -(2**63)<=int(v)<2**63
        if k=="time":return type(v) is dict and set(v)=={"numerator","denominator"} and valid_time(TimeArgument(v["numerator"],v["denominator"]))
        if k in ("vector","matrix"):return type(v) is list and len(v)==(3 if k=="vector" else 12) and all(type(x) in (int,float) and abs(x)<=1e12 and math.isfinite(x) for x in v)
        if k=="text":utf8_bytes(v);return True
        return False
    @staticmethod
    def encode_parameter(item):
        k,v=item["kind"],item["value"]
        if k=="enum_symbol":return "enum:"+v
        if k=="real":return float(v)
        if k=="text":return Utf8Argument(v)
        if k=="int64":return Int64Argument(int(v))
        if k=="time":return TimeArgument(v["numerator"],v["denominator"])
        return v
    def container_patch(self,item):
        v=item.get("value")
        if (item.keys()!={"kind","value"} or type(v) is not dict or v.keys()!={"before","indices","after"}
                or type(v["indices"]) is not list or not 1<=len(v["indices"])<=3
                or not self.valid_parameter(v["after"]) or v["after"]["kind"] not in PATCH_TYPES):
            raise ValueError("invalid container edit")
        current=dict(kind="container",value=v["before"],time=dict(numerator=0,denominator=1))
        raw=curve_values.timeline_edit(current,[],self.namespace)[0].values
        for index in v["indices"]:
            if (type(index) is not int or current["kind"]!="container" or
                    not 0<=index<len(current["value"]["entries"])):raise ValueError("container index")
            current=current["value"]["entries"][index]
        if current["kind"]!=v["after"]["kind"]:raise ValueError("container type change")
        return IndexBufferArgument(tuple(v["indices"])),RealBufferArgument((raw[3],raw[2],*raw[4:]))

    def encode_scoped_parameter(self,item):
        k,v=item["kind"],item["value"]
        if k in ("container_edit","constraint_link_edit","tag_parameter_edit","constraint_reorder"):return item
        if k=="flagged_links":
            return FlaggedLinksArgument(v["flag_count"],v["default_flags"],
                tuple((self.receiver({"receiver":"object"},x["receiver_id"]),x["flags"]) for x in v["items"]))
        if k=="shader_link":return ResourceArgument(self.receiver({"receiver":"shader"},v))
        if k=="link":return ResourceArgument(self.receiver({"receiver":"element"},v)) if v is not None else None
        return self.encode_parameter(item)
    @staticmethod
    def selection_indices(result,start=0):
        if len(result)!=1 or type(result[0]) is not IndexBufferArgument:
            raise RuntimeError("native selection receipt")
        data=result[0].values
        indices=list(data[start:])
        if (len(data)>BULK_LIMIT or any(type(i) is not int or not 0<=i<=MAX_INDEX for i in indices)
                or len(set(indices))!=len(indices)):
            raise RuntimeError("native selection result bounds")
        return indices
    def invoke(self,ident,args):
        ident,args=self.prepare(ident,args);row=self.rows[ident]
        values=[self.encode_scoped_parameter(v) if k=="parameter_value" else float(v) if k in ("seconds","real") else ResourceArgument(self.receiver({"receiver":"graph_node"},v)) if k=="graph_ref" else ResourceArrayArgument(tuple(self.receiver({"receiver":"graph_node"},x) for x in v)) if k=="graph_array" else ResourceArgument(self.detached(v)) if k=="detached_ref" else ResourceArgument(self.receiver({"receiver":"element"},v)) if k=="element_or_null" and v is not None else ResourceArgument(self.receiver({"receiver":"tag"},v)) if k=="tag_or_null" and v is not None else ResourceArgument(self.receiver({"receiver":"shader"},v)) if k in ("shader_or_null","shader_ref") and v is not None else v for k,v in zip(row["arguments"],args["arguments"])]
        if row["method"]=="graph_set_int64":values=[Int64Argument(int(values[0]))]
        if row["method"]=="graph_node_asset_at" and type(values[0]) is dict:
            values=[values[0]["version"],True]
        if row["result_type"]=="cache_page" and type(values[1]) is dict:
            page=values[1]
            if "tree" in page:values=[values[0],page["tree"],2]
            elif "transforms" in page:values=[values[0],page["transforms"],3]
            else:
                values=[values[0],page.get("faces",page.get("points")),"faces" in page]
                if "path" in page:values.append(IndexBufferArgument(tuple(page["path"])))
        if row["method"] in ("add_joint","remove_joint"):
            values=[ResourceArgument(self.receiver({"receiver":"object"},values[0]))]
        if row["method"] in ("set_camera_focus","set_camera_zoom","set_camera_aperture"):
            if values[0]==values[1] or values[1]<=0:raise ValueError("camera value")
        if row["method"] in ("set_texture_material","set_material_channel") and values[-2]==values[-1]:
            raise ValueError("no material change")
        if row["method"] in ("set_field_strength","set_field_channel","set_field_blend","append_field_folder","append_field_object_layer","append_field_solid_layer","field_move_before","field_move_after","free_field_subtree"):
            appending=row["method"] in ("append_field_folder","append_field_object_layer","append_field_solid_layer")
            object_layer=row["method"]=="append_field_object_layer"
            if appending:
                path,prior=values
                target=None
                if object_layer:
                    target=prior["target"]
                    prior=prior["prior"]
                parent=None
                if "prior" in prior:
                    parent,prior=prior["parent"],prior["prior"]
                    if parent>=prior["count"]:raise ValueError("field folder parent")
                index=prior["count"]
                if index>=128:raise ValueError("field folder capacity")
            else:
                path,index,prior=values[:3]
                if not 0<=index<prior["count"]:raise ValueError("field layer index")
            raw=[prior["flags"]]
            for l in prior["layers"]:
                raw.extend((-1 if l["parent"] is None else l["parent"],("root","child","mask").index(l["branch"]),
                    l["sibling"],l["type"],int(l["has_mask"]),l["flags"],l["channels"],l["strength"],l["blending_mode"],
                    0 if l["linked"] is None else self.receiver({"receiver":"element"},l["linked"]),l["secondary_type"]))
            if appending:
                tail=[] if parent is None else [parent]
                if object_layer:tail.append(ResourceArgument(self.receiver({"receiver":"object"},target)))
            elif row["method"] in ("field_move_before","field_move_after"):
                target=values[3]
                if target>=prior["count"] or target==index:raise ValueError("field sibling index")
                ancestor=target
                while ancestor is not None:
                    if ancestor==index:raise ValueError("field move into own subtree")
                    ancestor=prior["layers"][ancestor]["parent"]
                tail=[target]
            elif row["method"]=="free_field_subtree":tail=[]
            elif row["method"]=="set_field_blend":tail=[ARG["field_blend"]["enum"].index(values[3])]
            elif row["method"]=="set_field_strength":tail=[float(values[3])]
            else:tail=[("enable","value","color").index(values[3]),values[4]]
            if row["method"]=="set_field_strength" and prior["layers"][index]["strength"]==tail[0]:raise ValueError("unchanged field strength")
            values=[path,index,RealBufferArgument(tuple(map(float,raw))),*tail]
        if row["method"]=="set_joint_rest_state":
            if values[2]==values[3]:raise ValueError("unchanged rest state")
            values=[values[0],ResourceArgument(self.receiver({"receiver":"object"},values[1])),RealBufferArgument(tuple(map(float,values[2]+values[3])))]
        if row["method"]=="set_weight_geometry_matrix":
            if values[0]==values[1]:raise ValueError("unchanged bind geometry matrix")
            values=[RealBufferArgument(tuple(map(float,values[0]+values[1])))]
        if row["method"]=="set_joint_weight_maps":
            item=values[0]
            values=[IndexBufferArgument(tuple([*(self.receiver({"receiver":"object"},j) for j in item["joints"]),item["total_points"],item["joint_index"],item["offset"]])),
                    RealBufferArgument(tuple(map(float,item["before"]+item["after"])))]
            if item.get("normalize"):values.append(True)
        if row["method"]=="set_joint_weight":values=[*values[:2],float(values[2]),float(values[3])]
        if row["method"] in ("set_instance_colors","set_instance_matrices"):
            if values[0]==values[1]:raise ValueError("unchanged instance array")
            values=[len(values[0]),RealBufferArgument(tuple(map(float,values[0]+values[1])))]
        if row["method"]=="set_instance_matrix":
            values=[values[0],RealBufferArgument(tuple(map(float,values[1]+values[2])))]
        if row["method"]=="parameter_set" and args["arguments"][1]["kind"]=="constraint_link_edit":
            edit=values[1]["value"]
            link=lambda x:None if x is None else ResourceArgument(self.receiver({"receiver":"object"},x))
            values=[values[0],link(edit["before"]),values[2],link(edit["after"])]
        if row["method"]=="parameter_set" and args["arguments"][1]["kind"]=="tag_parameter_edit":
            edit=values[1]["value"]
            values=[values[0],self.encode_parameter(edit["before"]),values[2],self.encode_parameter(edit["after"])]
        if row['method']=='parameter_set' and args['arguments'][1]['kind']=='constraint_reorder':
            edit=values[1]['value'];values=[values[0],ResourceArrayArgument(tuple(self.receiver({'receiver':'object'},x['target']) for x in edit['before'])),0,
                IndexBufferArgument(tuple(edit['order'])),target_payload(edit['before'])]
        if row["method"]=="parameter_set" and args["arguments"][1]["kind"]=="container_edit":
            item=values[1]
            values[1]=self.encode_parameter(item["value"]["after"])
            values.extend(self.container_patch(item))
        if row["method"]=="set_take_camera" and values[1] is not None:
            values[1]=ResourceArgument(EDITOR_CAMERA if values[1]==self.namespace+":editor" else self.receiver({"receiver":"element"},values[1]))
        if row["method"]=="description_at" and type(values[0]) is dict:
            if "offset" in values[0]:values=description_pages.encode(values[0])
            else:values[0]=values[0]["metadata"] if "metadata" in values[0] else "identifier_at:"+str(values[0]["identifier_at"])
        if row["method"] in ("track_move_key","track_delete_key"):values=curve_values.timeline_edit(values[0],values[1:],self.namespace)
        if row["method"]=="track_set_key":values=curve_values.replacement(*values)
        if row["method"]=="track_add_key":values=curve_values.encode(*values)
        if row["method"]=="alloc_track" and type(values[0]) is dict:
            values=[values[0]["path"],"xyzrgb".index(values[0]["component"])]
        if row["method"]=="alloc_spline":
            values=self.spline_values(*values)
        if row["method"]=="mesh_create_ngon":
            values=[IndexBufferArgument(tuple(values[0]))]
        if row["method"] in ATTRIBUTE_WRITES:values=attribute_write(row["method"],*values)
        if row["method"]=="mesh_point_write":
            values=self.point_write_values(*args["arguments"])
        if row["method"]=="modeling_command":
            command,mode,selection,settings=args["arguments"]
            indices=None if selection=="current" else IndexBufferArgument(tuple(selection))
            values=[command,("all",*COMPONENT_MODES).index(mode),indices,RealBufferArgument(tuple(modeling_request(command,mode,selection,settings)))]
        if row["method"]=="mesh_selection_slice":
            values[0]=1+PAGE_MODES.index(values[0])
        receiver=self.receiver(row,args["receiver_id"])
        if row['method']=='cache_message' and type(values[1]) is dict:
            action=values[1]
            if action['action']=='constraint_delete_target':
                prior=action['before']
                # Preserve the assigned-only wire format. A negative count
                # encodes an empty slot without issuing a null resource ID.
                counts=[len(p['flags']) if p['target'] is not None else -1-len(p['flags']) for p in prior]
                values=[values[0],action['path'],3,ResourceArrayArgument(tuple(self.receiver({'receiver':'object'},p['target']) for p in prior if p['target'] is not None)),
                        IndexBufferArgument((action['index'],*counts)),
                        target_payload(prior)]
            else:values=[values[0],action['path'],1 if action['action']=='constraint_add_target' else 2]
        if row["method"] in ("track_delete_key","track_move_key") and len(values[0].values)>4090:
            status,result=self.pla_exchange(ident,receiver,values)
        elif row["method"] in ("alloc_polygon","resize_polygon"):
            status,result=self.mesh_exchange(ident,receiver,args)
        else:
            status,result=self.worker.exchange_contextual(ident,receiver,values)
        if status!="verified":return {"status":status}
        codec=row["result_type"]
        if row["method"]=="modeling_command" and COMMANDS[args["arguments"][0]]["post"]=="detached_polygon":
            if len(result)!=1 or type(result[0]) is not ResourceArgument or not 0x40000000<result[0].id<0x4ffffffe:
                raise RuntimeError("native detached modeling result")
            value=self.namespace+":d"+str(result[0].id)
        elif row["method"]=="modeling_command" and COMMANDS[args["arguments"][0]]["post"] in SELECTION_POSTS:
            if len(result)==1 and type(result[0]) is int and BULK_LIMIT<result[0]<=MAX_INDEX:
                command,mode=args["arguments"][:2]
                if COMMANDS[command]["post"]=="selection_convert":mode={"point":"polygon","polygon":"point"}[mode]
                value={"count":result[0],"mode":mode}
            else:
                value=self.selection_indices(result)
        elif codec=="selection_page":
            if len(result)!=1 or type(result[0]) is not IndexBufferArgument or not result[0].values:
                raise RuntimeError("native selection page receipt")
            total=result[0].values[0]
            _,offset,size=args["arguments"]
            if type(total) is not int or not offset<=total<=MAX_INDEX or len(result[0].values)-1!=min(size,total-offset):
                raise RuntimeError("native selection page size")
            value={"count":total,"indices":self.selection_indices(result,1)}
        elif codec=="modeling_description":
            if len(result)!=1 or type(result[0]) is not IndexBufferArgument:raise RuntimeError("native modeling description receipt")
            data=result[0].values
            settings=COMMANDS[args["arguments"][0]]["settings"]
            if data==(0,):value={"registered_description_loaded":False,"settings":[]}
            elif len(data)==1+4*len(settings) and data[0] in (1,2):
                observed=[]
                for i,(symbol,kind,lo,hi) in enumerate(settings):
                    state,hidden,editable,choices=data[1+4*i:5+4*i]
                    if state not in (0,1,2) or any(v not in (-1,0,1) for v in (hidden,editable,choices)) or (state==0 and (hidden,editable,choices)!=(-1,-1,-1)) or (state!=0 and hidden==-1) or (kind!="enum" and choices!=-1):raise RuntimeError("invalid native modeling description metadata")
                    observed.append({"symbol":symbol,"type_status":("missing","matches","mismatch")[state],"hidden":None if hidden==-1 else bool(hidden),"editable":None if editable==-1 else bool(editable),"choices_match":None if choices==-1 else bool(choices)})
                value={"registered_description_loaded":True,"description_source":"tool_plugin" if data[0]==2 else "registered_resource","settings":observed}
            else:raise RuntimeError("native modeling description shape")
        elif codec in ("cache_page","pla_page"):
            if codec=="pla_page":value=curve_values.snapshot_page(result,*values[-2:],True)
            elif len(values)>2 and type(values[2]) is int and values[2]==2:value=curve_values.cache_tree_page(result,*values[:2])
            elif len(values)>2 and type(values[2]) is int and values[2]==3:value=curve_values.cache_transform_page(result,*values[:2])
            elif len(values)>2 and values[2]:value=curve_values.face_page(result,*values[:2])
            else:value=curve_values.snapshot_page(result,*values[:2],False)
        elif codec=="int64":
            if len(result)!=1 or type(result[0]) is not Int64Argument or not -2**63<=result[0].value<2**63:raise RuntimeError("invalid graph int64")
            value=str(result[0].value)
        elif codec=="sdk_id":
            if len(result)!=1 or type(result[0]) is not str or len(result[0])>94 or re.fullmatch(r"[A-Za-z0-9._@-]+",result[0]) is None:raise RuntimeError("invalid graph identifier")
            value=result[0]
        elif codec=="field_page":
            if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("field page receipt")
            raw=result[0].values
            if len(raw)<3 or any(type(x) is not float or not math.isfinite(x) for x in raw):raise RuntimeError("field page values")
            total,offset,flags=raw[:3]
            if not all(x.is_integer() for x in (total,offset,flags)) or not values[1]==offset<=total<=1024 or not -2**31<=flags<2**31 or len(raw)!=3+11*min(values[2],int(total-offset)):
                raise RuntimeError("field page header")
            layers=[]
            for i in range((len(raw)-3)//11):
                parent,branch,sibling,kind,mask,flags1,channels,strength,blend,target,secondary=raw[3+11*i:14+11*i]
                index=int(offset)+i
                if (not all(x.is_integer() and -2**31<=x<2**31 for x in (parent,branch,sibling,kind,mask,flags1,channels,blend,target,secondary)) or
                    not -1<=parent<index or branch not in (0,1,2) or (parent==-1)!=(branch==0) or not 0<=sibling<1024 or kind<=0 or mask not in (0,1) or not 0<=target<=9999):
                    raise RuntimeError("field layer identity")
                layers.append(dict(index=index,parent=None if parent==-1 else int(parent),branch=("root","child","mask")[int(branch)],
                    sibling=int(sibling),type=int(kind),has_mask=bool(mask),flags=int(flags1),channels=int(channels),strength=strength,
                    blending_mode=int(blend),linked=self.namespace+":e"+str(int(target)) if target else None,secondary_type=int(secondary)))
            value=dict(count=int(total),offset=int(offset),flags=int(flags),layers=layers)
        elif codec=="joint_rest":
            length=49
            lo,hi=(-1e12,1e12)
            if len(result)!=1 or type(result[0]) is not RealBufferArgument or len(result[0].values)!=length or any(type(v) is not float or not lo<=v<=hi for v in result[0].values):
                raise RuntimeError("invalid native rig receipt")
            value=list(result[0].values)
        elif row["method"]=="joint_weight_count":
            if len(result)!=1 or type(result[0]) is not int or not 0<=result[0]<=MAX_INDEX:
                raise RuntimeError("invalid joint weight count")
            value=result[0]
        elif codec=="sparse_weights":
            if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("sparse weight receipt")
            raw=result[0].values
            if len(raw)<3 or any(type(v) is not float or not math.isfinite(v) for v in raw):
                raise RuntimeError("sparse weight values")
            total,offset,points=raw[:3]
            if (not all(v.is_integer() for v in raw[:3]) or not values[1]==offset<=total<=points<=MAX_INDEX
                    or len(raw)!=3+2*min(values[2],int(total-offset))):
                raise RuntimeError("sparse weight header")
            seen=set();entries=[]
            for point,weight in zip(raw[3::2],raw[4::2]):
                if not point.is_integer() or not 0<=point<points or point in seen or not 0<=weight<=1:
                    raise RuntimeError("sparse weight entry")
                seen.add(point);entries.append(dict(point=int(point),weight=weight))
            value=dict(count=int(total),offset=int(offset),points=int(points),entries=entries)
        elif codec=="joint_map_page":
            if len(result)!=1 or type(result[0]) is not RealBufferArgument:raise RuntimeError("joint map page receipt")
            raw=result[0].values
            if len(raw)<2 or any(type(v) is not float or not math.isfinite(v) for v in raw):raise RuntimeError("joint map page values")
            total,offset=raw[:2]
            if (not total.is_integer() or not offset.is_integer() or not values[1]==offset<=total<=MAX_INDEX or
                    len(raw)!=2+min(values[2],int(total-offset)) or any(not 0<=v<=1 for v in raw[2:])):
                raise RuntimeError("joint map page header")
            value=dict(count=int(total),offset=int(offset),weights=list(raw[2:]))
        elif codec in ("real_buffer","index_buffer"):
            motion=row["method"] in MOTION_WIDTH
            width=(MOTION_WIDTH if motion else SLICE_WIDTH)[row["method"]]
            kind=RealBufferArgument if codec=="real_buffer" else IndexBufferArgument
            if len(result)!=1 or type(result[0]) is not kind or len(result[0].values)!=args["arguments"][-1]*width:
                raise RuntimeError("native mesh slice receipt")
            value=list(result[0].values)
            if codec=="index_buffer" and any(type(i) is not int or not 0<=i<=MAX_INDEX for i in value):raise RuntimeError("native mesh index bounds")
            if codec=="real_buffer" and any(type(x) is not float or not math.isfinite(x) for x in value):raise RuntimeError("native mesh coordinate bounds")
            if row["method"]=="mo_long" and any(not x.is_integer() or not -2**31<=x<2**31 for x in value):
                raise RuntimeError("invalid MoData integer")
        elif row["method"] in ("insert_multipass","insert_multipass_child","take_render_data","effective_take_render_data","active_render_data","first_multipass","multipass_child","next_multipass","first_video_post","next_video_post"):
            if len(result)!=1 or type(result[0]) is not ResourceArgument:raise RuntimeError("render resource receipt")
            n=result[0].id
            if not 0x10000000<n<=0x10000200 and (n or row["method"] in ("insert_multipass","insert_multipass_child","active_render_data","effective_take_render_data")):raise RuntimeError("render identity")
            value=self.namespace+":r"+str(n) if n else None
        elif codec=="take_info":
            value=None
            if result:
                if len(result)!=1 or type(result[0]) is not IndexBufferArgument:raise RuntimeError("take receipt")
                raw=result[0].values
                if len(raw)<4:raise RuntimeError("take shape")
                index,parent,current,size=raw[:4]
                if (index!=values[0] or not (-1<=parent<index) or (parent==-1)!=(index==0) or current not in (0,1)
                        or size< -1 or len(raw)!=4+max(size,0)):raise RuntimeError("take identity")
                try:
                    name=None if size<0 else bytes(raw[4:]).decode("utf-8")
                    if name is not None:utf8_bytes(name)
                except ValueError as exc:raise RuntimeError("take name") from exc
                value=dict(index=index,parent=None if parent<0 else parent,current=bool(current),name=name)
        elif codec=="effective_camera":
            if len(result)!=1 or type(result[0]) is not IndexBufferArgument or len(result[0].values)!=2:
                raise RuntimeError("effective camera receipt")
            source,n=result[0].values
            if not 0<=source<=values[0] or not (1<=n<=9999 or n==EDITOR_CAMERA):raise RuntimeError("effective camera identity")
            value={"camera":self.namespace+(":editor" if n==EDITOR_CAMERA else ":e"+str(n)),"source_take":source}
        elif row["method"]=="take_camera" and len(result)==1 and result[0]==ResourceArgument(EDITOR_CAMERA):
            value=self.namespace+":editor"
        elif row["method"] in ("scene_camera","take_camera","instance_reference","weight_joint"):
            if len(result)!=1 or type(result[0]) is not ResourceArgument or not 0<=result[0].id<=9999:
                raise RuntimeError("invalid document object receipt")
            value=self.namespace+":e"+str(result[0].id) if result[0].id else None
        elif codec=="key_change":value=curve_values.receipt(result,values,self.namespace)
        elif codec=="curve_page":value=curve_values.decode(result,*values,namespace=self.namespace)
        elif codec=="description":
            selector=args["arguments"][0]
            if type(selector) is dict and "offset" in selector:value=description_pages.decode(selector,result,PATH)
            elif type(selector) is dict and "metadata" in selector:value=decode_metadata(selector["metadata"],result)
            elif not result:value=None
            elif len(result)==1 and type(result[0]) is str and "|" in result[0]:
                path,label=result[0].split("|",1)
                if not re.fullmatch(PATH,path):raise RuntimeError("native description path")
                if type(args["arguments"][0]) is dict:
                    if label and not re.fullmatch(IDENT,"ident:"+label):raise RuntimeError("native description identifier")
                    value={"path":path,"identifier":label or None}
                else:value={"path":path,"label":label}
            else:raise RuntimeError("native description receipt")
        elif codec=="parameter_value":
            if len(result)==1 and type(result[0]) is RealBufferArgument:
                raw=result[0].values
                if len(raw)<2 or raw[0] not in (-11,-10):raise RuntimeError("invalid parameter receipt")
                data=RealBufferArgument((1.,0.,1.,0.,0.,0.,0.,1.,raw[1],raw[0],*raw[2:]))
                container=curve_values.decode([data],0,1,self.namespace)["keys"][0]
                value=dict(kind=container["kind"],value=container["value"])
            elif len(result) in (3,12) and all(type(v) is float for v in result):value={"kind":"vector" if len(result)==3 else "matrix","value":result}
            elif len(result)==1 and type(result[0]) is ResourceArgument:
                n=result[0].id
                if 0x30000000<n<0x34000000:value={"kind":"shader_link","value":self.namespace+":s"+str(n)}
                elif 0<=n<=9999:value={"kind":"link","value":self.namespace+":e"+str(n) if n else None}
                else:raise RuntimeError("invalid parameter link identity")
            elif len(result)==1 and type(result[0]) is FlaggedLinksArgument:
                links=result[0]
                if any(not 1<=n<=9999 for n,_ in links.items):raise RuntimeError("invalid flagged link identity")
                value={"kind":"flagged_links","value":{"flag_count":links.flag_count,"default_flags":links.default_flags,
                    "items":[{"receiver_id":self.namespace+":e"+str(n),"flags":flags} for n,flags in links.items]}}
            elif len(result)==1 and type(result[0]) is Int64Argument:value={"kind":"int64","value":str(result[0].value)}
            elif len(result)==1 and type(result[0]) is Utf8Argument:value={"kind":"text","value":result[0].value}
            elif len(result)==1 and type(result[0]) is TimeArgument:value={"kind":"time","value":{"numerator":result[0].numerator,"denominator":result[0].denominator}}
            elif len(result)==1 and type(result[0]) in (bool,int,float,str):
                value={"kind":{bool:"bool",int:"int32",float:"real",str:"text"}[type(result[0])],"value":result[0]}
            else:raise RuntimeError("native parameter receipt")
        elif codec in ("void","optional_text","plugin_type") and not result:value=None
        elif codec=="matrix":
            if len(result)!=12 or not all(type(v) is float and math.isfinite(v) and abs(v)<=1e12 for v in result):
                raise RuntimeError("matrix receipt")
            value=result
        elif codec=="vector" and len(result)==3 and all(type(v) is float for v in result):value=result
        elif len(result)==1:
            value=result[0]
            if codec=="resource":
                if type(value) is not ResourceArgument or not (0<=value.id<=9999 or 0x20000000<value.id<0x30000000 or 0x30000000<value.id<0x34000000 or 0x34000000<value.id<0x38000000 or 0x40000000<value.id<0x7ffffffe or 0x80000000<value.id<=0xffffffff):raise RuntimeError("external resource receipt")
                prefix=":g" if value.id>0x80000000 else ":d" if value.id>0x40000000 else ":a" if value.id>0x34000000 else ":s" if value.id>0x30000000 else ":t" if value.id>0x20000000 else ":e"
                value=(self.namespace+prefix+str(value.id)) if value.id else None
            elif type(value) is not {"text":str,"optional_text":str,"plugin_type":int,"int32":int,"seconds":float,"real":float,"bool":bool}[codec]:raise RuntimeError("external result codec")
        else:raise RuntimeError("external result arity")
        out={"value":value}
        if row["method"]=="cache_message" and type(args['arguments'][1]) is str:
            if value is not True:raise RuntimeError("native cache-mode receipt")
            self.cache_changed=True
        if row["method"]=="evaluate":
            if value is not True:raise RuntimeError("native evaluation receipt")
            self.evaluated=True
        if row["method"] in ("save_copy","polygonize"):
            if value is not True:raise RuntimeError("external save receipt")
            path=self.worker.directory/("external-evaluated.c4d" if row["method"]=="polygonize" else "external-cached.c4d" if self.cache_changed else "external-result.c4d")
            if getattr(self.worker,"identity",None) is None:
                checksum=digest(path,512*1024*1024)
            elif row["method"]=="save_copy" and not self.cache_changed:
                from host.cinema4d.external_checkpoint import publish
                checksum=publish(self.worker.directory,self.worker.identity,self.namespace,self.seq)["scene_sha256"]
            else:
                from host.cinema4d.external_checkpoint import publish_manifest
                kind="evaluated" if row["method"]=="polygonize" else "cached"
                checksum=publish_manifest(self.worker.directory,self.namespace,kind)["sha256"]
            out["artifact"]={"path":str(path),"sha256":checksum}
            self.worker.scene=out["artifact"];self.closed=True
        return {"status":"verified","result":out}
