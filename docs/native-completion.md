# Native implementation plan for PR 11

Keep the four discovery and invocation tools. Use canonical SDK methods, scoped resource IDs and the existing Cinema 4D owner thread. Work in the sequence below. A check means the stated contract has implementation and offline tests. SDK builds and licensed scene comparisons are separate evidence.

1. **Modeling**. Exercise each remaining public command with a bounded input policy, native invocation, independently specified expected output and a comparison fixture. Track individual symbols in [the command ledger](../host/cinema4d/modeling_parity.py). Verify selection membership, knot and attribute remapping, hierarchy changes and world transforms.
2. **MoGraph**. Resolve cloners, matrix objects and effectors using public registration data. Support effector lists, nested fields and evaluated clone transforms and colors. Reject foreign dependencies and cycles.
3. **Materials**. Extend graph asset, shader and resource handling. Preserve port values and unrelated connections across transactions. Support multiple connections without clearing other edges.
4. **Rigging**. Cover joint rest state, weight maps, normalization, constraints and joint remapping. Test stale data and compare all affected joints.
5. **Simulation**. Expose authored settings, evaluation and cache inspection separately. Include deformable systems and validate frame identity and dependencies.
6. **Rendering**. Extend pass and render settings access, output verification and resource resolution. Restrict writes to the job workspace.
7. **Cross-cutting checks**. Run Python host and C++ fixture suites, regenerate checked-in tables, and check checkpoint integrity. Track unsupported custom data and environments in [the native checklist](native-capability-todo.md).

A command registration alone does not complete a feature. Do not report unverified application behavior as established. Each batch must keep public SDK types and owner checks intact.

### Modeling

- [x] Static spline reorder, break, join and insertion. Reorder a closed single segment with one nonzero selected knot. Break an open linear spline at one interior knot. Join exactly two open linear segments with the last and first endpoint indices in order. Insert at a normalized non-knot position on an open linear spline in all mode using `MDATA_SPLINE_ADDPOINTPOSITION`. Each edit requires a clean initial selection and no tags, children or animation. Unexpected native remapping blocks publication. See `tests/native/spline_patch_test.cpp` and `host/cinema4d/native_modeling_cases.py`. Native behavior still needs the comparison run.
- [x] Point adjacency and mirror selection policies with membership checks. Adjacency expects the union of seeds and one edge ring. Mirror requires unique partners within tolerance, using plane indices 0/1/2 for the reflected X/Y/Z coordinate. No N-gons. The offline checks cover triangles, quads, missing and ambiguous partners. Live SDK selection conventions are pending comparison.

- [x] Native Line Up for an open static single-segment linear spline in all mode. Require a non-collinear input with distinct endpoints; verify unchanged endpoints and segment metadata, ordered collinear interior points and no result object. The independent comparison case uses a bent four-knot spline. Offline tests: `tests/native/spline_patch_test.cpp` and `tests/cinema4d/test_advanced_modeling.py`. Licensed behavior pending; see selected subrange support below.

### MoGraph

- [x] Pair `plugin_at` with `plugin_name` to identify installed cloners, matrix objects and effectors before allocating by ID. Names are descriptive and can be localized. Use object descriptions for supported parameters and inclusion lists.
- [x] After evaluation, use `mo_count` with set 0 or another motion data index. Page `mo_matrix`, `mo_vector`, `mo_long` and `mo_real` with set, SDK channel, offset and count. The host schema enumerates 13 channels including current, previous and initial matrices, colors, UVW, size, flags, weight and time. Missing arrays fail. Motion data remains local to the message lifetime. See `tests/native/motion_page_test.cpp`.
- [ ] Nested field stacks and authored effector falloff data require dedicated field layer adapters.

### Materials

- [x] Allocate standard materials and texture tags by symbol, inspect and assign scoped materials, and protect assigned materials from detachment. Read channel preview averages. Switch a channel using its previous enabled state and verify the full supported channel mask. Compare material references on reopen.
- [x] For connections with shared peers at both endpoints use the documented value wire REMOVE mode. Compare both neighbor lists before commit and after commit. Creation accepts default, minimum, normal and maximum priorities. Test paths include `tests/native/wire_removal_test.cpp` and `tests/cinema4d/test_external_graph_connections.py`.
- [ ] Repository-specific asset references, dependency wires and custom renderer data remain outside these contracts.

### Selected spline edits and bind-state preservation

- [x] Line Up accepts a contiguous explicit point range of at least three knots on the same open linear shape. Endpoints and all unselected knots are unchanged, and the selected interior is checked for ordered collinearity. Disjoint, reversed and degenerate ranges are rejected.
- [x] Equal Length, Equal Direction and Hard Interpolation accept one explicitly selected Bézier knot. Compare the unchanged knots and unselected tangent pairs; verify the selected tangent constraint or exact zero handles. Independent reference cases use the raw public SDK point-selection mode. See `tests/native/spline_patch_test.cpp` and `tests/cinema4d/test_advanced_modeling.py`.
- [x] Rigging: extend weight snapshots with the bind geometry matrix and four rest matrices plus bone length for each scoped joint. Weight edits and membership changes preserve all pre-existing rest state; native initialization of a newly appended joint is observed rather than fabricated. The same snapshot participates in rollback and reopen comparison. Reject nonfinite data and charge the additional components against the existing observation budget. See `tests/native/weight_snapshot_test.cpp`. Rest state authoring, normalization and topology remapping remain open.

These are offline implementation checks, not licensed SDK execution or production admission.

### Rigging authoring and nested render outputs

- [x] Native joint rest-state inspection and guarded authoring: read the four matrices and bone length; edit only with the current scoped joint identity and exact prior state. Verify both inverse pairs, nonnegative length, all other joints, geometry and weights. No automatic bind computation.
- [x] Native bind geometry matrix inspection and editing with exact prior value, nonsingular bounded replacement, and complete weight/rest preservation.
- [x] Native full joint weight map readback (1–4096 points) and staged caller-authored normalized replacement of all current joint maps. Each non-overlapping upload page carries at most 2,048 points; the tag is unchanged until the complete current map has been supplied. Preserve the exact joint order, rest state and geometry, then enforce per-point totals of one or zero for intentionally unweighted points. This can redistribute influence among existing joints, not remap weights across changed topology. No automatic normalization algorithm.
- [x] Append a matching layer under an existing or session-created active-render reflection/specular folder; append top-level passes and matching folders without flattening existing groups. A bounded path/kind/name tree and live member identities protect unrelated passes. Remove only the most recently created leaf if unedited, unreferenced and last in its sibling list. Compare hierarchy on reopen. Arbitrary pass removal and renderer-specific layer naming remain outside scope.

Native fixture checks: `tests/native/weight_snapshot_test.cpp`, `tests/native/render_resources_test.cpp`. Host schema/wire checks: `tests/cinema4d/test_native_extensions.py`. The SDK and licensed comparison are separate pending evidence.

### Procedural trees and typed resources

- [x] Object FieldList tree inspection: page up to 128 layers per request, up to 1024 total with depth and cycle guards; record child/mask topology, native layer/channel/list flags, strength, blending mode, mask presence, scoped object link and secondary data type. Direct stored field lists participate in projected reopen checks and dependency protection. Secondary payloads and arbitrary custom layer authoring are not supported.
- [x] Constraint tag target edit via the existing parameter binding's `constraint_link_edit` payload. A visible single-level stored link must match the scoped prior target. Reject cyclic/foreign links, track-bearing constraint tags and stale slots. Preserve other stored link rows and independently observe the projected link set on reopen. No dynamic target row creation or solver evaluation claim.
- [x] Graph Id and exact signed Int64 input defaults, typed read/write transactions and graph-journal reopen checks. A typed identifier is not an asset repository lookup.
- [x] Cache hierarchy pages for evaluated generator and deformation roots, including valid paths to non-point groups and point/polygon counts. Reject aliases back to the source, repeated nodes, excessive depth and stale evaluated time.

Offline fixture paths: `tests/native/snapshot_pages_test.cpp` and `tests/cinema4d/test_native_extensions.py`. SDK compilation and licensed comparisons remain pending.
