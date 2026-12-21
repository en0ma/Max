# Desktop live acceptance evidence

## Successful desktop MCP smoke

The operator supplied a successful `host.cinema4d.desktop_mcp smoke` terminal
report from the Windows Cinema 4D desktop application using `C:\omni-plugin`.
The reported backend is `native_cpp_desktop`, with `verified: true` and
`document_remains_open: true`.

| Observation | Verified value |
| --- | --- |
| Host build from the native ready receipt | `2027101` |
| Loaded module basename from the ready receipt | `omnibridge_probe.xdl64` |
| Session namespace | `440f959796d075a21e6f742924fdc6bf` |
| Cube resource | `440f959796d075a21e6f742924fdc6bf:e20` |
| Local position (`GetRelPos`) | `[-272, 100, 0]` |
| Absolute position (`GetAbsPos`) | `[-272, 100, 0]` |
| World matrix offset (`GetMg`) | `[-232, 100, 0]` |
| Cube name | `OmniBridge Live Cube` |
| Successful native request/response pairs | 12, sequences 1 through 12 |
| Accepted and closed receipts | Correlated to the same session namespace |

The attached `omni-live.zip` was inspected directly without extracting or
publishing session grant, claim or stop credentials. Its SHA-256 is
`0563191d39e55b8d5bdb49a10e88cc7ae8150b372afc274e0b6803f2c12b352f`.
Every response was decoded against its original request, checking signature,
sequence, receiver and success status. The final position, matrix and name
values were independently checked against the smoke assertions. The archive
contains the native accepted/ready/closed receipts and all twelve call pairs.
Raw session files and the archive are not committed.

The calls comprise two allocations, two object insertions, two renames, two
position writes, and four native reads. The smoke client also exercises the
four generic MCP tools: capability search and description, single invocation,
and batch invocation. These MCP-level operations are established by the
operator's successful smoke report and the reviewed smoke implementation;
the ZIP contains native mailbox receipts rather than a complete MCP transcript.

The ready receipt provides the host build and module location, but the archive
contains no plugin binary, source revision or plugin metadata. It therefore
cannot independently establish the complete bundle identity. The terminal
report and inspected receipts establish the bounded desktop smoke result;
viewport painting and manual interactions were not observed here.

## Remaining desktop checks

- Confirm the demo null and child cube are visibly present and move as expected.
- With the old session stopped/closed, use native Undo/Redo and verify the
  individual edit entries preserve Cinema 4D and the document.
- Prepare and select a fresh session, switch or close its bound document, and
  verify the plugin stops the session and rejects further calls for its old IDs.
- Check invalidation after manual scene edits/Undo during an active session,
  and panel close/reconnection behavior.

Preparing a new session does not bind it automatically. Select the new
`desktop.session` file in **OmniBridge Live Session** before starting its client.
The previous session in this archive is closed and cannot be reused.

See [desktop setup and client connection](desktop-live-testing.md) and the
separate [complete headless acceptance evidence](managed-live-acceptance.md).

## Expanded authoring batch: implementation only

The subsequent parameter/material desktop batch expands the catalog to 36
canonical signatures, adds `authoring-smoke`, and records native Undo entries
for property edits, standard material/channel operations and texture assignment.
A bounded weak-link tag watcher also detects manual tag topology/data changes.
`lifecycle-check` can observe a native close receipt and verify client-side
write dispatch is blocked; it does not infer which operator action caused it.

The original twelve-call smoke above remains the only licensed desktop evidence
recorded here. The expanded flow has synthetic MCP stdio tests and compiled
native guard/Undo/tag-watch fixtures. Fresh SDK builds, licensed authoring,
viewport changes, native Undo/Redo and session revocation checks must still be
performed using the [new testing procedure](desktop-live-testing.md#parameter-and-material-authoring-batch).


## Bell batch: implementation only

The desktop catalog now admits 54 signatures. `bell-smoke` authors a 768-point,
768-quad hollow bell, hanger and clapper, four standard material assignments,
and two rotation tracks containing 18 linear keys. It checks the complete mesh,
key data and native intermediate curve values, then requests a terminal clone
save with independent native load/readback and an artifact hash. The external
bridge does not require a headless input file for this desktop copy.

Regression coverage includes real MCP stdio/mailbox calls against a synthetic
owner, malformed copy receipts, lease reacquisition, oriented manifold mesh
checks, curve readback rejection and compiled numeric-track watcher/admission
fixtures. The Windows `GetObject` macro conflict discovered in the earlier
SDK build has been fixed and has a compiled regression fixture.

No licensed bell run, viewport playback, native Undo/Redo or manual reopen has
been reported yet. The successful twelve-call desktop smoke above remains the
licensed desktop baseline. Follow the [bell procedure](desktop-live-testing.md#bell-modeling-and-animation-batch)
with a newly compiled matching artifact; the report deliberately leaves
`timeline_playback_verified` false until separate operator evidence is supplied.


## SDK build and subsequent desktop expansion

[Actions run 50656598418](https://github.com/en0ma/Max/actions/runs/50656598418)
completed the actual SDK compile/link and published a portable plugin artifact
for the bell batch at PR head `c066ca1` (artifact merge source `0a9baebe`).
This closes that build check, not the licensed bell playback or Undo checks.
The source revision in the artifact metadata remains the required checkout.

The subsequent modeling/animation source batch expands desktop admission to
76 canonical signatures and 56 in-place command policies. `modeling-smoke`
checks selection, a point edit, extrusion, triangulation, UV projection/editing
and spline reversal. `animation-smoke` checks exact-prior numeric key replacement,
movement and deletion while preserving neighboring keys. Both request the
existing terminal native clone-save/load proof and an artifact receipt.

Compiled fixtures cover geometry/selection observation without dirty changes,
hidden geometry-storage tag count/uniqueness checks, and notification/readback
semantics. Real MCP stdio tests use a synthetic owner and reject corrupt UV/key
receipts. Neither new scenario has an operator-reported licensed result yet;
full viewport, playback, native Undo/Redo and manual reopen remain pending.
See the [current procedure](desktop-live-testing.md#modeling-and-animation-editing-batch).


## Conversion batch: implementation only

The existing desktop modeling binding now admits all 60 reviewed command
policies, including Make Editable, Current State to Object, Join and Split;
there are still 76 canonical desktop signatures. Conversion uses the native
scratch-copy path and returns detached ownership. Verified insertion records
one root/subtree NEWOBJ Undo without a source CHANGE entry. The registered
`Osds` factory is admitted for the generator acceptance fixture.

`conversion-smoke` checks complete prior scene hierarchy/transform/mesh state,
source cube dimensions, subdivision output, joined counts, selected Split
corners, result-root ancestry, explicit detached disposal and native clone-save/load.
Its real MCP stdio tests use a synthetic owner and reject source mutation,
wrong-parent insertion and corrupt Split corners. Production-header fixtures
cover storage-aware conversion sources, hierarchy transfer and Undo dispatch.
These fixtures do not prove native Undo/Redo or licensed conversion execution.
No operator-reported conversion run has been recorded yet. Follow the
[new procedure](desktop-live-testing.md#source-preserving-desktop-conversions)
with the newly built matching artifact.


## Desktop rig and timeline batch: implementation only

Desktop admission now contains 78 canonical signatures. Joint creation,
Constraint/IK tag allocation and guarded settings/links/target actions reuse the
existing native owner with tag Undo. Rig watchers additionally copy bounded
public description/value/link state so changes can revoke the session even
without a dirty-counter increment.

`rigging-smoke` checks PSR and three-joint IK authoring, temporary PSR target
Add/Remove, nine linear keys, control/link/curve readback and native clone-save/
load. `timeline-smoke` checks three discrete native evaluation frames for PSR
following and IK root/end/segment invariants. Preview permits only reads and
further seeks until reconnecting, and does not publish an authored save.
Synthetic stdio and compiled policy/watcher/timeline fixtures cover these paths.
No licensed run has been reported for this increment. The original twelve-call
smoke remains the licensed desktop baseline. Skin, weight maps and continuous
playback are separate gaps; manual tag Undo/Redo and visible behavior remain
operator checks.

Desktop authoring refreshes use public `EVENT::NOEXPRESSION`, so a queued GUI
refresh does not run rig expressions outside the verified call. Discrete
preview runs `ExecutePasses` explicitly, then uses the same non-expression
refresh to avoid an unobserved second pass. This policy still needs licensed
viewport confirmation.
