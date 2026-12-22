# Live desktop Cinema 4D MCP

This Windows mode attaches to the document explicitly selected in the desktop
application. It never launches or terminates Cinema 4D. The plugin processes
one typed request per 50 ms dialog timer on the main thread. Python exposes
the existing four generic MCP tools over stdio; it does not import the vendor
Python SDK. Desktop compilation and licensed GUI checks are separate from the
offline protocol fixtures.

## Install the matching artifact

Download a successful **Local Cinema 4D build entrypoint** artifact containing
the desktop implementation. Extract the complete bundle to a fresh directory,
for example `C:\omni-desktop-plugin`. Switch your source checkout to the
`source_sha` in that bundle's `plugin-metadata.json`, including GitHub's merge
revision when the artifact was built from the PR merge ref. Install the normal
`host/cinema4d/requirements-mcp.txt` dependencies in the checkout's `.venv`.

In Cinema 4D, open **Edit > Preferences > Plugins > Add Folder**, select
`C:\omni-desktop-plugin\module`, and restart Cinema 4D. Remove any previous
OmniBridge search path so that exactly one version is loaded. The command is
**OmniBridge Live Session**, available through Extensions or command search.
Keep the full `module\omnibridge_probe` folder, not just the `.xdl64` file.

The bundle from the [successful combined headless run](managed-live-acceptance.md#complete-combined-acceptance-on-merge-3ec089e)
contains this desktop implementation as well. Keep that bundle and its matching
`3ec089e` source checkout. If it is already extracted at `C:\omni-plugin`, add
`C:\omni-plugin\module` in Preferences and use `--bundle C:\omni-plugin`
in the commands below. No new download or headless rerun is needed for these
documentation updates to the original smoke. The [original desktop smoke has a successful report and inspected native receipts](desktop-live-acceptance.md).
The expanded authoring batch below requires a new build; viewport painting,
Undo and lifetime interactions retain their own live evidence requirements.

## Prepare and select a desktop session

From your checked-out repository, run:

```powershell
$live = .\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp prepare --workspace C:\omni-live | ConvertFrom-Json
$live
```

Preparation creates a fresh private `omni-<nonce>` directory containing only
`desktop.session`. On Windows it removes inherited access and grants the
current account access before writing the bearer. Do not print or share that
file's contents. The JSON above contains paths, not the bearer.

Open a new empty Cinema 4D document for the first test. Open **OmniBridge Live
Session**, click **Start: select desktop.session**, and select the file shown
in `$live.select_in_cinema4d`. The active document is now bound to this session.
Keep the panel open. Starting a prepared session is an explicit local UI action;
the agent cannot select another document or supply a session file through MCP.

## Watch a real MCP smoke test

Run this in the same PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp smoke `
  --session $live.session `
  --bundle C:\omni-desktop-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The smoke client starts the external MCP server and exercises discovery,
description, single invocation and batch invocation. It creates a null named
**OmniBridge Live Demo** and a child **OmniBridge Live Cube** in the visible
document. The parent moves to `[40, 0, 0]`, and the cube to `[-272, 100, 0]`
locally. Independent native reads must report that local position and
`[-232, 100, 0]` for the world position. A successful run prints `verified: true`.
The MCP connection then closes; Cinema 4D, the document and the demo stay open.
Each attached write has its own Undo entry. The smoke does not save your scene.

## Connect another MCP client

Prepare a **new** session and select it in the Cinema 4D panel. Configure your
local MCP client to launch the checkout's `.venv\Scripts\python.exe`, with the
repository as its working directory and these arguments:

```text
-m host.cinema4d.desktop_mcp serve --session C:\omni-live\omni-<nonce> --bundle C:\omni-desktop-plugin --archive "C:\Program Files\Maxon Cinema 4D 2027\sdk.zip"
```

The four tools remain `search_capabilities`, `describe_capability`,
`invoke_capability` and `invoke_batch`. Discover exact canonical IDs and schemas;
use the document token in the described input schema and the returned element
IDs for subsequent calls. Loading the plugin alone does not register an MCP
connection in ChatGPT or expose the laptop on the internet.

The original verified desktop subset admitted 21 native signatures: hierarchy and material
traversal, names and types, FPS, local/absolute position, local rotation and scale,
global matrix, and detached object allocation/insertion/free. Allocation accepts
only `Onull`, `Ocube`, `Osphere`, `Ocamera` and `Olight`; insert or free a detached
allocation before another edit. Rotation uses radians; scale uses plain factors.
The current catalog has 76 canonical signatures, including the parameter/material,
bell and modeling/animation batches below. It adds bounded mesh allocation, numeric tracks/keys,
read-only curve evaluation and a terminal workspace scene copy. Deletion,
simulation and graph edits remain outside this desktop mode. Batch edits are
serialized and have individual Undo entries;
they are not an atomic multi-operation Undo transaction.

## Session lifetime

Only one client can claim a grant, and sequence numbers cannot be replayed.
The client checks the bundle's source revision, SDK hash, complete module file
inventory, running host version and actual loaded module path before claiming.
There is no automatic retry after an uncertain response.

Click **Stop session** before manual edits or Undo. Closing the panel, switching
or closing the bound document, a manual scene/Undo change, plugin shutdown or
15 minutes of inactivity ends the session and invalidates its IDs. The plugin
uses weak document and element links before dereferencing saved pointers.
Prepare and select a new session to reconnect. No Cinema 4D process is killed.
If a client disappears without disconnecting, Stop in the panel revokes it;
the inactivity deadline is the fallback.

The native transport has compiled fixture coverage, and the desktop Python
bridge is tested with actual MCP stdio processes and a synthetic native owner.
Those offline tests do not establish live behavior. The desktop smoke above now
has an [operator-reported pass with inspected native receipts](desktop-live-acceptance.md).
Manual viewport, Undo and document-close/switch checks remain outstanding on
the licensed Windows installation.

After a successful smoke, the client closes that session. You may test manual
Undo/Redo after it has stopped. For the next client, `prepare` creates fresh
paths in `$live`; select `$live.select_in_cinema4d` in the panel again. It does
not automatically replace the previous bound session. If `$live` has printed
no paths yet, preparation has not provided a usable session result.

## Parameter and material authoring batch

The parameter/material batch expanded the desktop catalog to 36 signatures;
the bell batch brought it to 54. The current modeling/animation batch brings it to 76. The earlier batch adds
visible object/material description discovery and typed property reads/writes,
standard material allocation/insertion, channel state, attached-tag traversal,
and texture-tag material assignment. Writable property kinds are Boolean,
Int32, real, vector/color and text. Link/container property writes, render
setting property receivers and generic tag property writes remain excluded.
Material allocation accepts `Mmaterial`; tag allocation accepts `Ttexture`
and, with the bell batch, `Tphong`.
Every attached write has an individual native Undo entry; detached allocations
remain owned by the session until inserted or freed. Batches are serialized,
not one atomic Undo group. Tag leases must be reacquired after mutations.

This batch requires a newly compiled Actions artifact and its exact metadata
source checkout. The previously verified 21-signature artifact can still run
the original smoke; it cannot run these additions. Quit Cinema 4D before
replacing a loaded Windows binary, install one complete module version, restart
Cinema 4D and prepare/select a fresh session on a new empty test document.

Run the expanded smoke after selecting that session in the panel:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp authoring-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

It retains the original transform checks, then discovers properties and verifies:

| Native property | Authored value |
| --- | --- |
| Cube dimensions (`PRIM_CUBE_LEN`) | `[160, 120, 80]` |
| Sphere radius (`PRIM_SPHERE_RAD`) | `60` |
| Light brightness (`LIGHT_BRIGHTNESS`) | `0.625` |
| Camera focal length (`CAMERA_FOCUS`) | `50` |
| Standard material color (`MATERIAL_COLOR_COLOR`) | `[0.125, 0.5, 0.75]` |

The fixture creates named sphere/light/camera objects, enables the material's
color channel if necessary and assigns the material to the cube with a texture
tag. It rewalks attached tags after assignment and reads the material reference
through a fresh lease. Success reports `authoring.verified: true`, five property
checks and `assignment_verified: true`. The session closes, leaving the test
scene open and unsaved. These checks establish authored native values and
links, not rendered pixels or color-managed viewport appearance.

### Undo/Redo and session revocation acceptance

After the smoke has closed its session, Undo the final material assignment in
Cinema 4D and inspect the texture tag; Redo should restore it. Continue Undo/Redo
through color, channel (if changed), material/tag insertion and geometry edits
and verify the scene stays usable. These are native Undo entries, and their
licensed GUI behavior must be reported separately from offline fixtures.

To verify closure after a manual scene edit, Undo, document switch/close or
panel close, prepare and select a new session first. In PowerShell run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp lifecycle-check `
  --session $live.session --timeout 120
```

While this waits, perform **one** chosen UI action. The command verifies a
nonce-correlated native close receipt and that the client cannot dispatch a
write afterwards. Success reports `session_closed: true` and
`writes_blocked_before_dispatch: true`. It never owns or terminates Cinema 4D.
Repeat with a newly prepared/selected session for each UI action. A close
receipt alone does not identify its trigger; record the action you performed.
The same check can observe an explicit Stop, but that does not establish
Undo/document-switch behavior.

Native Undo ordering/failure cleanup and tag-change detection have compiled
fixtures. The authoring flow has real MCP stdio tests against a synthetic
native owner, including bad-value and bad-assignment rejection. Actual SDK
compilation and licensed desktop authoring/Undo/revocation remain pending.


## Bell modeling and animation batch

Install a **new successful build containing this batch**, match the checkout to
its metadata `source_sha`, and restart Cinema 4D with that single module path.
The older `3ec089e` artifact cannot run this recipe. The previous authoring
build failed because Windows aliased the SDK's `GetObject` method; the source
now explicitly removes that macro before the desktop tag/track watchers.
A successful earlier artifact does not establish that this batch compiled.

Create a new empty document, stop playback and move the timeline to its first
frame **before** preparing/selecting a fresh session. Keep the timeline at that
frame until the client exits. The recipe requires a nonnegative timeline with
at least eight frames, at 1–240 FPS; a standard new document is suitable.
Changing the timeline, FPS, curves or scene during the session revokes it.

After selecting `$live.select_in_cinema4d` in the Live Session panel, run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp bell-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The recipe creates **OmniBridge Bell**, with a hollow polygon body, a vertical
hanger, a clapper rod and ball, and a brass-colored standard material. It uses
48 radial segments and a 16-point cross-section: 768 points and 768 quads,
with wall thickness, an open mouth and a small crown opening. It reads back
every coordinate and polygon index and verifies the four material assignments.
The standard color is not a calibrated metallic shader or a rendered image.

Two rotation tracks receive nine linear keys each, for a damped-looking authored
bell/clapper swing. Keys use the document's FPS and start frame, spaced up to
eight frames apart to fit its range. The client checks all key times, values and
interpolation, then evaluates the native numeric curves at eight intermediate
times per track. Track leases are reacquired after every mutation. This is
keyframed motion; it does not simulate contact, dynamics or bell sound.

The final call saves a native **clone** into the private session's
`external-result.c4d`. The plugin independently loads that file and compares
its supported authored state, including mesh geometry, tracks and materials,
then verifies the original scene still matches. The bridge hashes the saved
file and publishes `desktop-artifact.json` with the session/build identity.
This terminal save closes the binding; it does not rename the open original or
mark it saved. It uses an independent load in the same process, rather than the
separate-process reopen used by the optional headless scenarios.

Success reports `verified: true`, `keys: 18`,
`mesh_readback_verified: true`, `curve_evaluation_verified: true` and
`native_save_reload_verified: true`, plus the scene copy's path and SHA-256.
`timeline_playback_verified` remains **false**: curve samples alone do not
establish visible document playback. A rejected operation stops the recipe;
completed edits may remain in the document and can be undone after closure.

After the session has closed:

1. Frame the bell in the viewport and play the timeline. Confirm that the body
   swings about its crown and the clapper swings relative to the body.
2. Stop playback, inspect the two rotation tracks, and test native Undo/Redo
   through key insertion, track insertion, texture assignment and mesh creation.
3. Open the reported `.c4d` copy in another document and inspect/play it again.
   Record visible playback, Undo/Redo and manual reopen separately from the JSON.
4. Test timeline or key editing during a **new** bound session with
   `lifecycle-check`; confirm the old session stops and cannot dispatch writes.

The desktop mesh allocation limit is 4,096 points and 4,096 quads per object.
Numeric track authoring covers attached objects/materials and x/y/z component
paths. The watcher bounds the document to 4,096 tracks and 32,768 keys and
rejects unsupported keyed payloads. Render settings, arbitrary scene save
paths and timeline evaluation writes are not part of this desktop subset.
Offline recipe/MCP/guard fixtures do not replace the licensed checks above.


## Modeling and animation editing batch

This batch adds 22 canonical routes for a total of **76**. The one existing
`SendModelingCommand` binding now admits **56 in-place policies**, selected from
the 60-policy shared native registry. Selection commands, extrusion, bevel,
cuts, subdivision, triangulation, UV operations and spline operations retain
the headless owner's exact input, static-object, tag-layout and remap checks.
Read each capability's current schema and `native_command_policies` before use.
The subsequent conversion batch below admits Make Editable, Current State to
Object, Join and Split through detached root ownership and insertion Undo. No arbitrary command ID or UI command replay is introduced.

Other additions are spline allocation and fixed-size segment/tangent writes;
point, polygon-group, component-selection, UV, normal and vertex-weight reads;
and point/UV/normal/weight edits plus UV projection, explicit N-gons and target
welding on supported objects. Attribute writes require the attached **object**
receiver and the native owner must resolve an unambiguous supported tag. Numeric
key replacement, movement and deletion require a complete prior numeric key and
a current object/material track lease. Nonnumeric/PLA edits remain outside this
desktop subset. Reacquire leases after each mutation and component indices after
topology changes. These are reviewed contracts, not universal tag support.

All attached writes use individual native Undo entries. Modeling/attribute writes
record full object/substructure Undo before the SDK operation. Geometry snapshots
also compare points, faces, N-gons, selections, visibility and supported tag
values on each poll, so manual edits can revoke the session without depending
only on a parent's DATA counter. The aggregate numeric snapshot budget is 16 MiB;
large or unsupported scenes may refuse binding. Hidden SDK point/polygon and
spline storage tags are count-checked rather than treated as authored plugins.

Install a **new successful artifact containing this batch**, check out its
metadata source SHA, and restart Cinema 4D with exactly one matching module.
The earlier successful bell build cannot execute the new routes. For each test,
create a new empty document, stop playback, move to frame zero, and prepare and
select a **fresh** session using the procedure above. Do not interact with the
scene while a smoke client is running.

For modeling, after selecting the new session in the panel, run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp modeling-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The scenario creates a 3-by-3 quad panel, verifies selection through an
independent page, edits a point, extrudes the central face and triangulates.
It verifies triangle connectivity, generates planar UVs, edits/reads a UV corner,
and creates/reverses a four-point spline with complete point-order readback.
Success includes `selection_verified`, `point_edit_verified`,
`extrusion_verified`, `triangulation_verified`, `uv_edit_verified` and
`spline_order_verified`. The native owner performs its stronger independent
geometry and preservation checks before each successful receipt.

For animation, create another empty document with at least 24 frames at its
current FPS, then prepare and select **another** session. Run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp animation-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The scenario creates a null and three linear rotation keys. It replaces the
middle value using an exact prior key, moves it from frame 12 to frame 15 and
then deletes that key. Every stage checks the complete curve, including the
unchanged neighbors and the returned before/after key pair. It evaluates the
remaining two-key zero-valued curve. Success includes `replacement_verified`,
`move_verified`, `deletion_verified` and `curve_evaluation_verified`. This is a
key-editing test; the bell scenario is the separate visible-motion example.

Both scenarios end with a cloned scene save, native load/readback and a hashed
`external-result.c4d` receipt. They leave Cinema 4D and the original document
open. After closure, inspect the geometry/UVs or key tracks, open the scene copy,
and test Undo/Redo through the edits. `viewport_verified` or
`timeline_playback_verified`, and `undo_redo_verified`, remain false in the
programmatic reports; record those manual observations separately.

For revocation checks, use a fresh session and `lifecycle-check` for each manual
point, component selection, UV or key edit. A close receipt proves revocation,
while the operator's recorded action identifies its trigger. The new scenarios
have real MCP stdio/mailbox tests with a synthetic owner, including rejected
corrupt UV/key receipts. Those tests do not establish licensed SDK behavior.


## Source-preserving desktop conversions

The desktop catalog still contains **76 canonical signatures**; its existing
`SendModelingCommand` binding now admits all **60 reviewed policies**, including
Make Editable, Current State to Object, Join and Split. `Osds` is also admitted
by the existing registered object factory. This does not expose arbitrary
commands, automatic source deletion, or all generator/plugin combinations.

A conversion runs on a scratch copy and the native owner independently compares
the supported authored source scene before returning. Its result is a **detached
root lease** (`:d...`), not a scene element. Insert it with `insert_object` on the
document, or release it with `free_object`. Insert or free before another edit;
never retry an uncertain transfer or reuse an already consumed lease. Closing
the session releases uninserted ownership while leaving the desktop document open.

Conversion creates no source CHANGE Undo entry. After the full result hierarchy
has been inserted and verified, one NEWOBJ Undo entry is recorded for its root.
The existing descendants remain owned by that root; they are not individually
inserted or given duplicate NEWOBJ entries. Naming or moving the inserted result
is a separate normal edit. The intended Undo behavior must be checked in the
licensed application; synthetic fixtures cannot establish the native Undo buffer.

| Command | Required source and operands |
| --- | --- |
| `MCOMMAND_MAKEEDITABLE` | Supported static primitive; `all`, empty selection, empty settings |
| `MCOMMAND_CURRENTSTATETOOBJECT` | Reviewed closed generator/dependency hierarchy; `all`, empty selection and explicit CSTO settings |
| `MCOMMAND_JOIN` | Null with 2–16 static polygon children and compatible supported tags; `all`, empty selection, `MDATA_JOIN_MERGE_SELTAGS: false` |
| `MCOMMAND_SPLIT` | Supported static polygon mesh; `polygon`, selected face indices or `current`, `MDATA_SPLIT_KEEPPOLYGONS: true` |

Current State to Object can return a polygon or a null/polygon hierarchy;
multiple independent SDK roots are grouped under one native null for transfer.
The native owner verifies transforms, hierarchy, geometry and supported attributes.
Join/ Split retain their exact native corner/attribute comparisons. Unknown tag
payloads and unreviewed dependencies remain rejected. Native point/polygon storage
tags on Join inputs are accepted only with unique matching array counts.

Install a **new matching build containing this conversion batch**, check out its
metadata source SHA, restart Cinema 4D and create a new empty document with
playback stopped. Prepare and select a fresh session as above, then run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp conversion-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The scenario constructs an explicitly sized cube, a subdivision generator with
another cube, and two editable panels under a Join null. It converts each source
and inserts the returned root under **OmniBridge Conversion Results**. It checks:

- All prior elements retain their names, hierarchy order, parent, transforms,
  matrices and complete polygon arrays after each insertion. Cube parameters
  are read again. The native owner separately checks its broader source snapshot.
- The editable cube matches the authored 80 × 100 × 60 dimensions, the generator
  produces subdivided polygon geometry, Join produces 10 points/3 polygons and
  Split returns the selected second panel face with matching corner coordinates.
- Every added node belongs to the one inserted root. A fifth, unused conversion
  is explicitly freed and the document snapshot must remain unchanged.
- The final scene copy passes the existing native clone-save/load checks and
  receives the standard hashed `external-result.c4d` artifact receipt.

The source fixtures remain under **OmniBridge Conversion Sources**. Result
transforms are the native returned transforms, so some copies may overlap their
sources. Inspect or move them after the session closes. The small fixture is
kept within the existing 1,024-request session budget; do not add arbitrary
scene content to this acceptance document.

Success reports four `conversions`, `source_preservation_verified`,
`result_hierarchies_verified`, `detached_release_verified` and
`native_save_reload_verified`. `viewport_verified` and `undo_redo_verified`
remain false. After closure, inspect all four results, Undo/Redo result naming
and insertion (including every child), confirm the originals remain, and open
the saved scene copy in another document. Record those manual results separately.
Also test stopping a fresh session while it owns an uninserted conversion result;
Cinema 4D and the original source must remain usable.


## Desktop PSR/IK and timeline preview batch

Download a newly compiled matching bundle and use its metadata source revision.
Run each scenario on a **fresh empty Cinema 4D document**, with playback stopped
at frame 0 and at least frames 0–24 in range. Each scenario requires a new
prepared session, selected in OmniBridge Live Session as in the setup above.

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp rigging-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

This authors a PSR controller/goal and visible follower cube, and a three-joint
2D IK chain with goal and pole. It checks guarded settings/links, the public PSR
Add/Remove buttons, and nine linear keys, then saves a verified native clone.
The selected original remains open. `solver_evaluation_verified: false` is
intentional: this command checks authored state and copy persistence.
After the session closes, inspect tags/keys and manual Undo/Redo and reopen the
reported scene copy. Native Undo publication is implemented; visual/manual
results still need operator evidence.

For evaluated poses, open another fresh empty document, prepare/select a fresh
session, and run:

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp timeline-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

This authors the rigs, seeks frames 0, 12 and 24, and checks native PSR follower
positions plus IK goal/end agreement, fixed root and both segment lengths.
It leaves the document open at the final sampled frame. It does not save an
evaluated authored artifact or prove continuous playback. Inspect the viewport
and test playback separately after the session has ended.

The generic `set_time` binding accepts seconds aligned to an integral frame
0–240, within the document range, with FPS 1–240. Native animation/expression/
cache passes update the supported desktop object families and PSR/IK rigs.
Playback must be stopped. Other plugin objects and simulation tags remain excluded. The bounded Skin
preview below uses the same paused timeline policy. After the first successful seek, only
reads/further seeks are allowed; even seeking back to zero does not re-enable
writes or verified save. Prepare/select a fresh session before authoring again.
Playhead changes have no scene Undo entry. Manual changes to rig values/targets,
tag animation, time, geometry or document membership revoke an active session.
Other constraint families, unrestricted seeking
and play/stop remain separate work.

Desktop authoring refreshes use public `EVENT::NOEXPRESSION`, so a queued GUI
refresh does not run rig expressions outside the verified call. Discrete
preview runs `ExecutePasses` explicitly, then uses the same non-expression
refresh to avoid an unobserved second pass. This policy still needs licensed
viewport confirmation.

## Desktop Skin authoring

Use a matching plugin and checkout. Prepare a new session and select a fresh
empty document stopped at frame zero. Run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m host.cinema4d.desktop_mcp skin-smoke `
  --session $live.session `
  --bundle C:\omni-plugin `
  --archive 'C:\Program Files\Maxon Cinema 4D 2027\sdk.zip'
```

The client builds a two-quad mesh, two joints and a Skin child, inserts a weight
tag, binds the current pose and stages two half-strength maps with
`normalize=true`. It compares indexed influences with dense map pages and
individual point reads. It verifies the joint links,
rest and geometry matrices, all 12 weights and the original mesh before the
terminal clone-save/load. One point remains unweighted and two share influences.
The selected document remains open. The receipt covers authored state only.

Each staged map page needs the same live tag lease, ordered joint IDs and point
count. Supply all pages consecutively with the same normalization policy.
By default the supplied weights at each point must total zero or one. With
`normalize=true`, each nonzero point total becomes the divisor for that
point across all joints. Zero totals stay zero. Input weights remain in [0,1].
The bridge projects the completed map to Float32 before calling SetWeightMap.
A false result means staging continues.
Only the final page publishes the complete normalized map under tag CHANGE
Undo. Reacquire the tag after publication. A rejected upload may require a
fresh session. The watcher compares bounded joint, rest, bind and weight data.

For licensed verification, reopen the reported clone separately. In the original
document, undo and redo the complete map and inspect the joint and rest data.
In a separate session manually edit a weight and verify that the panel revokes
the session. Record the matching build identity and results. Use the separate licensed headless Skin
cases for additional rotation and scaling checks.

### Desktop Skin preview

Prepare another session with a new empty document stopped at frame zero and
at least 24 frames in range. Run the same command with `skin-preview` in place
of `skin-smoke`. The client binds the rig, keys root translation and seeks to
frames 0, 12 and 24. Inspect the weighted points moving by 0, 10 and −5 units
along X while the unweighted point stays fixed. The client compares native
deformation cache points, faces and the identity local matrix of the cache root, checks the cache frame and FPS, and
verifies that the authored mesh and its world matrix stay unchanged.

The owner accepts a single leaf Skin child of a polygon mesh with one weight
tag, scoped joints and valid rest matrices. Nonzero point totals must be
within 0.00004 of one. The mesh, Skin child and weight tag must have no tracks.
The first seek ends authoring for the session. Preview produces no saved copy
and makes no continuous playback claim. Licensed viewport checks remain open.
