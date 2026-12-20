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

## Live checks still outstanding

- Staged joint/weight maps, bind/rest preservation and fresh-process reopen:
  `--rigging-acceptance`.
- The fields scenario now has an operator-reported pass below; broader field
  types and evaluation scenarios retain separate evidence requirements.
- Reflection/specular multipass resource authoring and persisted state:
  `--render-acceptance`. This is separate from rendered-pixel verification.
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
