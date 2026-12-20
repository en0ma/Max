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
documentation updates. The [desktop smoke now has a successful report and inspected native receipts](desktop-live-acceptance.md).
Viewport painting, Undo and lifetime interactions still need their own live verification.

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

The initial desktop catalog admits 21 native signatures: hierarchy and material
traversal, names and types, FPS, local/absolute position, local rotation and scale,
global matrix, and detached object allocation/insertion/free. Allocation accepts
only `Onull`, `Ocube`, `Osphere`, `Ocamera` and `Olight`; insert or free a detached
allocation before another edit. Rotation uses radians; scale uses plain factors.
Other external APIs, saving, deletion, simulation and graph edits are not exposed
in this desktop mode. Batch edits are serialized and have individual Undo entries;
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
