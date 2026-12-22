# Native functional parity: one headless execution architecture

## Architectural decision

Max is an alternative programmatic consumer of Cinema 4D's existing native functionality. The user-facing feature inventory is the target; the documented public native SDK is the execution boundary. Use the same native operations the application uses wherever a supported route exists, without the GUI itself. Keep the dedicated native owner, one Application Genome and the four generic MCP tools. Headless execution does not require a GUI. The separately authorized desktop attach mode binds an explicitly selected document and invokes the same public native owner on the main thread; see [desktop testing](desktop-live-testing.md). Do not use synthetic mouse/keyboard events, screenshots for navigation, arbitrary Python SDK execution, private ABI access, private keys/properties/messages or undocumented payloads. Do not recreate native creative algorithms.

A capability identifies an existing public native operation or registered command, not an agent-specific creative workflow. Distinguish operation identity from its execution strategy and required context. A documented public numeric command or plugin ID is not a private key; a discovered identifier alone is not proof of a supported invocation contract.

## Native execution strategies

| Strategy | Discovery | Execution boundary |
| --- | --- | --- |
| Runtime reflection | Public Maxon reflection packages, containers, functions and exact registered type identities | Invoke only when the public interface, receiver, argument/return types, lifetime and execution context are established |
| Generated native calls | Exact SDK declarations, compiler and link evidence | C++ generated typed adapters for non-reflected interfaces |
| Registered commands | Classic public plugin/command APIs and modern Maxon CommandClasses registries | Documented command context, availability and supported headless invocation; no arbitrary UI replay |
| Structured messages | Public node/tool description and message contracts | Explicitly typed documented payload, live receiver and independent postcondition |
| Registered resources/properties | Public plugin factories, descriptions, graph/node and asset registries | Native allocation, ownership, membership and typed value codecs |
| Evaluation/rendering | Public document, modeling, solver, cache and render APIs | Native owner-thread and worker lifecycle, documented dependencies and output verification |

These are execution strategies beneath the existing MCP interface, not six additional tools. Runtime reflection is an experiment until inventory and native execution are demonstrated; the generated compiler remains necessary for non-reflected public surfaces.

## Functional coverage and evidence

Maintain a user-facing feature inventory based on official product documentation and installed public registries. Link each feature to one or more canonical operation identities and a reproducible native scenario. Do not create a handcrafted wrapper per feature. Record documentation, SDK/host/plugin versions, required context and entitlements, execution strategy, candidate/compiled/linked/runtime-observed status and independent output evidence. Mark unresolved public routes, UI-required operations, absent plugins and undocumented/private-only paths separately. Do not count any of these as implemented. Measure functional coverage through reproducible headless outcomes, not a percentage inferred from header counts.

The next experimental milestone is bounded public runtime reflection and registered command inventory in the existing C++ worker, followed by exact typed invocation and independently observed native command scenarios. Preserve explicit review/evidence admission and licensing controls. Full GUI-feature coverage is an objective, not a guarantee that every feature exposes a public headless entry point.

## Enumerate surfaces

1. All SDK headers and exact compiler-resolved declarations: Classic Cinema API, Maxon interfaces, templates, enums, free functions and callbacks.
2. Runtime reflection and registered plugins, descriptions, assets, graph node spaces and commands: installed products and versions matter.
3. Contextual public operations: modeling and UV commands, typed messages, render settings and render execution. Use the explicit document/modeling APIs on the dedicated owner thread. Maxon's [command manual](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_command.html) cautions that UI CallCommand is intended for user interaction, not arbitrary asynchronous/headless command replay.
4. APIs outside the published SDK, UI-only features, licensing/entitlement requirements and unavailable renderer plugins: record as unavailable rather than bypassing them.

## Evidence and prioritization

Run `python -m binding_codegen.coverage --archive sdk.zip --out private-coverage` and optionally supply repeatable `--objects` and `--links` files from the matching SDK. The private ledger separates unique generated candidates, compile attempts, link exports by binary, and unmatched syntax observations by structural gap. These are not an exhaustive list of public functions, nor a percentage of GUI coverage. Do not ship raw SDK inventories publicly. For the next compiler pass, work through missing type/argument families rather than creative tool names. Compile deterministic candidate windows, preserve exact identity and inspect exports. A link does not authorize an invocation.

## Runtime milestones

| Layer | Required work and exit evidence |
| --- | --- |
| Unified owner | Same managed sequence for contextual and generated calls, then a shared external document owner with typed root/resource resolvers. Mixed calls, stale IDs and checkpoint guards tested. |
| Binding and bulk | Compiler-resolved enums, references, arrays, callbacks, output values, Maxon Result/Block and namespaced interfaces; bounded transport and large geometry read/write verified against live SDK buffers. |
| Command/message | Public SendModelingCommand and typed document-owned payloads with command-specific documented context, result ownership and independent structural verification. Never arbitrary UI CallCommand in the worker. |
| Value and graph | Shared typed registry for GeData and Maxon Data including colors, vectors, URLs, assets, gradients and other supported custom types; graph connections and readback across reopen. |
| Animation | Arbitrary reviewed animatable DescIDs, curves and key payloads, tangents, interpolation, live and reopened verification. |
| Assets/render | Locally staged or installed assets, dependency manifests, native RenderData and RenderDocument, bounded artifacts and diagnostics. |
| Simulation | Document-owned evaluated resources, typed solver inputs/outputs, bounded timeline and reproducible cache/playback evidence. |
| Continuous acceptance | Actual SDK build and separately authorized licensed creative scenarios; compare exact scene invariants and rendered artifacts. |

All agent actions remain search_capabilities, describe_capability, invoke_capability and invoke_batch. No per-creative-workflow wrapper or automatic elevation from discovery. A complete coverage ledger ultimately also needs runtime plugin/command availability and licensed invocation receipts; neither can be inferred from syntax.

Bulk transport increment: typed flat binary64 and signed Int32 buffers now traverse the existing correlated OB03 mailbox with an explicit element and aggregate frame bound. This does not by itself expose any new geometry function; attach reviewed shape/count and SDK buffer ownership adapters next.

Unified owner increment: generated read bindings now operate in both managed and external copy modes through a shared typed receiver adapter. Existing external canonical routes take precedence and conflicting reviews are rejected at compile-policy generation. External generated writes, nested resource families and arbitrary SDK buffers still require their own shared lifetime and persistence policies.

Counted geometry reader increment: compiler-generated const pointer result bindings can now copy bounded slices of known Vector/CPolygon element types through the shared bulk wire. The review selects the documented native count relation; no method-name allowlist or pointer on the wire. Independent licensed geometry fixtures and write/resize adapters remain outstanding.

Command inventory and execution increment: the coverage ledger records `MCOMMAND_`, `MDATA_`, `MSG_` and `IDM_` lexical observations, not resolved values or runtime availability. The shared checked command adapter is used by the existing typed cache message; a mutation cannot return success without independent observation. `SendModelingCommand` data/context/result ownership adapters and reviewed modeling policies remain to be integrated. Real SDK CI now produces the aggregate coverage summary (raw SDK-derived inventories remain private).

First runtime inventory increment: the native CLI can opt into bounded public classic command discovery, aggregate Maxon reflection and modern command registry counts, and an exact public reflected `IsPure` invocation probe. The existing search/describe tools can return observed classic commands distinctly from executable canonical signatures. Unclassified runtime reflection names and modern command keys are withheld until matched to documented public interfaces. No arbitrary command execution or GUI fallback is introduced. Next: public declaration/registry identity joins, reviewed reflected dispatch, and typed command context and observation.

Modern command discovery joins exact installed registry IDs with generated SDK declaration hypotheses (`MAXON_DECLARATION` in `CommandClasses`). Ambiguous declarations, private paths and unmatched runtime IDs are excluded. The result is searchable observation only, not a permission or proof of a documented headless context. Manual licensed acceptance records aggregate runtime inventory evidence.

### Modeling with the native SDK

Use an external document copy. The dedicated owner resolves the receiver and public SDK symbols, prepares [ModelingCommandData](https://developers.maxon.net/docs/cpp/2027_0_0/structcinema_1_1_modeling_command_data.html) and invokes Cinema 4D on the main thread. An uncertain mutation blocks further edits and artifact publication. A successful save requires independent reloading and comparison of the observed scene.

The public interface remains `search_capabilities`, `describe_capability`, `invoke_capability` and `invoke_batch`. Search accepts SDK signatures, method names, command and setting symbols, supported enum choices, and object type names. Use the returned capability ID and current session receiver. The names below identify methods in the catalog.

- `modeling_command` accepts `[symbol, mode, selection, settings]`. The [registry](../capability_registry/modeling_commands.py) generates the native table. Its `native_command_policies`, `native_enum_choices`, `setting_defaults` and `setting_constraints` appear on the described operation.
- `modeling_description` accepts a registered command symbol on the document. The native owner queries the tool plugin's public description first and falls back to the registered resource. A complete traversal records presence, type, visibility, editability and cycle evidence for each reviewed setting. Conflicting types or enum choices block execution. Some programmatic parameters have no description.
- The offline [SDK description inventory](../research_sdk/modeling_descriptions.py) relates public resource symbols and declared types to existing policies. Newly observed symbols need a reviewed execution contract. The adapter never runs a discovered arbitrary tool ID.

### Mesh transfer and budgets

Pass `[point_count, face_count, flat_xyz, flat_abcd]` to `alloc_polygon` on the document or `resize_polygon` on an inserted mesh. Each triangle repeats C in D. All other corners must be distinct and within the final point count. Coordinates must be finite with magnitude at most 10,000,000. Insert or free the detached allocation before the next edit. A resize requires a static tagless leaf with no component selections, hidden components or Phong breaks.

OB03 carries at most 1,365 points and 1,024 faces **per frame**. The host reserves the required sequence numbers and validates both full arrays before sending. The native owner checks offsets, dimensions, sequence, route and receiver while staging. Only the final frame can allocate or resize the SDK mesh. An interrupted upload cannot commit a prefix. Batch planning charges every frame. The complete input must satisfy `11 + 3 × points + 6 × faces ≤ 2,097,152`. A larger scene, selections and tags also consume the shared observation budget. JSON job files have a separate 2 MiB limit.

Use `mesh_point_count` and `mesh_face_count` to size reads. Slice arguments are `[offset, count]` in points or faces. Each point occupies three real values, each face four indices and each group one canonical ID. Group IDs come from the SDK polygon translation map. Position-only `mesh_point_write` accepts an offset and up to 1,365 XYZ triples on supported static leaves. It checks unchanged topology, component state and observed tags. Re-read all affected indices after a topology change.

### Command settings and verification

Supply every setting listed for the command, except the documented defaults. Use symbolic enum strings. The host and native owner both validate types and bounds. The current policies cover the following operations.

| Operation | Inputs and checks |
| --- | --- |
| Extrude and Inner Extrude | Select polygons or complete N-gon groups. Signed offsets have magnitude 0.001 through 1,000. Subdivisions range from 0 through 32. Extrude also accepts a bevel amount. |
| Bevel and Edge Cut | Bevel accepts point, polygon and edge selections. Choose offset, corner, rounding and miter modes, tension and depth. For `MDATA_BEVEL_SHAPING_MODE_USER`, supply `MDATA_BEVEL_SHAPING_SPLINE` as 2–32 normalized XY knots, e.g. `[[0,0],[0.4,0.8],[1,1]]`. X strictly increases from 0 to 1. Round mode defaults to an empty curve. Edge Cut supports offset, scale and 1–32 divisions. |
| Subdivide | Choose 1–5 levels, 1–16 simple subdivisions, Hyper mode and Catmull-Clark, Loop or Opposite pattern. Omitted pattern defaults to Catmull-Clark for older callers. Preflight uses a conservative growth estimate. |
| Knife | `MCOMMAND_KNIFE` takes two points, two direction vectors and an angle. `ID_MODELING_KNIFE_PLANE` supports local/world planes and rotation. `ID_MODELING_KNIFE_PATH` uses selected edges with loop/path and proportional/distance modes. The SDK excludes interactive [Line Cut from SendModelingCommand](https://developers.maxon.net/docs/cpp/2027_0_0/group___modeling_tools_parameters.html). |
| Weld and Delete | The Weld tool takes at least two points. For an explicit destination use `mesh_weld_points` with `[source,destination]`. The native [modeling kernel](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_modeling.html) commits the weld. The observer checks destination position, all surviving points and oriented faces. Delete checks surviving faces by position. |
| Mirror | Provide a plane point and unit normal. Choose replacement or duplication. The result must match reflected points and reversed winding. Snapping and weld-on-plane are disabled. |
| Bridge | In polygon mode use two disjoint isolated triangles or two such quads. In edge mode pass one half-edge seed per boundary loop and set `MDATA_BRIDGE_RESTRICT` to true. The owner traces disjoint, consistently wound loops of equal length on one mesh and selects both complete rings. For unequal lengths enable `MDATA_BRIDGE_USE_SMART_BRIDGE`. The patch must form one connected, consistently oriented annulus with exactly the requested boundaries. Options include reverse, spin and 0–16 subdivisions. The observer checks original faces, every connecting strip and the two end boundaries. For separate operands, Join first and read the resulting face IDs. |
| Triangulate | Both possible diagonals are accepted. Every unselected face, existing triangle and new oriented triangle is matched to its source. Ambiguous attribution fails. |
| N-gons | `mesh_create_ngon` takes one ordered loop of 3–4,096 distinct current point IDs on an untagged leaf. Omit the closing repetition. The SDK chooses tessellation. The observer verifies the requested oriented boundary, pre-existing groups and connectivity. `MCOMMAND_MELT` merges a selected region. `MCOMMAND_UNTRIANGULATE` groups triangles. `ID_NGON_REMOVE_MENU` dissolves groups. These three group edits require unchanged point and face buffers. |

### Component selection and face editing

In an external document copy, look up `SendModelingCommand(Int32,ModelingCommandData&) -> Bool` and `BaseSelect::IsSelected(Int32) const -> Bool` with `search_capabilities`. Use the IDs returned by discovery and the same live polygon object as `receiver_id`. The following table shows example `arguments` arrays for `invoke_capability`.

| Operation | Arguments |
| --- | --- |
| Grow from face 7 | `["MCOMMAND_SELECTGROW","polygon",[7],{}]` |
| Select the connected region containing the live selection | `["MCOMMAND_SELECTCONNECTED","polygon","current",{}]` |
| Inspect the first page via the BaseSelect read capability | `["polygon",0,4095]` |
| Shrink the live selection | `["MCOMMAND_SELECTSHRINK","polygon","current",{}]` |
| Disconnect a region along its boundary | `["MCOMMAND_DISCONNECT","polygon","current",{"MDATA_DISCONNECT_PRESERVEGROUPS":true}]` |
| Reverse one face after checking the new indices | `["MCOMMAND_REVERSENORMALS","polygon",[7],{"MDATA_REVERSENORMALS_USERNORMALS":false}]` |

- Grow, shrink and connected selection accept polygon, point and edge modes. The owner checks unchanged geometry, other component sets, hidden state and supported tag data. Grow must retain the input and shrink may only remove members. Connected selection must match complete vertex-connected islands with a seed. Inputs with hidden components in the selected mode are rejected. Edge IDs use `4*face+side`. A shared edge has one representative. The repeated triangle corner is invalid. The owner checks for invalid corners and edges shared by more than two polygons before using [Neighbor](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_neighbor.html) and rebuilds its mapping after the command.
- Explicit inputs accept up to 4,096 distinct indices. `"current"` reads the live component selection at invocation, including larger sets. Empty explicit selections work for inversion, `MCOMMAND_SELECTALL` and `MCOMMAND_DESELECTALL`. Select All and Deselect All check every resulting member. All mode requires `[]`. Loop/ring and Bridge require explicit ordered operands. N-gon selection is available only on policies listing that mode. A partially selected group cannot be read or reused as a whole N-gon.
- Selection commands return an array through 4,096 entries. Larger results return `{"count":4225,"mode":"point"}` for a 4,225-point selection. Read pages using `[mode,offset,size]` with size from 1 through 4,095. The offset counts selected entries. The result contains `count` and `indices`. Advance by the number of indices returned. Finish paging before mutating the mesh. Re-read topology and selection after edits.
- Disconnect and reverse normals require static triangle/quad leaves without hidden components, point or edge selections, or Phong breaks. Disconnect verifies an actual separation and matches original point partitions to resulting indices. Loose points are excluded. With preserve groups disabled, each selected face separates individually. Reverse normals verifies winding by polygon slot and preserves point positions. It can reverse authored normal vectors along with faces.

### Surface cleanup

`MCOMMAND_ALIGNNORMALS` checks consistent shared edge directions, preserved coordinates and cyclic face corners on an untagged mesh. Optimize with only `MDATA_OPTIMIZE_UNUSEDPOINTS` enabled verifies the exact surviving point set and oriented faces.

### Surface attributes and UVs

Supported static attributes are UVW, Phong, normal and vertex-map tags. Triangulation follows corner, pin and component mappings. Disconnect and normal reversal check the appropriate point weights and corner data. Growth checks cardinality, finite values, tag order, names, Phong settings, identifiable surviving corner values and weights at uniquely surviving positions. Hidden components, UV pins and explicit Phong breaks are excluded from growth. Interpolation on newly created elements remains the SDK's responsibility.

For example, call `mesh_project_uv` on an XY mesh with `["TEXTURETAG_PROJECTION_FLAT",[150,150,0],[0,0,0],[150,150,150]]`. The arguments are projection type, local position, rotation in radians and positive scale. The owner calls `GenerateUVW` with a temporary texture tag and the object's global matrix. Flat, cubic, cylindrical and spherical projections are supported. An existing single UVW tag retains its identity. Projection and `MCOMMAND_AUTOMATICUV` can initialize a missing UVW tag.

Use `MCOMMAND_UVUNWRAP` and `MCOMMAND_UVWELDRELAX` on the whole mesh or an explicit polygon selection. Match the polygon restriction flag to the mode. Use `MCOMMAND_PACKUVRASTERIZED` for single-mesh packing. UV operations reject pinned or multiple UVW sets, require changed coordinates and nonzero UV area on affected faces, and compare unselected corners, geometry and other supported attributes. `mesh_uv_slice` returns 12 real values per polygon in A/B/C/D order, up to 341 polygons per page. See [automatic UV options](https://developers.maxon.net/docs/cpp/2027_0_0/group___m_d_a_t_a___a_u_t_o_m_a_t_i_c_u_v.html) and the [UVWTag manual](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_uvwtag.html).

### Procedural sources and result ownership

`alloc_object` accepts an installed numeric object type or one of the [reviewed SDK names](../capability_registry/external.py). The worker resolves names to compiled constants and checks registration. Insert each object, set parameters using its live `description_at` paths, and read them back. To evaluate a generator, pass its receiver to `modeling_command` with the following arguments.

```json
["MCOMMAND_CURRENTSTATETOOBJECT","all",[],{
  "MDATA_CURRENTSTATETOOBJECT_INHERITANCE":false,
  "MDATA_CURRENTSTATETOOBJECT_KEEPANIMATION":false,
  "MDATA_CURRENTSTATETOOBJECT_NOGENERATE":false,
  "MDATA_CURRENTSTATETOOBJECT_LOD":1
}]
```

- Legacy `Oboole` takes two children. `Obooleangenerator` accepts two or more. `Osds`, `Osymmetry`, `Osymmetrygenerator`, `Oarray` and [Oremesh](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_oremesh.html) accept one child. Remesh accepts up to eight distinct existing editable spline guides. Use the live guide parameter path with `flagged_links`, preserving flag count and default flags. The owner checks the ordered references and flags on the clone and live document. Opaque per-entry data is excluded.
- Loft, Sweep, Lathe and Extrude can evaluate compatible existing static spline children. Static geometry can have Bend, Bulge, Shear, Taper, Twist, Spherify, Wrap, Melt or a supported Spline Deformer. Ordinary instance and spline-deformer links must resolve in the same document. The worker clones the document when needed and checks translated references. Cycles and unreviewed dependencies fail.
- Make Editable converts a supported static primitive. Split preserves the source and checks the selected oriented faces. Join takes a null with 2–16 static polygon children, then compares all transformed points and oriented faces. Join and Split accept matching static tag layouts. They compare UVs, pins, weights, normals and Phong metadata by transformed position and oriented corner. Normal tags require a translation-only basis. Explicit Phong breaks are excluded. These commands operate on temporary clones.
- Create open spline guides with `alloc_spline` using a flat array of 2–1,365 XYZ triples and `LINEAR`, `CUBIC`, `AKIMA`, `BSPLINE` or `BEZIER`. Insert the lease and use `description_at` with `["ID_REMESH_GUIDE_SPLINES",0]` to retrieve the link path.
- For animated deformers, create a track with `alloc_track` and `insert_track` on an animatable scalar property such as `BENDOBJECT_STRENGTH`. Use `track_add_key` with a new integer frame or rational time in seconds and a finite real value. Reacquire the track after every insertion. Existing frame keys are protected. To evaluate the result, set the document time before Current State to Object. The clone executes animation and cache passes with expressions disabled. Only nonempty scalar real value tracks on reviewed deformers are admitted. The result is a static sample at the requested time. The source curves stay on the live document.
- Insert or free each returned detached lease. Current State to Object can return a null/polygon hierarchy of at most 256 nodes and 32 levels. Multiple independent roots are grouped under one native null. The worker compares local and frozen transforms, topology, supported tags and ownership at transfer and reopen.

### Composing native resources

The names below refer to existing registry entries. Resolve their canonical IDs through discovery. Use the same external document copy throughout.

- Allocate `Ocamera`, `Olight` or a [spline primitive](../capability_registry/external.py) with `alloc_object`, then transfer the detached lease with `insert_object`.
- Pass `[{"identifier_at":0},0]` to `description_at` for the first visible supported path and SDK identifier. Advance the index up to 4095. A null result ends enumeration. A null identifier means the row has no representable public identifier. Numeric lookup still returns its label. The native scan budget includes hidden rows.
- Page visible properties with `[{"offset":0,"count":12},0]`. Page cycle labels with `[{"offset":0,"count":12,"choices":"<returned path>"},0]`. Use the returned `next_offset` until null. Each request reads the current description, so restart after changes. Pages accept 1–12 rows with a 65,536-entry scan budget. Labels over 94 UTF-8 bytes or containing control characters return null.
- A cycle group backed by a nested container can be opened by appending its row index to `group`, an array of up to eight indices. Empty strings are reported as separators. Unknown entries and groups preserve their numeric IDs. Only use candidate option IDs after checking the current property metadata.
- For a known resource name, use `["ident:ID_BASEOBJECT_REL_POSITION",0]`. Use the returned path with `parameter_get` and `parameter_set`. A name must match exactly one supported visible row. Resource availability depends on the receiver and its live description.
- To inspect a property before editing it, call `description_at` with `[{"metadata":"<returned path>"},0]`. The owner resolves that exact path again on the current receiver. A missing or hidden path returns null. The result includes the SDK data type, unit and animation mode IDs, current enablement, declared editability, minimum, maximum, exclusivity, step and ordered cycle IDs. Absent metadata is null. Limits and step may be scalars or XYZ arrays. The projection rejects duplicate cycle IDs and responses exceeding 4,096 numeric entries. Cycle IDs describe the container, including potential separators. Always check the actual write receipt.
- For a camera move, pass `{"path":"<returned vector path>","component":"x"}` as the single argument to `alloc_track`. Insert the lease with `insert_track`, then use `track_add_key` with an integer frame and finite value. Reacquire the track after each write using `first_track`, `next_track` and `track_description`. This supports real components of top-level animatable object and material vectors and colors. It does not expand the deformer evaluation policy.
- For a profile with a cutout, pass the following arguments to `alloc_spline` and insert the returned lease under an Extrude generator. Each segment consumes consecutive points. Do not repeat a closing point.

```json
[{"points":[0,0,0,100,0,0,100,100,0,0,100,0,25,25,0,25,75,0,75,75,0,75,25,0],
  "segments":[{"count":4,"closed":true},{"count":4,"closed":true}]},"LINEAR"]
```

For `BEZIER`, optional `handles` contains six numbers per point, the incoming and outgoing XYZ offsets relative to that point. Explicit handles support up to 682 points. Other profiles support up to 1,365 points. The original flat XYZ input remains valid.

### Modeling evidence and limits

The [licensed workflow](../.github/workflows/live-direct-native.yml) runs [modeling acceptance](../host/cinema4d/native_modeling_acceptance.py) and [additional cases](../host/cinema4d/native_modeling_cases.py). Cases cover all 60 registered command policies, a 6,561-point selection after multi-frame creation and resize, custom profiles, a target weld, an authored pentagon, projected UVs, a tagged seam and evaluated generators. Each run requires authorized Cinema 4D execution. The normal CI jobs test the codecs, observers and SDK build independently.

Runtime evidence is still needed for headless tool behavior, including path cuts, UV commands and generated tag combinations. The adapter rejects unsupported results, including unchanged UVs and unexpected retessellation. Incompatible tag layouts, expression-driven animation and arbitrary custom tag remapping remain outside the reviewed contracts. Growth, center weld and Optimize checks establish geometry validity and count constraints. They do not prove every tool-specific geometric outcome or the visual quality of a generated mesh.

### Independent modeling comparisons

The authorized [licensed acceptance workflow](../.github/workflows/live-direct-native.yml) runs a separate comparison session. The [SDK reference runner](../native/cinema4d/module_template/source/omni_modeling_reference.h) constructs its own 3×3 quad grids in temporary documents. It uses fixed public command IDs, explicit native settings and raw SDK reads. A local harness marker enables these fixtures. No new MCP command accepts reference inputs or arbitrary native IDs.

The [comparison harness](../host/cinema4d/modeling_parity.py) creates another grid through MCP and compares both inputs before editing. It checks six polygon selection commands, normal reversal, deletion and a negative extrusion followed by triangulation and subdivision. Each workflow step has a reference snapshot. The final workflow mesh and isolated results are checked again after saving and opening in another process.

Point positions have an absolute tolerance of 1e-7 per axis. The comparator requires a one-to-one mapping and preserves corner winding, shared point identities, polygon selection and group membership. It accepts reordered points, faces, cyclic starting corners and group IDs. It rejects uncertain correspondence above 4,096 candidate assignments. Alternative triangulations can fail this strict comparison even when the separate triangulation verifier considers them legal. These reference grids have no authored tags or N-gons.

The SDK coverage job reports candidate, binding and fixture counts in `coverage-summary.json` under `modeling_parity`. The private coverage file lists per-symbol gaps for reviewed policies and header definition candidates with `MCOMMAND_` or `ID_MODELING_` prefixes. Header scans cannot establish availability or enumerate all UI features. Offline runs always report zero matches. Successful licensed runs record matching cases, workflow status, reference digest and saved scene digest under `native_proof.differential` in `native-license-summary.json`. A match applies only to the tested fixture and settings.

The other 49 command policies use [pinned SDK settings](../native/cinema4d/module_template/source/omni_reference_cases.h) on a copy of the advanced fixture document immediately before MCP executes. A test-only marker pairs a reference with the live result after mutation or insertion. The two runs share the fixture input and bounded native observation code. This comparison can expose differences in command dispatch, evaluation and transfer. It cannot catch a shared observer bug or an incorrectly authored input. It requires identical component order and topology, and allows 1e-7 absolute drift in floating-point values. Equivalent reordered meshes can fail.

The comparison includes hierarchy order, relative and frozen transforms, component selections, hidden components, N-gons, Phong breaks and supported attributes where present (UVs, pins, normals, vertex weights and Phong settings). Current State to Object needs five matches covering Bend at zero and one second, Boolean, Symmetry and guided Remesh. The existing reopen checks run separately. The current inventory has 68 reference cases for 60 policies; these are implemented scenarios, not a record of licensed matches. Other modes, parameter ranges, tag combinations and large scenes remain open.

Each licensed case records one monotonic timing sample in nanoseconds. `sdk_ns` covers SendModelingCommand alone. `mcp_ns` includes the synchronous command request and response with native validation, excluding separate insertion and comparison calls. Neither measurement includes reference document setup. These samples are diagnostic and do not establish throughput or performance parity.


### Reviewed spline array bindings

The counted binding generator recognizes const Segment and Tangent array candidates on SplineObject. Select `segment_buffer` for count and closure pairs, or `tangent_buffer` for incoming and outgoing XYZ offsets. A review must establish the exact array length relation to GetSegmentCount or GetTangentCount respectively. Offset and count refer to elements. The typed response contains at most 4,096 scalar values. Generated candidates remain disabled until the existing owner and binary evidence checks pass.

### Numeric animation curves

Use the const `CTrack::GetCurve(CCURVE)` binding on a current track lease. Its `track_curve` projection takes a zero-based offset and a count of 1–256 keys. Follow `next_offset` until null. The result distinguishes an absent curve from an empty one and reports the SDK before, after and evaluation modes. Every numeric key has rational seconds, a value, interpolation and relative left and right tangent offsets. The existing snapshot budget is 4,096 keys per track. The document observer accepts up to 32,768 keys across tracks. See the data and PLA projections below.

The existing `CCurve::AddKey` binding accepts an integer frame or rational seconds within the first million frames. The second argument can be a number or a value with explicit `STEP`, `LINEAR` or `SPLINE` interpolation. This example adds a key at half a frame in a 24 fps document.

```json
[{"numerator":1,"denominator":48},
 {"value":4.5,"interpolation":"SPLINE",
  "left":{"time":{"numerator":-1,"denominator":96},"value":-2},
  "right":{"time":{"numerator":1,"denominator":96},"value":2}}]
```

Handles are optional as a pair and only apply to spline interpolation. Reacquire the lease after insertion. Insertion rejects existing times. A change to any previously observed key, including automatic tangent changes, fails verification and prevents saving that worker's copy.

### Replacing numeric keys

Use the existing object or material as the track owner. Pass `x`, `y` or `z` for vector components and `r`, `g` or `b` for color components. The SDK must resolve the requested component as an animatable parent with a real-valued channel.

1. Read a page with `track_curve` and copy the complete target key into `before`.
2. Make a separate copy called `after`. Change its value, interpolation or tangent offsets. Keep its exact time. The `track_set_key` binding accepts `[before, after]` on the track lease. The owner rejects a stale key before writing and verifies the whole observed numeric curve afterwards.
3. Store the returned pair. To undo, reacquire the same track and pass `[receipt.after, receipt.before]`. The inverse is conditional on the target still matching the receipt. A failed post-write verification prevents publication of the worker's copy.

This operation supports numeric keys with values and tangent offsets bounded to ±1e9. It preserves key times and uses the existing snapshot tolerance for floating-point observations. Changes to SDK-specific key flags outside the snapshot are unverified.

### Moving and deleting numeric keys

Read the complete key from `track_curve`. Pass `[key, {"numerator": 5, "denominator": 48}]` to `track_move_key` to move it to 5/48 seconds. A move can cross other keys. The destination must be unoccupied and within one million frames of zero. To reverse the move, reacquire the track and pass `[receipt.after, receipt.before.time]`. To remove a key, pass `[key]` to `track_delete_key`. Success returns true. Both operations verify the remaining keys. Automatic tangent changes can cause verification to fail and block publication.

### Tracks on tags and shaders

Use a live tag or shader handle for `first_track` or `alloc_track`. For insertion, pass the same owner ID and the detached track to `insert_track`. Only that pending insertion retains the original owner ID across allocation. Use the returned track handle for the next edit. Reacquire the owner and track after each key write. The native owner checks the membership path against the current document and compares curves by owner position when reopening the authored copy.

### Render view and lighting

Use `scene_camera` on the external document with no arguments and retain the returned resource ID or null. Pass a live camera ID to `set_scene_camera`, then restore the saved selection with the same operation. Null selects the editor camera. The native owner resolves the render view for each operation and checks the selected logical camera after reopening an authored copy. Switch away from a camera before removing it or its parent hierarchy.

For a [standard light](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_olight.html), inspect `ident:LIGHT_EXCLUSION_MODE` and `ident:LIGHT_EXCLUSION_LIST` with `description_at`. Use live cycle values for the mode. Read the list with `parameter_get`, retain its flag count and defaults, edit the ordered items and write the complete flagged-link value through `parameter_set`. The shared codec supports up to eight distinct object references. Lists with opaque item data permit only flag changes on unchanged membership.

### Cycle symbols and renderer properties

Cycle pages expose the SDK data type, optional integer payload and optional help symbol. The symbol comes from the top-level `DESC_CYCLESYMBOLS` entry with the same numeric ID. Nested choices have no inferred symbol. Use the choice ID as the property value. Unknown payloads remain opaque.

Call `active_render_data` on the document, then `first_video_post` on its result. Follow `next_video_post` until null. These handles accept `description_at`, `parameter_get` and `parameter_set` for visible supported parameters. Reacquire handles after changing renderers. The owner checks current membership, type, name and ordinal, and compares edited values after reopening. A renderer must expose a supported public description and value type.

Use `first_shader` and the shader traversal bindings on the light or material. Pass `{"kind":"shader_link","value":"<shader lease>"}` to `parameter_set` for a link on the same owner. Read the parameter again after the write to obtain a fresh lease. Clear it with `{"kind":"link","value":null}`. A shader from a different owner is rejected.

### Take cameras

Use `take_camera` with a zero-based depth-first index on the document. Index zero is the main take. Pass the index and a live document camera to `set_take_camera`. Null on a child restores inheritance. The binding reads the local override and leaves the current take unchanged. Use `effective_take_camera` for the inherited camera and its source take index. A session-scoped `:editor` token selects the render view’s editor camera. Traversal is bounded to 1,024 takes and 64 levels. See [BaseTake](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_base_take.html).

### Typed animation data

On a data track, `track_curve` returns records with `time`, `kind` and `value`. The supported kinds are `int32`, `int64` (decimal string), `real`, `vector`, `matrix`, `time` and `text` or `filename` (94 UTF-8 bytes). Matrices use offset followed by three basis vectors. Pass the complete record to `track_delete_key` or append a destination time for `track_move_key`. Numeric key replacement remains specific to numeric curves. Each page must fit 4,096 real values. Use at most 41 keys per request for maximum-length text keys. Unknown data fails observation before the write.

### Existing spline and mesh arrays

Each slice accepts an offset and record count. Each write accepts an offset and flat values. The limit is 4,096 numbers per call. Writes preserve array sizes and compare the complete observed geometry after the update.

| Slice | Write | Record |
|---|---|---|
| `spline_segment_slice` | `spline_segment_write` | Point count and closed flag 0 or 1. All segments together must still cover every point. |
| `spline_tangent_slice` | `spline_tangent_write` | Incoming XYZ and outgoing XYZ relative to the knot |
| `mesh_uv_slice` | `mesh_uv_write` | Four UVW triples in polygon corner order |
| `mesh_weight_slice` | `mesh_weight_write` | One weight from 0 through 1 per point |

Use an existing untagged spline without animation and explicit arrays. For mesh attributes, use one matching tag on a static leaf with supported UVW, vertex map, normal or Phong tags. The owner verifies other observed attributes, selections and topology. The observation budget still applies to the entire mesh.

### Modeling command review

The [public MCOMMAND index](https://developers.maxon.net/docs/cpp/2027_0_0/group___m_c_o_m_m_a_n_d.html) lists 56 symbols in the reviewed snapshot. The 60 registered policies include 49 of those symbols and 11 other tools. The [review ledger](../host/cinema4d/modeling_parity.py) groups the other 7 symbols by required checks for selection semantics, generated hierarchies, matrix extrusion, axis changes and spline remapping.

Use `MCOMMAND_SPLINE_REVERSE`, `MCOMMAND_SPLINE_MOVEUP`, `MCOMMAND_SPLINE_MOVEDOWN` or `MCOMMAND_SPLINE_HARDINTERPOLATION` with all mode, an empty selection and empty settings. These policies require a single static spline segment without tags, children, tracks, hidden points or selected points. Hard interpolation requires Bézier handles. The offline contract expects reverse to swap handle sides, up and down to rotate the knot order by one, and hard interpolation to zero both handles. A mismatch blocks publication. The licensed fixture will check those assumptions on a four-knot spline.

The same all-mode restrictions apply to `MCOMMAND_SPLINE_EQUALDIRECTION`, `MCOMMAND_SPLINE_EQUALLENGTH` and `MCOMMAND_SPLINE_SOFTINTERPOLATION`. Use at least three Bézier knots. The owner checks unchanged points and segment boundaries, finite handles and the requested length or alignment constraint. Soft interpolation checks nonzero inward handles at open ends. Exact SDK tangent values await the licensed comparisons.

Use `MCOMMAND_BREAKPHONG` and `MCOMMAND_UNBREAKPHONG` in edge mode with explicit edges or `current`. Supply empty settings. `MCOMMAND_PHONGTOSELECTION` takes an empty edge list and returns the selected edges. Read breaks with `mesh_selection_slice` in `phong_break` mode. Shared edges appear once, using their first face-side index. Writes require visible edges on a mesh without N-gons. The owner checks that both sides agree, preserves unrelated breaks, and verifies geometry, tags and other selection modes. The reference cases exercise both sides of the central quad's top edge on a 3-by-3 grid. Licensed comparisons remain pending.

For point or polygon visibility, pass a nonempty selection or `current` to `MCOMMAND_HIDESELECTED` or `MCOMMAND_HIDEUNSELECTED`. Pass an empty selection to `MCOMMAND_HIDEINVERT` or `MCOMMAND_UNHIDE`. All four take empty settings. Read the resulting mask through `mesh_selection_slice` with `hidden_point` or `hidden_polygon`. The offline checks cover mask membership and selection preservation outside hidden components. Licensed comparisons remain pending.

Use `MCOMMAND_SELECTPOLYTOPOINT` with polygon mode for the union of selected vertices and `MCOMMAND_SELECTPOINTTOPOLY` with point mode for fully selected faces. Both take empty settings and accept either explicit indices or `current`. The current policy excludes N-gons and checks that source membership is preserved. Page large results in the destination mode. The independent reference cases use the four vertices of the central quad on a 3-by-3 grid. Their licensed runs remain pending.

### Additional native projections

* Cycle version 3 accepts matrix tag 6 and UTF-8 filename tag 7. Matrices use offset followed by the three basis vectors. Each component is a finite double.
* `pla_slice` accepts a key index, a point offset and a maximum count of 454. It returns the key time, total point count, offset, XYZ triples and paired relative tangents when present. The track budget is 4,194,304 scalar values, with at most 1,048,576 per key including the three header values. A single key fits 349,524 positions or 116,508 positions with tangents. To move or delete a large key, concatenate the points and handles separately in page order and supply the full PLA value and time. The host sends ordered chunks. The owner validates sequence, receiver, operation, time and size before comparing the assembled snapshot with the live key. Failed staging leaves the curve untouched.
* `take_render_data` returns null on inheritance. `effective_take_render_data` follows the take's settings to their source. A write to inherited settings affects every take sharing the settings. Traverse sibling channels with `first_multipass` and `next_multipass` using the resulting render lease. Use `multipass_child` to descend up to 32 levels and `next_multipass` for siblings. The active render settings also support these calls. Reopen checks include the source take, settings name, channel position, type and name.
* Graph input defaults support Boolean, Int32, Float64, bounded printable text, vector, RGB color and matrix values. `graph_disconnect` requires an output and the exact input on the same graph. For shared endpoints the dispatcher uses the SDK value wire removal mode. The owner checks both sets of remaining peers before and after commit, then journals their paths and wires for reopen. Use `graph_connection_at` with direction 0 for inputs or 1 for outputs and a zero-based index up to 511. Use `graph_parent` to navigate upward and `graph_node_asset_at` to inspect asset IDs by native callback index. Pass `{"version": 0}` for the version at index zero. Reacquire all graph leases after a mutation.
* `instance_reference`, `instance_multi` and `instance_count` inspect native instances. The four instance slice operations copy current, deformed, undeformed or undeformed local matrices in pages of up to 341. Missing arrays are rejected. Read RGB triples with `instance_colors`. For `set_instance_matrix`, supply the index, the current global matrix and a replacement. The full array must match after writing. This operation is restricted to multi-instance objects without animation tracks. Instance source checks traverse child and instance dependencies. Reopen comparisons cover the source identity and current multi-instance matrices.
* `cache_points` and `deform_cache_points` read the evaluated root's local points, with a maximum of 454 per page. Each page reports frame, FPS, total count and offset. An absent cache returns null. Use `{"faces": 100}` instead of a point count to retrieve up to 100 polygon quadruples on a polygon cache root. The worker rejects invalid indices and time changes since the last evaluation.
* External sessions with a native identity write `artifact.json` beside the authored, cached or evaluated document. It binds the workspace, capability contract, source digest, output filename, byte count and digest. Only authored results also publish `checkpoint.json`. Loading requires an exact manifest match. Older contracts cannot resume against this version.

### Authoring and inspection limits

The external tag binding `set_bind_pose` invokes public
[`CAWeightTag::SetBindPose(BaseDocument*,Bool)`](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_c_a_weight_tag.html)
with the document inferred from the attached weight tag and one explicit
`false` argument for SDK Undo. It requires exactly one weight tag on a static
point object, scoped joints without tracks, and the geometry bind matrix
already matching the mesh global matrix. Computed rest matrices must form
valid inverse pairs, and their joint object matrices must match independently
captured current global matrices. Joint identities, weights, geometry and the
remaining observed scene must be preserved. A failed postcondition closes the
owner to further edits and saves. Reacquire tag leases after binding.

`alloc_object` also accepts public `Oskin`, whose public description is
[`ocaskin.h`](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_ocaskin.html).
The opt-in [Skin scenario](windows-live-testing.md) composes that factory,
binding, existing joint maps, numeric tracks and native deformation-cache reads.
It tests chain-root translation with an unweighted control; offline fixtures
do not establish licensed deformation, bending, blending or IK. These routes
are external-copy operations; desktop admission remains unchanged.

The expanded Skin fixtures now also test independent joint bank rotations
with mixed weights and nonuniform object-scale animation. `enum_symbol`
values in `parameter_set` resolve reviewed public constants against the
compiled SDK, exact receiver/property pair and visible native cycle.
Skin selects linear weighting, object transforms, mesh coordinates and no
length scaling. This is mixed weighting in the linear algorithm, not the
separate spherical or Blended Skin algorithm. `get_mg` reuses the existing
canonical `BaseObject::GetMg() const -> Matrix` identity for native pose
observation. The [Windows guide](windows-live-testing.md) lists the separate
licensed verification steps.

On an attached Constraint or IK tag, `parameter_set` accepts
`{kind: "tag_parameter_edit", value: {before: <typed value>, after: <typed value>}}`.
Both values must have the same reviewed scalar type, except that the IK
solver choice uses an integer prior and a reviewed `enum_symbol` replacement.
Native policies admit PSR enable/maintain/strength, position-axis/local flags,
offset vectors, and IK enable/point mode/strength/IK-FK/2D-or-3D-solver settings.
They reject tag animation, stale priors, disabled or unreviewed parameters,
and out-of-range strengths. Tag edits are journaled by scoped owner, ordinal,
type, name and complete path; save independently verifies reopened values.

`constraint_link_edit` also supports documented IK tip, goal and pole paths
and initialization of an existing visible native null link. It does not
invent dynamic slot IDs. Target-row actions are described below. A 2D IK tip
must end an unbranched scoped joint chain; goal, pole and PSR targets must not descend from
the driven owner. Dependency and deletion protection include IK links.
See public [Constraint](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_tcaconstraint.html)
and [IK](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_tcaik.html)
resources. The opt-in PSR/IK/FK fixtures remain unverified on a licensed host.

The same canonical `C4DAtom::Message` binding accepts
`["MSG_DESCRIPTION_COMMAND", {"action":"constraint_add_target", "path":"<visible button path>"}]`
on a current Constraint tag lease. Discover `ID_CA_CONSTRAINT_TAG_PSR_ADD`
through `description_at`. This explicit action does not enable simulation
cache mode. Native admission requires PSR-only mode, one expression tag on
the owner and an enabled public button. It compares existing visible primitive
values and stored links, requires exactly one new empty link, preserves scene
membership/transforms and journals the resulting visible primitive path/type
shape for reopen. Unsupported visible containers are rejected; opaque custom
data is outside the value projection. Reacquire leases and discover the new
link path after the action. Dynamic IDs and arbitrary buttons are not admitted.
The guarded remove and grouped-edit policies are described below.

The 3D solver can also select a joint chain with bounded joint side trees beside
its path, as specified below. Non-joint side branches remain excluded. Switching such a
tip to the unbranched 2D policy is rejected. The new opt-in fixture checks
spatial goal tracking and the sibling's preserved local pose and inherited
world position. A separate 50% IK/FK fixture checks a repeatable reachable
interior pose and rejects either endpoint; exact mixing-ratio accuracy remains
unverified. Skin enum symbols now also include Bone transforms and uniform,
bone-axis and bone-volume length scaling. Their selection uses compiled public
constants and live cycles; numerical compensation oracles remain pending.

Use `description_at` with `{offset: 0, count: 8, groups: true}` for an opt-in
version-2 visible-row projection containing each complete public parent-group
path (`group`, or null). Legacy pages are unchanged. PSR target controls accept
only unambiguous groups with one link, one real weight and Boolean influence
fields. Unknown or incompatible group layouts are rejected, including visible
custom fields omitted from the primitive projection.

`cache_message` also accepts `constraint_remove_target` with the visible public
`ID_CA_CONSTRAINT_TAG_PSR_REMOVE` path. It removes only the most recently
created, empty, unedited target in the current owner. Its creation receipt and
complete retained projection must match. It cannot remove reopened targets or
targets that have been edited and restored.

`parameter_set` accepts
`{kind: "constraint_reorder", value: {before: [{target: "<object ID>", weight: 0.25, flags: [true, true, true]}, ...], order: [1, 0]}}`
on the first visible target-link path. Supply the complete current ordered
target/weight/Boolean snapshots and a nonidentity permutation of 2–16 assigned
distinct targets. Native slots stay fixed; corresponding link, weight and
Boolean values move as one row. Types and public role identifiers must match.
Each setter revalidates membership, and final projection/link/journal checks
must pass before publication. Grouped weights also use the existing exact-prior
`tag_parameter_edit` codec, with values restricted to [0,1].

For grouped reorder and indexed deletion, include an ordered `fields` array
when a row has additional named Int32 or Vector values. Copy the complete
single-level paths and current values from the live group. Each row supports
up to eight such fields. A sample prior with illustrative paths follows.

```json
{
  "target": null,
  "weight": 1,
  "flags": [true],
  "fields": [
    {"path":"21:15:0","kind":"int32","value":2},
    {"path":"22:23:0","kind":"vector","value":[1,0,0]}
  ]
}
```

The owner matches paths and values against each slot before writing. During
compaction, source and destination must share field types and SDK identifiers.
Values move while paths stay fixed. Unnamed extra fields, unsupported payloads,
stale priors and disabled changes block the operation. Rows with no extra
fields retain the original wire format.

To delete a target by index, use the existing `cache_message` binding with
`["MSG_DESCRIPTION_COMMAND", {action: "constraint_delete_target", path: "<visible PSR Remove button>", before: [{target: "<object ID>", weight: 0.25, flags: [true, true, true]}, ...], index: 1}]`.
Supply 2–16 complete ordered snapshots. Use `null` for an empty link and
repeat the scoped object ID for each occurrence of a shared target. Include
each row's own weight and ordered Boolean flags. The zero-based index selects
one row even when several payloads match. At least one slot must remain. Unlike the owned-empty removal policy, this action
also works on reopened targets. It compacts complete logical rows in survivor
order, invokes the enabled public Remove button and verifies retained fields,
stored aliases, membership and remaining scene state. Removed journal paths are
discarded; retained links/scalars and the new primitive shape are checked on
save/reopen. Group shapes and public roles must match for compaction. Opaque
row fields and deleting the sole native row remain excluded. A failed mutation
invalidates the copy. The owner never retries an SDK write automatically.
The `target_delete`, `target_empty` and `target_duplicate` cases delete a middle
row after a fresh load, save, then independently reopen twice for evaluation.

The 3D hierarchy policy now accepts joint-only side trees of depth at most four
and at most 64 nodes per sibling subtree, with existing cycle/fanout limits.
The opt-in reference fixtures cover a two-level branch, a four-deep side tree
with a separate branch off the middle joint, and a six-joint main chain. Each
checks segment lengths, root and endpoint positions, and branch local/world
state where present. Licensed solver evidence remains pending.

* `parameter_get` reports SDK filename values as `{"kind":"filename","value":"textures/sky.exr"}`. Filenames retain their type in data keys and nested containers. This is a read projection. No host file is opened and no path is granted write access.
* `camera_focus` reads native focus. For `set_camera_focus`, `set_camera_zoom` or `set_camera_aperture`, supply the observed scalar and the new positive scalar. Animated cameras are excluded. Reopen checks projection, offset, focus, zoom and aperture. Native lights also retain type, color, brightness, shadow type, temperature and outer angle where present.
* `MCOMMAND_CONVERTSELECTION` takes point mode, selected points or `current`, and empty settings. The offline policy pins the dialog indices to 0 and 2 and disables tolerant conversion. It requires exactly the fully selected polygons and preserves the point selection. A mismatch fails the operation. The independent comparison uses the four corners of the central quad. SDK dialog semantics still need a live comparison.
* `set_instance_matrices` and `set_instance_colors` accept the old and new arrays as flat numbers. Each side holds up to 170 matrices or 682 RGB triples. Colors must be within [0,1] with one triple per matrix, or empty to clear. Clear colors before resizing. Both arrays participate in readback and reopen checks.
* `alloc_tag` accepts positive plugin IDs and the symbols `Tweights`, `Ttexture`, `Trigidbody`, `Tcaconstraint` and `Tphong`. Attach a weight tag to a point object. On an attached weight tag, `joint_count`, `weight_joint` and `joint_weight` read the count, scoped joint by ordinal, and weight by ordinal and point. Use `set_joint_weight` with joint ordinal, point index, prior weight and desired weight. Values are in [0,1]. The complete map must match at Float32 precision. `add_joint` takes a scoped joint object. `remove_joint` requires every weight for that joint to be zero. Reacquire the tag after edits. Dependency checks follow children, instance sources, joints and direct object InExclude lists except light masks.
* Read document and loop bounds with `get_min_time`, `get_max_time`, `get_loop_min_time` and `get_loop_max_time` in seconds. After evaluation, pass `[0,{"path":[1,0],"faces":24}]` to either cache reader for polygons on the first child of the root's second child. Substitute `points` for local points. Paths use at most 32 zero-based child indices from 0 through 255. Cycle checks include visited siblings. Authored job stages exclude evaluated cache reads.
* Use `insert_multipass` on the active render settings for a unique `VPBUFFER_RGBA`, `VPBUFFER_ALPHA`, `VPBUFFER_DEPTH`, `VPBUFFER_DIFFUSE`, `VPBUFFER_SPECULAR` or `VPBUFFER_SHADOW`. It returns a render lease. The active list must be flat. `free_multipass` accepts only the unedited tail appended in this session. Earlier outputs stay attached. Pass order, types and names must survive reopen. This edits document configuration and does not render a file.
* External jobs recheck the source file and reject reuse of any earlier stage's checkpoint directory, including identical scene bytes. After a worker interruption, verify the pending stage against the original plan before explicit recovery.


### Current desktop modeling and animation projection

The selected-document bridge admits 78 canonical signatures and all 60 reviewed
policies from the shared command registry. Make Editable, Current State to Object,
Join and Split execute on scratch copies and return one owned detached root/tree.
The existing insertion verifies ownership of the whole hierarchy and records one
root NEWOBJ Undo; conversion itself does not mutate or add Undo for the source.
The source remains in the document. `Osds` can be allocated through the existing
factory for the subdivision-generator scenario. See [conversion acceptance](desktop-live-testing.md#source-preserving-desktop-conversions).
Spline allocation, object-scoped geometry/attribute access and numeric key editing
retain their existing restrictions. These routes do not establish universal
plugin/tag support or licensed Undo behavior.

In-place writes record full object/substructure Undo before mutation. Numeric
key edits record track Undo and require a complete prior numeric key. Point,
selection, spline and supported corner attributes are observed under the shared
16 MiB numeric snapshot budget to detect manual edits even without parent DATA
changes. Hidden SDK geometry-storage tags must have unique types and counts
matching the separately observed arrays. Update notifications do not substitute
for independent geometry/attribute readback. SDK compilation and licensed
scenario results remain separate evidence.


### Desktop rig authoring and discrete timeline preview

The desktop increment adds two existing canonical signatures, `C4DAtom::Message`
and `BaseDocument::SetTime`, bringing desktop admission to 78. `Ojoint` is now a
reviewed desktop object factory, and Constraint/IK tags can be allocated and
inserted with NEWOBJ Undo. Only these two rig-tag types may use the guarded
`tag_parameter_edit`, `constraint_link_edit` and `constraint_reorder` property
payloads. They reuse native description, type, exact-prior, dependency and
readback checks and record tag CHANGE Undo. Explicit PSR add/owned-remove/
indexed deletion messages reuse the headless policies. Generic rigid-body
messages, other tag types and unguarded tag writes remain excluded.

The desktop watcher compares the rig's visible supported description identities,
primitive values and scoped stored links, as well as tag membership and dirty
counters. Adding tag animation or changing an observed rig parameter/link
invalidates the session. Opaque custom data still depends on native dirty
notification and is outside the primitive rig projection.

`set_time` seeks a paused selected document to integral frames 0–240, within its
current range and FPS 1–240. It runs native animation/expression/cache passes,
checks membership and time after SDK callbacks, then refreshes the viewport.
The initial projection accepts reviewed desktop object types plus editable
polygon/spline geometry and supported static/PSR/IK tags. Simulation tags,
Skin, arbitrary plugin objects and other expression families are excluded.
This is a discrete native preview, not play/stop or general simulation seeking.
The first SDK seek enters a preview phase: subsequent reads and seeks are
allowed, but authoring and verified clone-save are blocked natively and in the
host until a fresh session, even after seeking back to zero. The playhead does
not create a scene Undo entry. Failed SDK evaluation stops the session.

`rigging-smoke` authors PSR and IK controls and saves an independently reopened
native clone before evaluation. `timeline-smoke` authors the same rigs and
verifies native poses at frames 0, 12 and 24 without saving evaluated state.
Neither synthetic fixtures nor compilation establish licensed viewport, solver,
continuous playback or manual Undo behavior. See the desktop testing guide.

Desktop authoring refreshes use public `EVENT::NOEXPRESSION`, so a queued GUI
refresh does not run rig expressions outside the verified call. Discrete
preview runs `ExecutePasses` explicitly, then uses the same non-expression
refresh to avoid an unobserved second pass. This policy still needs licensed
viewport confirmation.
