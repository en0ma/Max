# Live Cinema 4D tests with an Actions build

The [recorded managed live baseline](managed-live-acceptance.md) completed all 182 requests on Cinema 4D 2027.1.1. Managed acceptance and all three optional scenarios (rigging, fields and render resources) now have a successful operator-reported combined run, including fresh-process reopen; see the latest report in that evidence file.

For changes in an already opened desktop window, use the separate
[desktop live-session instructions](desktop-live-testing.md). The commands
below launch an isolated Commandline process and do not attach to the UI.

The Local Cinema 4D build entrypoint workflow publishes
`omnibridge-c4d-plugin-<commit>`. Download the artifact from a successful run
and extract it, keeping the complete `module` directory. Fresh and cached
builds both include the module resources, scene catalog and
`plugin-metadata.json`. The SDK archive comes from your local Cinema 4D
installation.

The current workflow pins Cinema 4D 2027.1.1. The preflight compares the actual
`Commandline.exe` file version, exact SDK archive hash, source revision,
catalog contract and all module file hashes before starting a process.
The laptop does not need Visual Studio to use a compiled artifact.

Clone the source and install the external Python client dependencies with
Python 3.11 or newer:

```powershell
git clone --branch feature/persistent-scene-runtime https://github.com/en0ma/Max.git
cd Max
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r host/cinema4d/requirements-mcp.txt
```

Check the artifact's exact source revision. Pull request builds may use
GitHub's merge revision, rather than the branch head:

```powershell
$meta = Get-Content C:\omni-plugin\plugin-metadata.json -Raw | ConvertFrom-Json
git fetch origin feature/persistent-scene-runtime
git fetch origin pull/11/merge
git switch --detach $meta.source_sha
```

Keep local work committed before switching revisions. If a revision from an
older run is no longer fetchable, download a new successful build.

Run the preflight with your actual installation and extracted artifact paths:

```powershell
.\scripts\test-cinema4d-bundle.ps1 -Cinema4D 'C:\Program Files\Maxon Cinema 4D 2027' -Bundle C:\omni-plugin -Python .\.venv\Scripts\python.exe
```

If the installation has no unique `sdk.zip`, add
`-SdkArchive C:\path\to\sdk.zip`. Preflight reads local files without
launching Cinema 4D.

Once Commandline is authorized on the laptop, run the managed live suite:

```powershell
.\scripts\test-cinema4d-bundle.ps1 -Cinema4D 'C:\Program Files\Maxon Cinema 4D 2027' -Bundle C:\omni-plugin -Python .\.venv\Scripts\python.exe -RunAcceptance -ConfirmAuthorizedHost -Workspace C:\omni-work
```

The runner starts a dedicated Commandline process, loads the downloaded
module through `g_additionalModulePath`, runs the existing managed MCP suite,
and writes receipts, previews, a scene and checkpoint under a new
`C:\omni-work\omni-<nonce>` directory. The wrapper does not log in, assign
a seat or alter licensing. A successful managed run establishes only that
suite; newer external fields, rigging and render operations still need their
own licensed acceptance cases.

Add `-IncludeRigging` to the live command to create a separate 2,052-point
mesh and two joints, stage four map pages, verify map reads against individual
weights, preserve bind and rest data, save, and compare again in a fresh
Commandline process. The separate result is `rigging-acceptance.json` in the
managed run directory. The combined operator-reported licensed run passed this
weight authoring scenario; it does not prove deformation.

For startup delays, use `-StartupTimeout 900` (maximum 1800 seconds).
Add `-IncludeFields` to exercise a newly prepared Plain Effector: discover
the visible `FIELDS` path, create nested folders and solid layers, edit
strength and blending, move a layer between branches, and remove temporary
subtrees while preserving the retained branch.

Add `-IncludeRender` to exercise reflection/specular multipass folders and
matching child layers. It checks the existing pass tree, appends and removes
a temporary pair, then saves two persistent pairs plus material normal, material
UV, motion-vector and Blend outputs. A fresh process opens the saved copy,
enables shadow and disables diffuse on the existing Blend pass. A second fresh
process verifies the ordered hierarchy and both flags. Check
`existing_blend_verified`, `reopen_processes` (2) and the final authored scene
digest in the receipt. Rendered pixel files require a separate test.

For manual calls, `blend_channel` accepts `MULTIPASSOBJECT_DIFFUSE` or
`MULTIPASSOBJECT_SHADOW`. Supply the channel, previous diffuse Boolean,
previous shadow Boolean and desired channel Boolean to `set_blend_channel`.
Use an active-settings lease for a single top-level Blend leaf. Keep at least
one of the two channels enabled. Animated settings or passes, take-derived
leases and passes with recorded property edits are excluded.

Each optional scenario starts from its own copy of the managed suite's saved
scene, saves its changes, and checks them again in a fresh Commandline
process. Receipts are `fields-acceptance.json` and
`render-acceptance.json` in the managed run directory. The three authored-state
switches can be combined:

```powershell
.\scripts\test-cinema4d-bundle.ps1 -Cinema4D 'C:\Program Files\Maxon Cinema 4D 2027' -Bundle C:\omni-plugin -Python .\.venv\Scripts\python.exe -RunAcceptance -ConfirmAuthorizedHost -Workspace C:\omni-work -IncludeRigging -IncludeFields -IncludeRender
```

The fields scenario has operator-reported licensed edit/save/reopen passes.
The earlier reflection/specular scenario passed on the licensed host. The expanded Blend scenario still needs a matching live run.
Both scenarios have offline
orchestration tests. The field fixture expects a fresh empty FieldList.
Start with a source free of the six top-level kinds added by the render fixture so each insertion has a unique kind.

Add `-IncludeSkin` for the new deformation scenario. Download a newly compiled
matching artifact first; the earlier passing plugin does not contain the bind
operation. The scenario creates a six-point mesh, a Skin deformer, a two-joint
chain and three root-translation keys. It binds through the native SDK, saves
authored state, and evaluates frames 0, 1 and 2 in two fresh Commandline
processes. Native deformation-cache points and faces must match; weighted
points move while one unweighted control point, the mesh transform and the
authored mesh stay unchanged. Reopened rest state, maps and keys must also match.
The translation case uses installed Skin defaults. Two additional cases set
explicit public linear weighting, mesh coordinates, object transforms and no
length scaling: independent parent/child bank rotations with mixed weights,
then nonuniform object-scale animation. Each compares observed joint matrices,
channels, deformation points and topology; the mesh and unweighted control
must remain fixed. Mixed weights are checked at the native map resolution.
These cases have offline checks only; licensed results remain pending. They
do not establish spherical/dual-quaternion Skin, length/volume compensation or
all possible rigs.

```powershell
.\scripts\test-cinema4d-bundle.ps1 -Cinema4D 'C:\Program Files\Maxon Cinema 4D 2027' -Bundle C:\omni-plugin -Python .\.venv\Scripts\python.exe -RunAcceptance -ConfirmAuthorizedHost -Workspace C:\omni-work -IncludeSkin
```

Alternatively, append `--skin-acceptance` to the existing Python
`host.cinema4d.native_mcp --acceptance` command. It can be combined with all
three existing optional flags. The result is `skin-acceptance.json` in the
managed run directory. These Commandline checks do not change the opened UI.

Add `-IncludeRigControls` (or Python `--rig-controls-acceptance`) for fifteen
cases: single-target PSR, two-target PSR, grouped target editing, reopened-target
deletion with distinct, empty and duplicate links, 2D IK, pure FK, 25%, 50% and 75% IK/FK blending, 3D IK, a nested side branch, a
four-deep side tree with an intermediate-joint branch, and a six-joint chain. The pure FK
control must follow authored root rotations instead of the animated IK goal.
Target discovery uses the live description,
including the initial dynamic PSR slot. No guessed target IDs or arbitrary
buttons are invoked. Checks cover endpoint/goal agreement, preserved segment
lengths, a fixed root, persisted controls/links/curves and fresh-process repeat.

```powershell
.\scripts\test-cinema4d-bundle.ps1 -Cinema4D 'C:\Program Files\Maxon Cinema 4D 2027' -Bundle C:\omni-plugin -Python .\.venv\Scripts\python.exe -RunAcceptance -ConfirmAuthorizedHost -Workspace C:\omni-work -IncludeSkin -IncludeRigControls
```

Every case starts from the managed saved source, saves authored state, then
uses two fresh evaluation processes. No evaluated state is saved as authored
state. `skin-acceptance.json` and `rig_controls-acceptance.json`
contain nested case proofs and digests. Failures include a fixed
`acceptance_case` and check or native rejection when available. The rig-control
suite has offline checks only; licensed PSR/IK/FK execution remains pending.

The expanded rig suite also appends one target using the public PSR Add button
and checks the mean of two fresh equal-default-weight targets. It tests three
IK/FK poses distinct from both endpoints, 3D goals with nonzero Z motion and a
3D chain with a joint side branch. Its joints must preserve local transforms
and follow only their parents' world transforms. The blend check compares tip positions pairwise on frames 1 and 2 and checks
reach, length, control values and repeatability. It leaves the exact solver
interpolation formula unspecified.

Rig controls now use fifteen authored cases and two independent evaluation
reopens per case. Each of the three deletion cases adds one authored reopen/save, for a total of
**48 processes**, in addition to the three Skin cases' nine
processes when both switches are selected. Download a newly compiled matching
artifact for these additions. Case failures identify `multi_constraint`,
`blend_quarter`, `blend`, `blend_three_quarters`, `ik3d`, `ik_branch`, `target_editing`, `target_delete`, `target_empty`, `target_duplicate`, `ik_deep_branch`
or `ik_long` as appropriate. The target-editing
case appends and removes one temporary empty target, authors 25/75 weights,
swaps complete target rows and verifies the weighted native result on reopen.
Weight and flag association uses public description groups, with no guessed
dynamic ID stride. Removal is limited to an unedited session-created final row;
reordering moves logical payloads while retaining native slot IDs. The branch
case now includes a side child and checks both joints' local and world poses.
The three deletion cases reopen a three-row constraint, delete the middle
row, then save and verify the 25/75 survivors in two fresh processes. The
middle row points to a separate object, stays empty, or shares the first
object with a different weight. These scenarios still need licensed results. `ik_deep_branch` reaches the four-joint side-depth bound and
adds a branch to the middle joint. `ik_long` checks all five segments of a
six-joint chain. Custom row data, empty/duplicate-target deletion, broader rig
references, exact blend-ratio accuracy and solver snap/reset remain open. Bone/uniform/bone-axis/bone-volume Skin
choices can be authored through reviewed symbols; their numerical compensation
scenarios remain separate pending work.

The managed report is labeled `acceptance_scope: managed`; its success does
not mean the requested optional scenarios passed. Each optional scenario now
runs independently from the saved managed scene, even if an earlier scenario
fails. Results are written to the requested scenario JSON files and a final
`optional-acceptance.json` in the managed run directory. The final report is
verified only if every requested scenario passes; otherwise the command exits
with code 1 after collecting the independent results. Failed native mesh
uploads include the method, page and sequence, without replaying the request.

Version, source or hash failures must be resolved before launching; use a
matching artifact and checkout. SDK compilation and these local checks do not
substitute for a successful live receipt.

## Transform contract correction

`get_absolute_position` is the canonical `BaseObject::GetAbsPos()` binding:
it includes frozen transforms but returns coordinates within the parent.
World position is the translation (first three values) of
`get_global_matrix`, the existing `BaseObject::GetMg()` binding. For a child
at `[-272, 100, 0]` under a parent translated by `[40, 0, 0]`, these reads
must return `[-272, 100, 0]` and `[-232, 100, 0]` respectively.

The earlier catalog called `GetAbsPos` `get_world_position`, and its live
acceptance stopped after request 15 with `scene_transform`. Use a newly
built artifact and its exact source revision for the corrected contract;
the old catalog is deliberately rejected. Do not edit the downloaded
catalog or metadata to make an older bundle pass verification.

## Stored values and description parameters

Raw `BaseContainer::GetInt32` / `GetFloat` reads are restricted to the reviewed
sphere segments/radius entries and require a present value of the exact native
type. A description parameter is not necessarily stored in that container;
Maxon's [BaseList2D documentation](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_base_list2_d.html)
specifically lists `LightObject` among these
cases. Light intensity continues to use the reviewed `GetParameter` description
route. The earlier acceptance request 100 incorrectly requested light intensity
through `GetFloat` and received native rejection status 3. The corrected fixture
verifies the sphere's stored radius, retains the separate light-intensity
description readback, and rejects raw-container requests for light intensity
before dispatch. Download a matching new bundle/catalog to run this correction.

## Windows receipt sharing

A receipt can briefly exist while Windows still prevents another process from
opening it. The runner retries only the receipt read for up to two seconds,
within the existing deadline, for sharing/lock errors (32/33) or the CRT's
ambiguous `EACCES` without a Windows error code. Explicit access denial (5),
invalid receipts and correlation failures still fail. The original native
request and sequence are never resubmitted. The same handling applies to
desktop receipt polling. A startup failure while reading `ready` occurs before
feature requests; a fresh acceptance run is safe after that startup failure.


Optional failures now include `acceptance_check` for reviewed field/render
assertions and `native_stage` when the native mesh owner publishes a diagnostic.
Mesh diagnostics are fixed phase labels in `<sequence>.diagnostic`, correlated
to the session nonce and request sequence and published before the response.
They do not alter the wire status or replay any SDK operation. Missing, stale
or unrecognized diagnostic receipts leave the original failure intact.

The render acceptance reader uses `parameter_get` with the reviewed symbolic
selector `MULTIPASSOBJECT_TYPE` and flags `0`. The native owner resolves the
SDK DescID only on a current multipass render lease and validates the returned
Int32. The selector is read-only; generic hidden-description access and
`parameter_set` are not expanded. Existing numeric description paths continue
through their visible-description checks. The external read argument schema
changes, so use a matching artifact/source checkout and regenerate any pinned
external catalog or job fingerprints rather than resuming old jobs silently.

The rigging fixture finds its single native `Tweights` tag by type while
walking a bounded attached-tag chain, including the internal geometry storage
tags. Missing, duplicate or cyclic tags fail with `rig_tag_search`. All rigging
fixture assertions now carry a fixed `acceptance_check` label.

Bulk weight-map writes verify each authored value within one native UInt16
weight bin (`1/65535`) plus Float32 projection epsilon. This allowance applies
only to the authored map values: exact observed prior values, normalized
inputs, joint identities, bind/rest state and geometry checks are retained.
The rigging receipt includes `weight_precision`, `weight_quantum` and
`max_weight_error`. Fresh-process reopen compares the actual published values
exactly. A status-4 weight failure now includes a fixed `native_stage` label
when available (for example, `weight_set_map` or `weight_map_readback`); no SDK
write is retried automatically.
