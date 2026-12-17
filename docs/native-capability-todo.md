# Native agent capability checklist

The agent chooses the scene and composes public SDK operations. Keep one Application Genome, the four generic MCP tools, canonical signatures, typed transport, scoped ownership and the dedicated C++ owner. A checked box means the specified implementation and offline checks exist. SDK compilation, execution evidence and production admission are separate. This list tracks work that can proceed without a Cinema 4D license.

## Decisions from PR 11

Reviewed the 263 commits from `6d900cf` through `57b1471`. The persistent session and compositional work established identity, undo and readback. The earlier Python implementations of features such as rendering and rigging are historical. The native migration at `b723a22` and `1da6b61` changed what counts as current support. Reverts `398f372` and `d235a8a` rule out adding a separate runtime route per creative task. The generated receiver work at `0663806` and [public native parity decision](public-sdk-parity.md) at `890d32c` guide new work. The 36 modeling command policies are one family within this architecture.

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

## Open work in priority order

1. [ ] **Property metadata**. Investigate plugin-specific non-string cycle entries and symbolic cycle identifiers. Keep unsupported values opaque.
2. [ ] **Shared bindings**. Use the private SDK coverage report to prioritize missing receiver resolvers, owned and borrowed arguments, compound returns and counted arrays. Add declaration, link and stale-lease fixtures for each family.
3. [ ] **Animation**. Add typed data-key observation, retiming and deletion. Preserve untouched keys and reject stale leases.
4. [ ] **Camera and lighting**. Cover camera switching by take, light shader links and renderer-specific settings through general property codecs.
5. [ ] **Modeling**. Extend verified writes to spline segments and tangents on existing objects. Cover component and attribute editing on large tagged meshes. Review unbound public command candidates against documented operation and selection contracts.
6. [ ] **Materials and nodes**. Extend graph value codecs beyond real defaults, graph asset discovery and transactional disconnect with exact port ownership and rollback.
7. [ ] **Procedural scenes and rigging**. Generalize dependency traversal to effector and field lists, instance arrays, joints, weights and constraints. Test invalid cycles, shared references and remapping.
8. [ ] **Simulation**. Extend public cache and time evaluation contracts beyond the existing rigid-body path. Keep authored state separate from evaluated snapshots.
9. [ ] **Rendering and delivery**. Bind render settings, takes, multipass outputs and asset references to scoped document resources. Verify output containment and artifact manifests.
10. [ ] **Persistence**. Expand checkpoint and reopen observation for new nested values and resource links. Test staged recovery after partial writes and multi-document isolation.

For each change, update the relevant row with its exact scope and test path. Split partially finished rows. Report missing public contracts separately. The SDK coverage summary measures evidence and outstanding work, never a percentage of creative parity.
