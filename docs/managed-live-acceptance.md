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
- Nested field layers and their persisted state: `--fields-acceptance`.
- Reflection/specular multipass resource authoring and persisted state:
  `--render-acceptance`. This is separate from rendered-pixel verification.
- The desktop attach smoke, viewport updates, manual Undo and document
  close/switch invalidation.
- Other external-document, modeling, graph, simulation and discovery scenarios
  retain their separate evidence requirements.

The three optional headless scenario flags can be combined with
`--acceptance`; see [Windows live testing](windows-live-testing.md).
Use the [desktop guide](desktop-live-testing.md) for the separate UI session.
