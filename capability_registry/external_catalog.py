"""Reviewed external-document contracts; no host imports or execution."""
from capability_registry.registry import key_for

MAX_GEOMETRY=1_000_000
VECTOR={"type":"array","items":{"type":"number","minimum":-1e9,"maximum":1e9},"minItems":3,"maxItems":3}
IDENT={"type":"string","minLength":1,"maxLength":80}
NAME={"type":"string","minLength":1,"maxLength":256}
INDEX={"type":"integer","minimum":0,"maximum":MAX_GEOMETRY-1}
VALUE={"anyOf":[{"type":"number"},{"type":"boolean"},{"type":"string"},VECTOR]}
SCHEMAS={
    "inventory":("read",{}, "Inspect complete loaded object and material inventory with scoped IDs."),
    "search_scene":("read",{"query":{"type":"string","maxLength":128},"offset":{"type":"integer","minimum":0,"maximum":4096},"limit":{"type":"integer","minimum":1,"maximum":128}},"Search objects by name or type with stable handles, hierarchy and a bounded page."),
    "evaluate_geometry":("read",{"object_id":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000}},"Evaluate a disposable document clone at a frame and inspect actual generator/deformer point geometry, local bounds and topology counts."),
    "sample_evaluated_geometry":("read",{"object_id":IDENT,"frames":{"type":"array","minItems":1,"maxItems":8,"items":{"type":"integer","minimum":-100000,"maximum":100000}}},"Sample ordered frames on independent disposable document clones; return compact geometry fingerprints and evaluated source transforms, not simulation replay."),
    "get_transform":("read",{"object_id":IDENT},"Read floating-point relative position, rotation and scale."),
    "set_transform":("write",{"object_id":IDENT,"position":VECTOR,"rotation":VECTOR,"scale":VECTOR},"Set relative transform on an unanimated object; verify readback."),
    "rename_object":("write",{"object_id":IDENT,"name":NAME},"Rename one object without changing its hierarchy."),
    "reparent_object":("write",{"object_id":IDENT,"parent_id":{"type":"string","maxLength":80}},"Move a static object hierarchy while retaining world transform; empty parent means document root."),
    "duplicate_object":("write",{"object_id":IDENT,"name":NAME},"Clone a static leaf object and allocate a new stable identity."),
    "delete_object":("write",{"object_id":IDENT},"Delete an explicitly selected static leaf; other document links are not certified."),
    "duplicate_subtree":("write",{"object_id":IDENT,"name":NAME},"Clone a reviewed subtree using the SDK alias translator."),
    "delete_subtree":("write",{"object_id":IDENT,"expected_count":{"type":"integer","minimum":1,"maximum":4096}},"Delete a subtree only under a locally reviewed reference-integrity contract."),
    "create_reviewed_object":("write",{"factory":IDENT,"parent_id":{"type":"string","maxLength":80},"name":NAME},"Allocate and insert an object through a locally reviewed factory."),
    "create_polygon_mesh":("write",{"name":NAME,"parent_id":{"type":"string","maxLength":80},"points":{"type":"array","minItems":3,"maxItems":4096,"items":VECTOR},"polygons":{"type":"array","minItems":1,"maxItems":4096,"items":{"type":"array","minItems":3,"maxItems":4,"items":INDEX}}},"Create a detached editable triangle/quad mesh with verified point and face readback and scoped identity."),
    "get_geometry":("read",{"object_id":IDENT},"Read editable point and polygon counts."),
    "get_point":("read",{"object_id":IDENT,"index":INDEX},"Read one mesh or spline point."),
    "set_point":("write",{"object_id":IDENT,"index":INDEX,"value":VECTOR},"Edit one point without changing geometry topology."),
    "get_polygon":("read",{"object_id":IDENT,"index":INDEX},"Read a triangle or quadrilateral polygon."),
    "set_polygon":("write",{"object_id":IDENT,"index":INDEX,"indices":{"type":"array","minItems":3,"maxItems":4,"items":INDEX}},"Replace one polygon without resizing the mesh."),
    "get_mesh":("read",{"object_id":IDENT},"Read bounded mesh point and triangle/quad arrays."),
    "replace_mesh":("write",{"object_id":IDENT,"points":{"type":"array","minItems":3,"maxItems":4096,"items":VECTOR},"polygons":{"type":"array","minItems":1,"maxItems":4096,"items":{"type":"array","minItems":3,"maxItems":4,"items":INDEX}}},"Resize and replace a tagless non-n-gon polygon mesh."),
    "triangulate_mesh":("write",{"object_id":IDENT},"Split quads into triangles using a deterministic diagonal on a tagless non-n-gon mesh."),
    "triangulate_uv_mesh":("write",{"object_id":IDENT},"Triangulate a non-n-gon mesh and remap its sole UVW tag."),
    "create_ngons":("write",{"object_id":IDENT,"expected_ngons":{"type":"integer","minimum":1,"maximum":4096}},"Run SDK untriangulate with n-gons on a tagless static mesh; verify expected count."),
    "get_ngons":("read",{"object_id":IDENT},"Inspect SDK polygon-to-n-gon grouping."),
    "get_uv":("read",{"object_id":IDENT,"index":INDEX},"Read four corners of an existing unambiguous UVW tag."),
    "set_uv":("write",{"object_id":IDENT,"index":INDEX,"corners":{"type":"array","minItems":4,"maxItems":4,"items":VECTOR}},"Edit existing UVW polygon corners."),
    "inspect_shaders":("read",{"material_id":IDENT},"Inventory classic shader hierarchy and known bitmap filename labels."),
    "inspect_node_material":("read",{"material_id":IDENT},"Inspect nodes in known Standard and Redshift material spaces."),
    "get_reviewed_graph":("read",{"material_id":IDENT,"graph":IDENT},"Read nodes and explicit connections of a locally reviewed graph space."),
    "edit_reviewed_graph":("write",{"material_id":IDENT,"graph":IDENT,"recipe":IDENT},"Apply a locally installed graph topology recipe with exact before/after graph checks."),
    "get_node_port":("read",{"material_id":IDENT,"port":IDENT},"Read a locally reviewed numeric node port."),
    "set_node_port":("write",{"material_id":IDENT,"port":IDENT,"value":{"type":"number"}},"Change a locally reviewed numeric node port default."),
    "inspect_description":("read",{"object_id":IDENT},"Inspect visible SDK description metadata, without invoking unreviewed getters."),
    "inspect_assets":("read",{},"Resolve document asset references without dialogs; report basename and availability."),
    "get_bitmap_asset":("read",{"material_id":IDENT,"shader":INDEX},"Read a classic bitmap shader asset name."),
    "set_bitmap_asset":("write",{"material_id":IDENT,"shader":INDEX,"asset":IDENT},"Set an existing bitmap shader to a locally provisioned asset token."),
    "package_scene":("write",{},"Package the scene and SDK-resolved assets into a separate verified project."),

    "get_render_settings":("read",{},"Read active render output size and renderer ID."),
    "set_render_size":("write",{"width":{"type":"integer","minimum":16,"maximum":8192},"height":{"type":"integer","minimum":16,"maximum":8192}},"Edit active render dimensions, retaining renderer and other settings."),
    "get_render_options":("read",{},"Inspect current render engine, multipass switch and frame range."),
    "set_render_options":("write",{"engine":{"type":"string","enum":["standard","redshift"]},"multipass":{"type":"boolean"},"first":{"type":"integer","minimum":-100000,"maximum":100000},"last":{"type":"integer","minimum":-100000,"maximum":100000}},"Set reviewed renderer and range; require an installed renderer."),
    "render_frames":("read",{"camera_id":IDENT,"first":{"type":"integer","minimum":-100000,"maximum":100000},"last":{"type":"integer","minimum":-100000,"maximum":100000},"width":{"type":"integer","minimum":64,"maximum":256},"height":{"type":"integer","minimum":64,"maximum":256}},"Render up to eight independent PNG frames from a disposable document copy."),
    "render_multipass":("read",{"camera_id":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000},"width":{"type":"integer","minimum":64,"maximum":256},"height":{"type":"integer","minimum":64,"maximum":256}},"Render current reviewed engine and configured multipass layers to separate verified PNG files."),
    "create_standard_material":("write",{"name":NAME,"color":VECTOR},"Create a classic standard material with reviewed RGB color and a stable scoped material identity."),
    "get_material_assignment":("read",{"object_id":IDENT},"Read the single whole-object texture tag's material identity; reject ambiguous or restricted assignments."),
    "assign_standard_material":("write",{"object_id":IDENT,"material_id":IDENT},"Attach a new whole-object standard material texture tag to reviewed static geometry with no existing texture tag."),
    "get_material_color":("read",{"material_id":IDENT},"Read standard material base color."),
    "set_material_color":("write",{"material_id":IDENT,"value":VECTOR},"Edit standard material base color without rebuilding shaders or tags."),
    "discover_parameters":("read",{"object_id":IDENT},"List reviewed parameters supported on the actual receiver."),
    "get_parameter":("read",{"object_id":IDENT,"parameter":IDENT},"Read one locally reviewed parameter."),
    "set_parameter":("write",{"object_id":IDENT,"parameter":IDENT,"value":VALUE},"Set a reviewed parameter with native type, metadata and readback checks."),
    "get_keyframe":("read",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000}},"Read an existing exact reviewed scalar animation key at the document FPS."),
    "set_keyframe":("write",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000},"value":{"type":"number"}},"Edit an existing reviewed scalar key without creating or replacing animation tracks."),
    "upsert_keyframe":("write",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000},"value":{"type":"number"},"interpolation":{"type":"string","enum":["linear","step","spline"]}},"Create or update a reviewed scalar value track/key with explicit interpolation."),
    "get_keyframe_interpolation":("read",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000}},"Read existing reviewed scalar key value and interpolation."),
    "upsert_vector_keyframe":("write",{"object_id":IDENT,"channel":{"type":"string","enum":["position","rotation","scale"]},"frame":{"type":"integer","minimum":-100000,"maximum":100000},"value":VECTOR,"interpolation":{"type":"string","enum":["linear","step","spline"]}},"Insert synchronized XYZ value keys for a reviewed transform channel."),
    "get_keyframe_tangents":("read",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000}},"Read exact scalar key tangent times and values."),
    "set_keyframe_tangents":("write",{"object_id":IDENT,"parameter":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000},"left_time":{"type":"number","minimum":-1000,"maximum":0},"right_time":{"type":"number","minimum":0,"maximum":1000},"left_value":{"type":"number"},"right_value":{"type":"number"}},"Set manual spline tangent offsets in seconds and native value units."),
    "begin_edit_transaction":("write",{},"Create a verified whole-document rollback snapshot."),
    "commit_edit_transaction":("write",{},"Commit the active edit transaction."),
    "rollback_edit_transaction":("write",{},"Restore the entire loaded document from its verified snapshot."),
    "save_scene":("write",{},"Save a separate native C4D copy and reopen to verify observed content."),
}

def contracts():
    return [{"id":key_for("external.document.v1:"+name),"name":name,"effect":effect,"description":description,
             "review_scope":"isolated_external_document","runtime_enabled":False,"adapter":"cinema_python_sdk",
             "input_schema":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False},
             "output_schema":{"type":"object"}} for name,(effect,fields,description) in SCHEMAS.items()]

