"""Reviewed external-document contracts; no host imports or execution."""
from capability_registry.registry import key_for

MAX_GEOMETRY=1_000_000
VECTOR={"type":"array","items":{"type":"number","minimum":-1e9,"maximum":1e9},"minItems":3,"maxItems":3}
IDENT={"type":"string","minLength":1,"maxLength":80}
NAME={"type":"string","minLength":1,"maxLength":256}
INDEX={"type":"integer","minimum":0,"maximum":MAX_GEOMETRY-1}
VALUE={"anyOf":[{"type":"number"},{"type":"boolean"},{"type":"string"},VECTOR]}
GRAPH_PATH={"type":"string","minLength":1,"maxLength":512}
def graph_step(op,**fields):
    props={"op":{"type":"string","enum":[op]},**fields}
    return {"type":"object","properties":props,"required":list(props),"additionalProperties":False}
GRAPH_STEPS={"type":"array","minItems":1,"maxItems":32,"items":{"anyOf":[
    graph_step("add",node=IDENT),graph_step("remove",node=IDENT),
    graph_step("connect",source=GRAPH_PATH,target=GRAPH_PATH),
    graph_step("replace_input",source=GRAPH_PATH,target=GRAPH_PATH),
    graph_step("disconnect",source=GRAPH_PATH,target=GRAPH_PATH)]}}
SCHEMAS={
    "discover_sdk_methods":("read",{"receiver_id":IDENT},"Discover installed reviewed native SDK signatures supported by a scoped receiver."),
    "get_attached_resources":("read",{"owner_id":IDENT,"factory":IDENT},"Read the reviewed state of attached resources under a durable object or material owner."),
    "create_attached_resource":("write",{"owner_id":IDENT,"factory":IDENT,"name":NAME,"values":{"type":"array","minItems":0,"maxItems":16,"items":VALUE}},"Allocate and attach a native tag or shader through a locally reviewed factory, with independent state and save/reopen checks."),
    "discover_native_resources":("read",{"owner_id":IDENT,"offset":{"type":"integer","minimum":0,"maximum":4096},"limit":{"type":"integer","minimum":1,"maximum":128}},"Enumerate owner-scoped tag, shader, track, curve and key leases. Leases expire on writes and do not persist across checkpoints."),
    "inventory":("read",{}, "Inspect complete loaded object and material inventory with scoped IDs."),
    "search_scene":("read",{"query":{"type":"string","maxLength":128},"offset":{"type":"integer","minimum":0,"maximum":4096},"limit":{"type":"integer","minimum":1,"maximum":128}},"Search objects by name or type with stable handles, hierarchy and a bounded page."),
    "evaluate_geometry":("read",{"object_id":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000}},"Evaluate a disposable document clone at a frame and inspect actual generator/deformer point geometry, local bounds and topology counts."),
    "sample_sequential_geometry":("read",{"object_id":IDENT,"first":{"type":"integer","minimum":-100000,"maximum":100000},"last":{"type":"integer","minimum":-100000,"maximum":100000}},"Evaluate up to sixteen consecutive frames twice on separate document clones, comparing bounded geometry and transform fingerprints; not solver or bake certification."),
    "sample_sequential_geometry_warmup":("read",{"object_id":IDENT,"warmup_first":{"type":"integer","minimum":-100000,"maximum":100000},"first":{"type":"integer","minimum":-100000,"maximum":100000},"last":{"type":"integer","minimum":-100000,"maximum":100000}},"Evaluate two sequential clone passes with up to sixteen explicit warm-up frames before up to sixteen sampled frames; compare observations, not solver or bake certification."),
    "sample_evaluated_geometry":("read",{"object_id":IDENT,"frames":{"type":"array","minItems":1,"maxItems":8,"items":{"type":"integer","minimum":-100000,"maximum":100000}}},"Sample ordered frames on independent disposable document clones; return compact geometry fingerprints and evaluated source transforms, not simulation replay."),
    "inspect_resource_relationships":("read",{"object_id":{"type":"string","maxLength":80},"offset":{"type":"integer","minimum":0,"maximum":16384},"limit":{"type":"integer","minimum":1,"maximum":128}},"Inspect paginated scoped object-parent and texture-material links; an empty object ID selects the whole scene. Coverage is explicitly partial."),
    "sample_joint_pose":("read",{"object_id":IDENT,"frames":{"type":"array","minItems":1,"maxItems":8,"items":{"type":"integer","minimum":-100000,"maximum":100000}}},"Evaluate a bounded joint-only hierarchy at ordered frames on independent clones, returning scoped joints and evaluated world matrices."),
    "observe_mograph_clones":("read",{"object_id":IDENT,"frame":{"type":"integer","minimum":-100000,"maximum":100000},"offset":{"type":"integer","minimum":0,"maximum":4096},"limit":{"type":"integer","minimum":1,"maximum":128}},"Evaluate a reviewed Cloner on a document clone; inspect bounded native MoData matrix counts, fingerprints and a page of transient clone matrices."),
    "get_resource_links":("read",{"object_id":IDENT,"parameter":IDENT},"Read an ordered reviewed native resource-link property using scoped object IDs and flags."),
    "append_resource_link":("write",{"object_id":IDENT,"parameter":IDENT,"target_id":IDENT},"Append one reviewed same-document resource reference to a native link-list property; preserve existing entries."),
    "get_skin_weights":("read",{"object_id":IDENT},"Read bounded native weight maps, scoped joint links and bind matrices from one unambiguous weight tag."),
    "create_skin_weights":("write",{"object_id":IDENT,"joint_ids":{"type":"array","minItems":1,"maxItems":32,"items":IDENT},"weights":{"type":"array","minItems":1,"maxItems":32,"items":{"type":"array","minItems":1,"maxItems":4096,"items":{"type":"number","minimum":0,"maximum":1}}}},"Create native weight tag with reviewed same-document joints, normalized maps and bind-state readback; does not prove deformation."),
    "replace_skin_weights":("write",{"object_id":IDENT,"joint_ids":{"type":"array","minItems":1,"maxItems":32,"items":IDENT},"weights":{"type":"array","minItems":1,"maxItems":32,"items":{"type":"array","minItems":1,"maxItems":4096,"items":{"type":"number","minimum":0,"maximum":1}}}},"Replace normalized native weight maps for the same ordered joints, preserving bind state."),
    "get_transform":("read",{"object_id":IDENT},"Read floating-point relative position, rotation and scale."),
    "set_transform":("write",{"object_id":IDENT,"position":VECTOR,"rotation":VECTOR,"scale":VECTOR},"Set relative transform on an unanimated object; verify readback."),
    "reparent_object":("write",{"object_id":IDENT,"parent_id":{"type":"string","maxLength":80}},"Move a static object hierarchy while retaining world transform; empty parent means document root."),
    "duplicate_object":("write",{"object_id":IDENT,"name":NAME},"Clone a static leaf object and allocate a new stable identity."),
    "delete_object":("write",{"object_id":IDENT},"Delete an explicitly selected static leaf; other document links are not certified."),
    "duplicate_subtree":("write",{"object_id":IDENT,"name":NAME},"Clone a reviewed subtree using the SDK alias translator."),
    "delete_subtree":("write",{"object_id":IDENT,"expected_count":{"type":"integer","minimum":1,"maximum":4096}},"Delete a subtree only under a locally reviewed reference-integrity contract."),
    "create_reviewed_object":("write",{"factory":IDENT,"parent_id":{"type":"string","maxLength":80},"name":NAME},"Allocate and insert an object through a locally reviewed factory."),
    "create_polygon_mesh":("write",{"name":NAME,"parent_id":{"type":"string","maxLength":80},"points":{"type":"array","minItems":3,"maxItems":4096,"items":VECTOR},"polygons":{"type":"array","minItems":1,"maxItems":4096,"items":{"type":"array","minItems":3,"maxItems":4,"items":INDEX}}},"Create a detached editable triangle/quad mesh with verified point and face readback and scoped identity."),
    "create_linear_spline":("write",{"name":NAME,"parent_id":{"type":"string","maxLength":80},"points":{"type":"array","minItems":2,"maxItems":4096,"items":VECTOR},"closed":{"type":"boolean"}},"Create an editable single-segment linear spline with verified points and closure."),
    "get_linear_spline":("read",{"object_id":IDENT},"Read points and closure of a bounded single-segment linear spline."),
    "set_linear_spline_closed":("write",{"object_id":IDENT,"closed":{"type":"boolean"}},"Change closure on a static tagless single-segment linear spline with readback."),
    "get_geometry":("read",{"object_id":IDENT},"Read editable point and polygon counts."),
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
    "edit_native_graph":("write",{"material_id":IDENT,"graph":IDENT,"steps":GRAPH_STEPS},"Compose native node additions, removals and reviewed port connections/disconnections from the locally installed graph vocabulary; verify the exact resulting topology."),
    "get_node_port":("read",{"material_id":IDENT,"port":IDENT},"Read a locally reviewed numeric node port."),
    "set_node_port":("write",{"material_id":IDENT,"port":IDENT,"value":{"type":"number"}},"Change a locally reviewed numeric node port default."),
    "inspect_description":("read",{"object_id":IDENT},"Discover visible SDK description paths and stable property IDs for a scoped object or material; no property value is read."),
    "inspect_assets":("read",{},"Resolve document asset references without dialogs; report basename and availability."),
    "attach_color_bitmap":("write",{"material_id":IDENT,"asset":IDENT},"Attach a new classic bitmap shader to an empty standard material color channel using a provisioned asset token."),
    "get_color_bitmap":("read",{"material_id":IDENT},"Read the standard material color bitmap's provisioned asset token, verified digest and enabled state."),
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
    "get_parameter":("read",{"object_id":IDENT,"parameter":IDENT},"Read a reviewed parameter or an exact discovered SDK property ID allowed by the trusted receiver read policy."),
    "set_parameter":("write",{"object_id":IDENT,"parameter":IDENT,"value":VALUE},"Set a reviewed parameter by name or exact SDK property ID with native type, metadata and readback checks; discovery alone never grants writes."),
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

def contracts(reader_policy=(),writer_policy=()):
    from capability_registry.sdk_readers import native_contracts
    legacy=[{"id":key_for("external.document.v1:"+name),"name":name,"effect":effect,"description":description,
             "review_scope":"isolated_external_document","runtime_enabled":False,"adapter":"cinema_python_sdk",
             "input_schema":{"type":"object","properties":fields,"required":list(fields),"additionalProperties":False},
             "output_schema":{"type":"object"},"kind":("native_property_binding" if name in ("get_parameter","set_parameter","get_resource_links","append_resource_link") else
                 "composition" if name in ("set_transform","get_transform","get_geometry","create_polygon_mesh","create_linear_spline",
                    "create_standard_material","assign_standard_material","attach_color_bitmap","create_skin_weights",
                    "replace_skin_weights","replace_mesh","triangulate_mesh","triangulate_uv_mesh","upsert_vector_keyframe") else "runtime_operation")}
            for name,(effect,fields,description) in SCHEMAS.items()]
    return legacy+native_contracts(reader_policy,writer_policy)

