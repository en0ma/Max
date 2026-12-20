# Managed C++ live acceptance

## Reported result

The operator supplied a successful terminal report from the licensed Windows
Cinema 4D 2027.1.1 installation. This is a real `native_mcp --acceptance`
run using the compiled plugin in `Commandline.exe`, not an offline fixture.

- `verified: true`, `fixture: false`, `execution_backend: native_cpp`.
- 182 routed requests; client exit code 0; client and broker stages complete.
- All 50 managed capabilities have at least one successful observation.
- The session closed successfully and published a scene and checkpoint.
- `auth_rejected: true` and the per-capability rejection counts are expected
  negative tests, not failures.
- `runtime_enabled: false` remains unchanged: this is acceptance evidence.

## Exact reported identity

| Field | Value |
| --- | --- |
| Host version | Cinema 4D 2027.1.1 |
| Host build | `2027101` |
| SDK SHA-256 | `cb837c3f758ea1042952b084564f3583bc4a704e61942e62a8392ad2cdbf4dd5` |
| Loaded binary SHA-256 | `adc53a07d2e148a40624c327851446b6dede2d5d2c6b7d12e8ee4276dcb76f42` |
| Managed contract SHA-256 | `6b32482fe944d2222d4e9342608e6b2cedb1dff7c346f1d52c592dd35ddc10ea` |
| Saved scene SHA-256 | `74cb5c8a5f6677edff2dea1664337e8d6303fc0fd81e3b34577da00660e6ddf7` |
| Closed run directory | `omni-488789a6d4c67245fa10ae1edee75f5b` |

The reported artifacts are `scene.c4d` and `checkpoint.json` under that run
directory in the operator's `C:\omni-work` workspace. The terminal JSON was
supplied in chat; the complete receipt file, previews, saved scene and checkpoint
have not been independently retrieved or committed here. The successful
transcript did not reconfirm the Python checkout revision, so it does not by
itself establish that the receipt-sharing retry path was exercised.

## Scope established by this run

The managed fixture exercised native object creation, stable identities and
hierarchy, local/absolute/world transforms, description-driven scalar/vector/
Boolean parameters, mesh and spline edits, standard materials and assignments,
scalar animation keys, typed numeric and borrowed-resource reads, and the
reviewed reflection invocation. It completed 13 transaction starts, three
commits and ten independently checked rollbacks. Two render previews and the
native save/reopen verification completed successfully.

This establishes the bounded assertions in the managed acceptance fixture for
the identity above. It does not establish arbitrary SDK invocation or full
Cinema 4D feature parity.

## Live scope and remaining checks

- Staged joint/weight maps now have an operator-reported pass below. Actual
  skin deformation, IK and broader rig behavior retain separate requirements.
- The fields scenario now has an operator-reported pass below; broader field
  types and evaluation scenarios retain separate evidence requirements.
- Reflection/specular multipass authoring now has an operator-reported
  edit/save/reopen pass below. Rendered-pixel verification remains separate.
- The desktop attach smoke, viewport updates, manual Undo and document
  close/switch invalidation.
- Other external-document, modeling, graph, simulation and discovery scenarios
  retain their separate evidence requirements.

The three optional headless scenario flags can be combined with
`--acceptance`; see [Windows live testing](windows-live-testing.md).
Use the [desktop guide](desktop-live-testing.md) for the separate UI session.

## Subsequent combined-run report

The next operator-supplied combined run repeated the 182-request managed pass
with the same SDK, binary and contract identity. Its scene digest was
`b7bbf6374fc600b851ab484efe8e44ea2995d5e7cc2a580bae67c402009f7c37`
under `omni-3f6e7d1263f99799990a86663687135d`.

The optional rigging scenario then received native status 4 during
`alloc_polygon` for the 2,052-point fixture. It did not reach joint/weight
verification. In that runner version, the exception also prevented the fields
and render-resource scenarios from running. This is a managed baseline pass
and an optional rigging setup failure, not a pass of the combined command.

The follow-up mesh-writer correction treats `MSG_UPDATE` as a notification and
retains independent full point/face readback. A compiled synthetic regression
covers the same two-page geometry and both notification Boolean values; it
does not establish the cause or resolution on the licensed host. Optional
scenario reporting now collects independent outcomes and a final summary.
A fresh native build and operator rerun are required for those changes.

## Independent optional scenarios on merge 31ff6a4

The operator checked out artifact source
`31ff6a48b82f8f8ba76946c56bc0735ec52493f6` (PR head `68d8437`) and
reported a complete combined command on Cinema 4D 2027.1.1/build `2027101`.
SDK and managed contract hashes match the first report. The loaded binary was
`d1a9e09b51f4e1a653a1bfbc802caf6f94cac08a8cd147e3398c037d871befa5`.

| Scenario | Operator-reported outcome |
| --- | --- |
| Managed | All 182 requests passed and the session closed |
| Fields | Edits and fresh-process reopen passed |
| Rigging | Failed in `alloc_polygon`, page 2 of 2, sequence 2, native status 4 |
| Render resources | Failed with `RuntimeError`; the original report has no assertion label |
| Combined optional group | Failed; independent fields pass retained |

Managed scene SHA-256:
`8473848db94870e554296f89b528e3b6ffa264af37df1bd308a3f04fd8854e0d`,
under `omni-be55c27659ebbe4e128bf357b543f400`.
Fields scene SHA-256:
`b55a06ad23ec57304382782675443909794edf6861b2506808a2fed0d1e633e2`.
This remains operator-supplied terminal evidence; receipt files and scenes have
not been independently retrieved. The fields scenario covers the specific
folder/solid-layer edits, preservation and persisted readback in its fixture.
It does not certify arbitrary field evaluation.

The `MSG_UPDATE` correction did not resolve the rigging failure. Review found
that the detached polygon validator rejects native `Tpoint`/`Tpolygon` storage
tags. The follow-up accepts only these storage tags with correct counts and no
duplicates, retaining tag metadata and independent native geometry snapshots.
A compiled regression now includes those tags. This is a supported code defect,
not yet a licensed confirmation of the reported failure's cause or resolution.
The new diagnostic receipt identifies the failed mesh validation phase, while
render assertion labels distinguish missing descriptions from hierarchy or
persistence mismatches. Neither scenario is marked verified pending rerun.

## Follow-up report with explicit render failure

The operator's next transcript again passed managed acceptance (182 routed
requests, client exit 0 and a closed session) and fields edits/fresh-process
reopen. The SDK, host build and managed contract hashes are unchanged. The
loaded binary SHA-256 was
`a90fea95f42b2e7b2df997bd6350ad67d551b0804c13413a45f4187c6eb36ddb`.
The transcript did not include the checkout revision or plugin metadata.

| Evidence | Reported value |
| --- | --- |
| Managed scene SHA-256 | `4f31cfc26eb2473398e3889371bbf75e24a6c5d60e19a009efd923a5b5459c42` |
| Managed run | `omni-e03f3f4e6511b8f3621a815226ebcf12` |
| Fields scene SHA-256 | `aa5bf3b59ee2aa018886154c06eff4618c71afd93a48b637af358c76f1fea3e9` |
| Rigging | `RuntimeError`, without a native method or stage label |
| Render resources | `acceptance_check: render_pass_description` |
| Combined optional group | `verified: false` |

The missing native rejection label does not by itself prove rigging completed
mesh creation. Code review found another fixture defect: it requires the
weight tag to be the object's only tag, excluding Cinema 4D's geometry storage
tags. The follow-up searches by the native `Tweights` type, rejects missing or
duplicate weights and bounded-traversal failures, and labels all rig assertions.

Render failure identifies a fixture lookup assumption: the multipass type is
not present in the visible description observed on this host. Maxon's RenderData
manual documents reading `MULTIPASSOBJECT_TYPE` using `GetParameter` directly.
The follow-up uses that exact native read with a reviewed, read-only symbolic
selector on a revalidated multipass lease. Generic hidden fields stay outside
the description contract. Offline tests cover the missing-description case,
receiver/type/flag guards, rejected writes and tag traversal. Neither follow-up
is a licensed rigging or render acceptance pass until the rebuilt module is run.

References: [Maxon RenderData manual](https://developers.maxon.net/docs/cpp/2026_2_0/page_manual_renderdata.html)
and [Maxon tag types/icons](https://developers.maxon.net/docs/py/2024_0_0/modules/c4d.bitmaps/RESOURCEIMAGE.html).
The terminal evidence remains operator-supplied; scenes/receipts have not been
independently retrieved.

## Managed, fields and render pass on merge 640f3e4

The operator checked out `640f3e4eb0ee46f5e32e72e58972a3ad327a63cf`,
the merge of head `b227cc39191e88a9f66c8e9e2cd214a0ab85689c`, and
reported a complete combined command. Managed acceptance again passed all
182 requests and closed its session. Both fields and render-resource scenarios
passed edits and fresh-process reopen. The SDK, build `2027101` and managed
contract hashes match the first report.

| Evidence | Reported value |
| --- | --- |
| Loaded binary SHA-256 | `415a53b93482fd02e819fbe50efa4d71fdb486542961c841d9bc9e0179859ede` |
| Managed scene SHA-256 | `1d08404f6db43f64ff7235952b5128ef8988850fd57209215af39ef72f2a2acb` |
| Managed run | `omni-0dccac1d378a67e251877f1fa696b429` |
| Fields scene SHA-256 | `ed97a3574452b030c1009ff726643a5f29efa8713a7cecfb42d42c69b4782c82` |
| Render-resource scene SHA-256 | `970b23eb42ff6f7524d6d7f095670320f1823c30bf268b7ad1362e9feb34e117` |
| Rigging | `set_joint_weight_maps`, native status 4 |
| Combined optional group | `verified: false` |

This establishes the render fixture's temporary reflection folder/layer
insertion and removal, unrelated-output preservation, retained reflection and
specular folder/layer pairs, and persisted native readback for this identity.
It does not establish rendered-pixel correctness. The evidence is still the
operator-supplied terminal report, not independently retrieved scene files.

Rigging progressed beyond mesh setup, joint creation and initial weight reads
to bulk-map publication. Status 4 does not distinguish a rejected SDK setter
from failed native readback. Review found exact Float32 equality for authored
weights despite the backend's documented UInt16 storage. The follow-up admits
only one weight bin (`1/65535`) plus one Float32 epsilon for bulk authored-map
readback; identities, geometry and bind/rest metadata remain exact. Exact
observed priors and authored normalization checks remain intact. Save/reopen
still compares the actual published native state exactly.

The acceptance fixture independently cross-checks Float64 individual reads
through the same Float32 projection as bulk maps, checks authored map errors
within that bound, and reports maximum observed error. Fixed native failure
labels distinguish setter, membership, point-count, snapshot, preserved-state
and map-value checks. These are tested offline; licensed rigging verification
remains pending a new matched build and rerun.

[Maxon SDK specialist explanation of UInt16 weight storage](https://developers.maxon.net/forum/topic/16437/using-setweightmap-multiple-times-can-lead-to-inexplicable-changes-in-weight-values/7).

## Complete combined acceptance on merge 3ec089e

The operator checked out `3ec089e1efdef5abbd0f30ac7af96538a9d87cab`,
the merge of head `e56ba50ed52eab04b066ab39bdb84067e3e55cbf`, and
reported the first successful combined managed/rigging/fields/render run.
The result has `optional_acceptance.verified: true`, `managed_verified: true`,
and all three requested optional scenarios verified.

| Identity/evidence | Reported value |
| --- | --- |
| Host | Cinema 4D 2027.1.1 / build `2027101` |
| SDK SHA-256 | `cb837c3f758ea1042952b084564f3583bc4a704e61942e62a8392ad2cdbf4dd5` |
| Loaded binary SHA-256 | `7c5b5d0d6f2a26cc744f26eed37e875ca92581e173c47589251831ca81ded137` |
| Managed contract SHA-256 | `6b32482fe944d2222d4e9342608e6b2cedb1dff7c346f1d52c592dd35ddc10ea` |
| Managed scene SHA-256 | `93976e2cf6e074b819dee46f56459ef25c2a34e4a4f7384bb9aaf17b3208d25a` |
| Managed run | `omni-17cb4ec939bc2443125b422b023c49e1` |
| Rigging scene SHA-256 | `ef8afe8917c4edb56c347477c9ed2af6833081acb7c50fb6a651975b6de743d4` |
| Fields scene SHA-256 | `4e63dc505d4d735a738037c0fd51ef7fb334e99d66c417090d9802afd6d9de8a` |
| Render-resource scene SHA-256 | `c388d393416eaa47b6f7539f6480ee5fc43b8efb1a935872d1c4b7aec3458e19` |

| Scenario | Scope of the successful report |
| --- | --- |
| Managed | 182 routed requests, client exit 0, completed broker/client and closed session |
| Rigging | 2,052 points, two joints, staged maps verified and fresh-process reopen verified |
| Fields | Guarded field-tree edits and fresh-process reopen verified |
| Render resources | Multipass hierarchy edits and fresh-process reopen verified |

The rigging receipt identifies `uint16_bins_float32_projection`, with
`weight_quantum: 1.5259021896696422e-05` and
`max_weight_error: 1.1444091796875e-05`. The maximum authored error is below
one bin. The fixture also checks joint identities, geometry/bind matrices and
joint rest data, independent individual-weight reads, and exact persisted
readback of the native state that was published.

This report confirms the bounded scenario assertions for the exact build
above. It is operator-supplied terminal evidence; saved scenes and receipt
files have not been independently retrieved. `runtime_enabled: false` remains
unchanged. Actual skin deformation, field evaluation, rendered-pixel/output-file
verification, other external contracts and production admission remain separate.

The original [desktop attach smoke](desktop-live-acceptance.md) has since passed.
The current live milestones are the newer authoring/bell/modeling/animation
scenarios, visible viewport behavior, manual Undo and document close/switch invalidation.
The original smoke can use this tested bundle and matching source checkout.
The newer desktop scenarios require a fresh matching artifact; this historical
headless pass does not establish their SDK or licensed GUI behavior.
