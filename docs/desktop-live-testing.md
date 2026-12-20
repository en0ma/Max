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
The expanded catalog below adds parameter and material operations. Saving,
deletion, simulation and graph edits remain outside this desktop mode. Batch edits are serialized and have individual Undo entries;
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

The expanded desktop catalog contains 36 canonical SDK signatures. It adds
visible object/material description discovery and typed property reads/writes,
standard material allocation/insertion, channel state, attached-tag traversal,
and texture-tag material assignment. Writable property kinds are Boolean,
Int32, real, vector/color and text. Link/container property writes, render
setting property receivers and generic tag property writes remain excluded.
Only `Mmaterial` and `Ttexture` can be allocated by the new material/tag paths.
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
