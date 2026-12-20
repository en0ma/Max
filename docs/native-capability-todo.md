# Native agent capability checklist

The operator-reported [combined native acceptance](managed-live-acceptance.md#complete-combined-acceptance-on-merge-3ec089e) passed 182 managed requests plus rigging-weight, field-tree and render-resource edits with fresh-process reopen. The [original desktop smoke](desktop-live-acceptance.md) also passed. These establish their bounded authored-state assertions; actual skin deformation, field sampling, rendered pixels and the newer desktop authoring scenarios remain separate live checks.

The agent chooses the scene and composes public SDK operations. Keep one Application Genome, the four generic MCP tools, canonical signatures, typed transport, scoped ownership and the dedicated C++ owner. A checked box means the specified implementation and offline checks exist. SDK compilation, execution evidence and production admission are separate. This list tracks work that can proceed without a Cinema 4D license.

## Decisions from PR 11

The latest history audit covered all 328 commits from `6d900cf` through `c066ca1`, including the native migration, reverts and later desktop work. GitHub’s PR commit endpoint returned only 250; repository history was checked back to the PR base to cover the remaining commits. The persistent session and compositional work established identity, undo and readback. The earlier Python implementations of features such as rendering and rigging are historical. The native migration at `b723a22` and `1da6b61` changed what counts as current support. Reverts `398f372` and `d235a8a` rule out adding a separate runtime route per creative task. The generated receiver work at `0663806` and [public native parity decision](public-sdk-parity.md) at `890d32c` guide new work. The 60 modeling command policies are one family within this architecture.

## Current implementation and evidence

| Surface | Implemented scope | Evidence still needed |
| --- | --- | --- |
| Native external owner | 197 canonical routes; 60 modeling policies with 68 reference cases | Licensed comparisons for the full modeling inventory, additional types and larger scenes |
| Desktop owner | 76 canonical routes; all 60 reviewed modeling policies, including four source-preserving detached conversions | `conversion-smoke` plus modeling/animation/bell runs, native Undo/Redo, playback and session revocation |
| Rigging | Joints, native current-pose binding, individual/bulk weights and a Skin deformation scenario; limited existing constraint links | Licensed Skin cache results, independent joint bending/blending/scale, evaluated constraints and reviewed IK/FK setup |

Counts describe implementation, not production admission or complete creative parity.
The earlier 36/54-signature desktop milestones below remain historical subsets.

## Implemented and checked offline

- [x] Inventory public SDK description resource declarations across domains. Separate candidate codecs, buttons, unknown types and unpaired headers. Keep symbols and file locations in the private report. See [inventory tests](../tests/binding_codegen/test_coverage.py).
- [x] Extend the existing GetDescription binding with exact public resource identifier lookup and reverse discovery on visible supported rows. Reject ambiguous names. Preserve numeric and reviewed symbol inputs. See [selector tests](../tests/native/description_selector_test.cpp).
- [x] Add camera, light and 13 spline primitive symbols to the generated registered object factory. Admit static spline primitives as inputs to the existing Extrude, Lathe, Sweep and Loft conversion policies.
- [x] Extend the spline buffer codec with closed profiles, multiple segments and explicit relative Bézier handles. Check the resulting native arrays before transfer. See [profile tests](../tests/native/spline_profile_test.cpp).
- [x] Extend the existing track factory and key insertion path to object vector components. Complete the channel through CheckDescID and revalidate on key insertion. See [transport tests](../tests/cinema4d/test_advanced_modeling.py).
- [x] **Property metadata**. Read unit and animation IDs, scalar and vector limits, exclusive flags, step, current enablement, declared editability and numeric cycle IDs by exact path. [Native projection fixture](../tests/native/property_metadata_test.cpp) and [host codec tests](../tests/cinema4d/test_external_parameters.py) use synthetic descriptions.
- [x] **Shared bindings**. Extend reviewed read dispatch to CameraObject and SplineObject, including point index bounds and counted spline Vector candidates. See [generator tests](../tests/binding_codegen/test_native_batch.py) and [receiver checks](../tests/native/generated_receiver_test.cpp). Individual methods still require review.

- [x] **Property pages**. Read visible descriptions and UTF-8 cycle labels, including nested container groups, empty separator rows and unknown data. [Page tests](../tests/cinema4d/test_description_pages.py) cover the advertised schemas and malformed receipts.
- [x] **Counted arrays**. Generate segment and tangent readers with separate live count guards. [Generator tests](../tests/binding_codegen/test_native_batch.py) compile both projections against synthetic declarations. Deployment requires matching reviewed signatures and link evidence.

- [x] **Numeric animation**. Project const CTrack curve reads into pages of exact key and handle times, values and interpolation. Accept rational seconds, explicit interpolation and optional spline handles for new object keys. Verify prior keys and refuse publication on failed verification. See [native observer tests](../tests/native/curve_observation_test.cpp) and [transport tests](../tests/cinema4d/test_curve_values.py).

- [x] **Reversible key changes**. Compare an exact key snapshot before changing value, interpolation or tangent offsets at the same time. Verify the complete numeric curve and return both keys. [Observer tests](../tests/native/curve_observation_test.cpp) exercise stale expectations, inverse edits and neighboring key changes.
- [x] **Animation channels**. Resolve RGB and XYZ components for object and material owners using the live parent type and CheckDescID. The [transport tests](../tests/cinema4d/test_curve_values.py) cover component selectors.
- [x] **Camera selection**. Bind the document render view to an in-scope camera or the editor camera. Validate camera identity before publication and after reopening. [Native fixture](../tests/native/scene_camera_test.cpp) covers switching, foreign cameras and mismatched selections.
- [x] **Lighting list transport**. Exercise light inclusion/exclusion membership through the existing description and flagged-link codecs in [offline tests](../tests/cinema4d/test_curve_values.py).

- [x] **Numeric key timing and deletion**. Require the observed key and verify the full resulting curve. [Native tests](../tests/native/curve_observation_test.cpp) cover crossing keys, collisions and stale input. [Host tests](../tests/cinema4d/test_curve_values.py) check returned key data.
- [x] **Tag and shader animation**. Extend the shared track operations and reopen comparisons to nested owners. [Membership tests](../tests/native/track_parent_test.cpp) cover replaced ancestors, reordered tags and wrong documents.

- [x] **Cycle metadata**. Pair top-level help symbols by numeric ID, distinguish integer payloads from labels and preserve the native type of opaque rows. [Page tests](../tests/cinema4d/test_description_pages.py).
- [x] **SDK bindings**. Resolve reviewed InstanceObject and GeListNode receivers. Share detached and borrowed argument checks across resource families. Rank outstanding receiver families in private coverage reports. [Generator](../tests/binding_codegen/test_native_batch.py), [coverage](../tests/binding_codegen/test_coverage.py), [resource](../tests/native/native_resources_test.cpp) and [receiver](../tests/native/generated_receiver_test.cpp) fixtures.
- [x] **Data keys**. Inspect, move and remove integer, real, vector, matrix, text and rational time keys. Match the observed payload before editing and the complete resulting curve afterwards. [Native](../tests/native/curve_observation_test.cpp) and [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Cameras and lighting**. Get, set and clear child take camera overrides. Read the effective camera and its source take, including the editor camera. Bind same-owner shader links and route active render settings and video posts through shared property codecs. [Camera](../tests/native/scene_camera_test.cpp), [renderer](../tests/native/render_resources_test.cpp) and [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Modeling**. Read and patch fixed-size segment and tangent arrays on existing static splines. Edit UV corners and vertex weights in bounded slices on supported tagged meshes. [Spline](../tests/native/spline_patch_test.cpp) and [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Command review**. Add both point and polygon selection conversions with exact membership checks and [reference cases](../host/cinema4d/native_modeling_cases.py). Group remaining MCOMMAND candidates by missing contract in the [inventory](../host/cinema4d/modeling_parity.py). [Conversion tests](../tests/native/selection_conversion_test.cpp).

### Next five-category pass (offline checks)

- [x] **Property metadata**. Decode signed 64-bit, real, vector and time cycle values. Keep unrecognized payloads opaque. [Native cases](../tests/native/cycle_payload_test.cpp).
- [x] **Shared bindings**. Generate checked LineObject point and segment access for the exact line receiver. Test indices and slices in the generator and receiver fixtures.
- [x] **Animation**. Observe scoped links, ordered containers and point-level animation (PLA) for move, deletion and reopen checks. Include tangent pairs when present. Request one large key per page. [Payload tests](../tests/native/attribute_and_pla_test.cpp).
- [x] **Cameras and lighting**. Discover named takes with `take_at` in depth-first order, including parent and current status. Edit supported renderer subcontainers through shared parameters. Pass the full value from `parameter_get` as `before`, up to three zero-based entry indices as `indices` and a same-type scalar as `after` in a `container_edit` value. Entry positions distinguish repeated IDs. Reject stale snapshots. [Wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Modeling**. Address UV, normal and weight tags individually when several match. Read and write four corner normals per face. Verify point and polygon visibility masks for four hide and unhide commands. [Selection tests](../tests/native/modeling_selection_test.cpp).

### Phong edges and larger animation keys (offline checks)

- [x] **Modeling**. Break and unbreak selected edges, select broken edges and page unique Phong breaks. Reject inconsistent shared sides and collapsed triangle slots. [Native tests](../tests/native/modeling_selection_test.cpp).
- [x] **Animation**. Read, move and delete PLA keys up to 1,361 points or 453 points with tangent pairs. For large moves, verify the entire payload before and after the move and return it once alongside both times. Keep the existing 4,096-value wire limit. [Boundary tests](../tests/native/attribute_and_pla_test.cpp) and [receipt tests](../tests/cinema4d/test_native_extensions.py).

### Cross-category implementation pass

These checks use offline fixtures. Native SDK linkage and installed runtime behavior require separate evidence. See the [projection limits](public-sdk-parity.md#additional-native-projections).

1. [x] **Property metadata**. Decode matrix cycle payloads and validate finite components. [Native](../tests/native/cycle_payload_test.cpp) and [host](../tests/cinema4d/test_description_pages.py) tests.
2. [x] **Shared bindings**. Admit reviewed standard Material receivers only on exact Mmaterial objects. [Generator](../tests/binding_codegen/test_native_batch.py) and [receiver](../tests/native/generated_receiver_test.cpp) tests.
3. [x] **Animation**. Page large PLA positions and tangent pairs through the existing track lease. [Snapshot](../tests/native/snapshot_pages_test.cpp) and [wire](../tests/cinema4d/test_native_extensions.py) tests.
4. [x] **Cameras and lighting**. Resolve direct and inherited take render settings for property access. [Render lease tests](../tests/native/render_resources_test.cpp).
5. [x] **Modeling**. Add four single-segment spline policies and reference cases for reversing, rotating and hard interpolation. [Knot order tests](../tests/native/spline_patch_test.cpp) and [fixture inputs](../tests/cinema4d/test_advanced_modeling.py).
6. [x] **Materials and nodes**. Add six graph input default codecs and transactional disconnect for a single incoming connection. Track the latest wire state on reconnect. [Graph wire tests](../tests/cinema4d/test_external_graph.py).
7. [x] **Procedural scenes**. Inspect instance references and four matrix array families. Reject dependency loops involving the edited instance. [Dependency tests](../tests/native/snapshot_pages_test.cpp).
8. [x] **Simulation**. Read point and deformation cache roots at the last evaluated frame. [Host tests](../tests/cinema4d/test_native_extensions.py).
9. [x] **Rendering**. Traverse top-level multipass siblings and publish separate manifests for authored, cached and evaluated outputs. [Render resources](../tests/native/render_resources_test.cpp) and [cache tests](../tests/cinema4d/test_external_simulation_cache.py).
10. [x] **Persistence**. Verify authored artifact manifests on resume. Compare instance targets and multi-instance matrices on reopen. [Isolation tests](../tests/cinema4d/test_external_jobs.py) and [matrix tests](../tests/native/snapshot_pages_test.cpp).

### Large key edits, spline constraints and resource traversal

1. [x] **Metadata**. Read numeric and vector defaults and slider bounds with a versioned decoder. [Projection tests](../tests/native/property_metadata_test.cpp).
2. [x] **SDK bindings**. Resolve reviewed C4DAtom reads through live objects and materials. Exclude generic atom pointer returns from automatic membership resolution. [Receiver tests](../tests/native/generated_receiver_test.cpp).
3. [x] **Animation**. Move and delete large PLA keys with ordered upload, exact preconditions and verified readback. [Staging](../tests/native/pla_upload_test.cpp), [curve](../tests/native/curve_observation_test.cpp) and [wire tests](../tests/cinema4d/test_native_extensions.py).
4. [x] **Cameras**. Read projection, zoom, offset and aperture directly on camera receivers. [Wire tests](../tests/cinema4d/test_native_extensions.py).
5. [x] **Modeling**. Add three spline interpolation policies with geometry and tangent constraint checks. [Handle tests](../tests/native/spline_patch_test.cpp).
6. [x] **Graphs**. Resolve node parents and enumerate asset IDs on a selected node. [Graph tests](../tests/cinema4d/test_external_graph.py).
7. [x] **Procedural**. Read instance colors and edit one multi-instance global matrix with an exact prior value. [Matrix tests](../tests/native/snapshot_pages_test.cpp).
8. [x] **Simulation**. Page polygon connectivity on evaluated point caches and deformation caches. [Cache tests](../tests/native/snapshot_pages_test.cpp).
9. [x] **Rendering**. Traverse nested multipass children and siblings. Revalidate the full parent chain on reopen. [Render tests](../tests/native/render_resources_test.cpp).
10. [x] **Recovery**. Bind pending stages to the plan, source and previous checkpoint. Recheck the committed chain before advancing. [Interrupted external job tests](../tests/cinema4d/test_external_jobs.py).

The [projection limits](public-sdk-parity.md#additional-native-projections) supersede earlier batch limits. The checks above are offline. The native SDK build and licensed runtime results remain separate evidence.

### Native edits and document isolation

The [host tests](../tests/cinema4d/test_native_extensions.py) cover schemas, argument encoding and simulated responses. Native fixtures use local stand-ins. These checks do not establish SDK linkage or live application behavior.

1. [x] **Property metadata**. Preserve typed filename cycles, parameters and nested values. [Cycle tests](../tests/cinema4d/test_description_pages.py) and [value observations](../tests/native/gedata_observation_test.cpp).
2. [x] **Shared bindings**. Sort unverified methods by next gate and expose source types and ambiguous matches privately. [Inventory tests](../tests/binding_codegen/test_coverage.py).
3. [x] **Animation**. Extend staged PLA size and per-track and document budgets. Preserve filename keys for inspection, retiming and deletion. [Large uploads](../tests/native/pla_upload_test.cpp).
4. [x] **Cameras and lighting**. Read focus, edit static focus, zoom and aperture with prior values and observe native light settings on reopen. [Host tests](../tests/cinema4d/test_native_extensions.py).
5. [x] **Modeling**. Add strict point-to-polygon Convert Selection policy and pinned comparison case. [Conversion tests](../tests/native/selection_conversion_test.cpp).
6. [x] **Materials and nodes**. Enumerate connected ports, project asset versions and disconnect when either endpoint is exclusive. Preserve other peers. [Wire plans](../tests/native/wire_removal_test.cpp).
7. [x] **Procedural scenes and rigging**. Resize uncolored arrays, edit colors, traverse direct inclusion lists and joints, and edit individual weights and joint membership. [Rig tests](../tests/native/weight_snapshot_test.cpp) and [dependency tests](../tests/native/snapshot_pages_test.cpp).
8. [x] **Simulation**. Inspect time ranges and nested evaluated point and polygon caches. [Path tests](../tests/native/weight_snapshot_test.cpp).
9. [x] **Rendering**. Append and undo session-created flat multipass outputs with ordered reopen checks. [Output tests](../tests/native/render_resources_test.cpp).
10. [x] **Persistence**. Reject reused checkpoints and source drift during active jobs. Test recovery across multiple identical documents. [Job tests](../tests/cinema4d/test_external_jobs.py).

- [x] **Modeling — Line Up.** Invoke `MCOMMAND_SPLINE_LINEUP` through the existing modeling command policy for an open static single-segment linear spline in all mode. Compare point order, collinearity, endpoints, segment metadata and local/frozen transforms. See [native tests](../tests/native/spline_patch_test.cpp) and [host cases](../tests/cinema4d/test_advanced_modeling.py). Licensed comparison remains pending.

### Selected spline and rigging snapshot pass

- [x] **Modeling**. Add explicit contiguous Line Up ranges and single-knot Equal Length, Equal Direction and Hard Interpolation modes. Verify unchanged unselected geometry and handles, and compare independent native fixtures. [Native tests](../tests/native/spline_patch_test.cpp), [wire and input tests](../tests/cinema4d/test_advanced_modeling.py).
- [x] **Rigging and persistence**. Capture finite bind geometry and per-joint rest matrices and length alongside weights. Preserve existing rest data on weight and membership edits, compare on reopen, and enforce the cumulative snapshot budget. [Rig tests](../tests/native/weight_snapshot_test.cpp). Rest state authoring, normalization and topology remapping are still open.

### Rigging authoring and nested multipass pass

- [x] **Rigging**. Read and edit the complete scoped joint rest state and bind geometry matrix with exact prior values, inverse-pair and nonsingularity checks. Read native full joint maps and replace bounded complete caller-authored maps with normalized per-point totals (or zero for unweighted points), preserving all joint identities, rest state and bind geometry. [Native fixture](../tests/native/weight_snapshot_test.cpp), [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Rigging**. Page a single native joint-weight map at up to 4,094 points per response across meshes with up to 524,288 points, reserving two wire values for the count and offset. Every returned weight is independently checked against the individual native weight reader. Staged upload prior values retain double precision for exact comparison. [Native fixture](../tests/native/weight_snapshot_test.cpp), [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Rigging**. Stage complete multi-joint map replacements in non-overlapping pages of up to 2,048 points. No native map changes until every page arrives; then require exact current values, normalized replacement totals and complete native readback. The aggregate remains bounded by the existing snapshot budget. [Native fixture](../tests/native/weight_snapshot_test.cpp), [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Rendering**. Extend the active output journal to nested path/kind/name trees. Append a matching reflection/specular layer under its existing folder, preserve unrelated branches, and allow LIFO removal of unedited session-created leaf passes. [Render fixtures](../tests/native/render_resources_test.cpp), [wire tests](../tests/cinema4d/test_native_extensions.py).
- [x] **Rendering**. Append a top-level reflection or specular folder through the same owned output journal, then add only its matching child layer. LIFO leaf removal and full tree verification protect unrelated existing passes. [Render fixtures](../tests/native/render_resources_test.cpp), [wire tests](../tests/cinema4d/test_native_extensions.py).

### Field trees, constraint targets, graph IDs and cache discovery

- [x] Discover visible FieldList description paths through existing description pages and identifier lookup. Allocate Plain Effectors by `Omgplain` and initialize newly inserted ones with `MSG_MENUPREPARE` for Fields. Scalar parameter writes still reject FieldList data. Generated registry/header checks and the field live scenario cover the path; installed SDK behavior remains pending.

- [x] Append child folders after existing children and before the parent’s mask branch. Move a layer and its subtree before or after any visible layer, including across root, child and mask branches. Remove a selected layer and its complete subtree. Writes require a complete prior projection and verify remapped parent indices, sibling order and projected attributes. Offline fixtures: `tests/native/field_tree_test.cpp`, `tests/cinema4d/test_native_extensions.py`. Licensed save/reopen remains pending.
- [x] Append `FLfield` or `FLsolid` layers at the root or under a folder. `FLfield` targets an existing scoped `FieldObject`, rejects non-field targets and dependency cycles, and verifies the new scoped link; `FLsolid` preserves its public native defaults. Both preserve a complete prior projection and verify the resulting tree. Offline fixtures: `tests/native/field_tree_test.cpp`, `tests/cinema4d/test_native_extensions.py`. Licensed save/reopen remains pending.
- [x] Set nine symbolic blend modes on existing layers and append a folder to the root of an empty or populated list. Both writes compare the full prior projection and read back the published tree, with a maximum of 128 resulting layers. Offline coverage: `tests/native/field_tree_test.cpp` and `tests/cinema4d/test_native_extensions.py`. Licensed save/reopen remains pending.
- [x] Edit field-layer strength and enable, value, or color channel flags using a complete prior page of up to 128 layers. Verify the projected tree after publication. Licensed runtime verification is pending.
- [x] **Procedural scenes**. Inspect the visible object FieldList by depth-first pages, including child and mask branches, flags, strength, blend mode and scoped linked objects. Compare the projected authored field trees on reopen; include direct object field links in dependency and deletion checks. Unreviewed secondary data blocks dependency-sensitive edits; only its type is exposed during inspection.
- [x] **Rigging**. Recognize the public Constraint tag and extend the existing parameter binding with a prior-value guarded edit of a visible, existing single-level object link slot. Check owner scope and dependency cycles, preserve the stored alias-link membership, and compare constraint links on reopen. Dynamic target slot creation, grouping and constraint-specific evaluation remain open.
- [x] **Materials and nodes**. Read and transact typed graph input Id and Int64 defaults with exact readback and persistence journal; Int64 uses decimal text at the host boundary, preserving all 64 bits. Identifier values do not prove asset-repository existence or file resolution.
- [x] **Simulation**. Page the evaluated cache and deformation-cache root hierarchy with parent ordinal, child index, type and live point/face counts. Discover paths before reading geometry. No solver or cache pointer is exported.

[Native fixtures](../tests/native/snapshot_pages_test.cpp) and [host schema/wire fixtures](../tests/cinema4d/test_native_extensions.py) cover malformed pages, cycles, stale link slots and the typed graph codecs. Actual SDK and licensed application behavior remain separate pending evidence.

### Windows build delivery and local acceptance

- [x] Preserve the complete plugin module and resources in Actions caches and downloadable artifacts. Record and verify every module file, catalog hash, SDK fingerprint, executable version and checked-out source revision. Tests: `tests/cinema4d/test_plugin_bundle.py`.
- [x] Add a Windows preflight and optional managed acceptance launcher for downloaded artifacts, including configurable startup timeout. Usage: [Windows live testing](windows-live-testing.md). PowerShell syntax is checked in the Windows build workflow.
- [x] Add optional staged joint-map acceptance with a 2,052-point mesh, two joints, four upload pages, individual weight cross-checks and fresh-process reopen comparison. Enable with `-IncludeRigging`. Protocol fixture: `tests/cinema4d/test_native_rigging_acceptance.py`.
- [x] Bind the current static scoped joint pose through canonical `CAWeightTag::SetBindPose(BaseDocument*,Bool)` with SDK Undo disabled. Require a matching mesh bind matrix and one weight tag; verify unchanged joint identities, weights and geometry, valid computed inverse pairs, joint object matrices against independent pre-call global matrices, and unchanged remaining scene state. Fixtures: `tests/native/weight_snapshot_test.cpp`, `tests/cinema4d/test_native_skin_acceptance.py`. SDK compilation and licensed invocation remain pending.
- [x] Add opt-in `-IncludeSkin` / `--skin-acceptance`: author six points, a Skin deformer and a two-joint chain, bind and key the root's X translation at three frames, then save authored state. Two independent fresh processes compare persisted rest/maps/keys and native deformation-cache points/faces. Weighted points must move while one unweighted control, the mesh transform and authored points stay unchanged. Offline orchestration rejects absent/unchanged/stale caches, wrong topology, whole-object movement and reopen drift. Licensed execution is pending; bending, blended weights, scale compensation and IK are separate work. Desktop admission stays at 76 routes.
- [x] Add optional field-tree and multipass acceptance with guarded edits, preservation checks, temporary subtree/pass removal and independent fresh-process reopen comparisons. Enable with `-IncludeFields -IncludeRender`. Offline orchestration tests: `tests/cinema4d/test_native_field_render_acceptance.py`.
- [x] Record operator-reported managed, field-tree and render-resource edits/save/reopen passes with exact native build identity. See [live evidence](managed-live-acceptance.md).
- [x] Record the complete licensed combined managed/rigging/fields/render acceptance report at merge `3ec089e`; includes staged weight maps on 2,052 points/two joints and fresh-process reopen for each optional scenario. Exact identities, digests and operator-evidence scope: [live evidence](managed-live-acceptance.md).
- [x] Record the successful licensed desktop attach smoke with 12 inspected native call/response pairs and a clean close. Local/world transforms and cube name match the fixture. Evidence and identity limits: [desktop acceptance](desktop-live-acceptance.md).
- [x] Implement the expanded desktop authoring subset (36 canonical signatures): visible object/material metadata, typed property edits, standard materials and texture-tag assignment with native Undo and independent readback. Add `authoring-smoke` and a correlated close/write-blocking `lifecycle-check`. Fixtures: `tests/native/desktop_edits_test.cpp`, `tests/native/desktop_tag_watch_test.cpp`, `tests/cinema4d/test_desktop_mcp.py`. Licensed verification of this new batch remains pending.
- [x] Implement the bell desktop batch (54 canonical signatures total): bounded polygon meshes, cylinder/torus primitives, Phong tags, numeric tracks and linear key insertion with native Undo, intermediate curve reads, and terminal clone-save/load verification. Add `bell-smoke` with complete 768-point/quad readback, 18 keys, material checks and a desktop artifact receipt. Fixtures: `tests/cinema4d/test_desktop_bell.py`, `tests/cinema4d/test_desktop_mcp.py`, `tests/native/desktop_track_watch_test.cpp`, `tests/native/desktop_edits_test.cpp`.
- [x] Extend desktop admission to 76 canonical signatures and 56 in-place modeling policies. Add component/attribute reads, point/UV/normal/weight writes, spline allocation/array edits, numeric key replacement/movement/deletion, native Undo and exact geometry/selection snapshots. This initial projection excluded detached conversions and nonnumeric key payloads; the following conversion batch adds the four reviewed detached policies. Fixtures: `tests/cinema4d/test_desktop_mcp.py`, `tests/native/desktop_geometry_watch_test.cpp`, `tests/native/geometry_storage_test.cpp`.
- [x] Add `modeling-smoke` and `animation-smoke` through real MCP stdio, including native clone-save/load receipts. Synthetic-owner success and corrupt UV/key rejection are offline evidence only.
- [x] Admit Make Editable, Current State to Object, Join and Split through the existing desktop modeling signature (76 routes, 60 command policies total). Convert scratch copies, preserve sources and transfer one detached root/tree through existing insertion/free. Only insertion records root/subtree NEWOBJ Undo; conversion does not add a source CHANGE entry. Add `Osds` allocation for the generator scenario. Fixtures: `tests/native/conversion_source_test.cpp`, `tests/native/detached_geometry_test.cpp`, `tests/native/desktop_edits_test.cpp`.
- [x] Add `conversion-smoke` with full source hierarchy/transform/mesh preservation checks, cube dimensions, subdivided generator output, joined counts, selected Split corners, detached disposal and terminal clone-save/load. Real MCP stdio fixtures reject source mutation, wrong-parent output and corrupt Split geometry. These are offline checks, not licensed Undo evidence.
- [ ] Run `conversion-smoke` with the newly compiled matching artifact. Verify copied results, source retention, root/subtree Undo/Redo, manual scene-copy reopen and detached-result cleanup after session stop.
- [ ] Run `modeling-smoke` and `animation-smoke` on the licensed desktop with the new matching artifact; inspect results, save copies and native Undo/Redo. Verify manual selection, UV, point and curve edits revoke an active session.
- [ ] Build and run `bell-smoke` on the licensed Windows desktop. Verify visible playback, key/track/mesh Undo/Redo, manual scene-copy reopen, and session revocation after time/curve edits. Offline curve evaluation does not establish document playback. See [bell testing](desktop-live-testing.md#bell-modeling-and-animation-batch).
- [ ] Verify visible viewport updates, manual Undo/Redo and document close/switch invalidation on the licensed installation. See [desktop testing](desktop-live-testing.md).
- [ ] Verify actual skin deformation, field sampling and rendered pixels/output files with additional scenarios; the combined authored-state acceptance does not establish these behaviors.

## Next implementation batches

1. Run the new desktop scenarios and close the visible playback/Undo/revocation evidence gap. The previous bell build compiled successfully, but its licensed bell run has not been reported.
2. Validate desktop conversions on the licensed installation, including entire result-subtree Undo/Redo and cleanup of uninserted results. Their source-preserving implementation is complete; this live check remains open.
3. Run the new `--skin-acceptance` with a matching artifact. Its first scope is chain-root translation plus an unweighted control. Extend to independent joint rotations, blended weights and scale behavior, then add reviewed constraint/IK controls and target creation.
4. Extend remaining command contracts and attribute remaps, animation payload/budget coverage, asset resolution and rendered-output verification as listed below.

## Remaining native contracts

1. [ ] **Property metadata**. Additional plugin cycle payloads need evidence for their meaning. Unknown payloads remain opaque.
2. [ ] **Shared bindings**. Run the ranked report against the private SDK archive and corresponding object and link receipts. Review remaining receiver, argument, compound result and array families individually. Synthetic fixture coverage cannot establish installed SDK linkage.
3. [ ] **Animation**. Add codecs for further custom data keys and stream tracks exceeding the new aggregate observation budget. Current typed edits reject unsupported curves as a whole.
4. [ ] **Camera and lighting**. Extend renderer-specific custom codecs as public contracts become available.
5. [ ] **Modeling**. Verify the [remaining command families](public-sdk-parity.md#modeling-command-review) and topology-changing attribute remaps. Spline patches preserve array sizes.
6. [ ] **Materials and nodes**. Resolve additional graph resource values and asset repositories beyond typed identifier defaults. Verify rollback and persistence for additional graph families.
7. [ ] **Procedural scenes and rigging**. Handle field-layer types beyond folders, `FLfield` and `FLsolid`, constraint target slot allocation and evaluated behavior, bind/rest modes beyond current static-pose binding, weight maps beyond the aggregate snapshot budget, automatic normalization if supported by a reviewed SDK contract, and joint remapping across topology changes.
8. [ ] **Simulation**. Extend public cache and time evaluation contracts beyond hierarchy/geometry inspection and the existing rigid-body path. Keep authored state separate from evaluated snapshots.
9. [ ] **Rendering and delivery**. Extend output edits to groups beyond reflection/specular folders and to existing passes with ownership and dependency checks. Resolve asset references to scoped document resources and verify rendered output paths.
10. [ ] **Persistence**. Extend reopen checks to newly supported custom types and verify interrupted native saves across processes.

For each change, update the relevant row with its exact scope and test path. Split partially finished rows. Report missing public contracts separately. The SDK coverage summary measures evidence and outstanding work, never a percentage of creative parity.
