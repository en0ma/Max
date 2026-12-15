# Persistent scene runtime and composable modelling

## Verified baseline

PR #10 is merged into main at `319029f38cc5e7c0c56f8ae5a78d9d71ca368219`. [Live run 49543593736](https://github.com/en0ma/Max/actions/runs/49543593736) verified Cinema 4D 2027.1.1, native C++ execution, headless worker-owner mailbox, authenticated cross-process RPC, MCP discovery and read/write, and creation of a 36-building editable city with save/reopen and artifact integrity checks. All 80 regression tests and four PR checks passed. Automatic GUI event delivery and license release remain unverified.

## Goal

Max provides reviewed, composable native operations; the agent decides what to create. Retain generate_city as a regression demonstration, not a production creative API.

## First implementation slice

- Managed isolated document lifecycle across multiple requests within one authorized host session.
- Opaque session-scoped object IDs with ownership, stale-handle and cross-session validation. No raw pointers exposed.
- Reviewed primitive creation, hierarchy inspection, independent position/rotation/scale and typed parameter access. Explicit object type allowlist and bounds; no arbitrary SDK invocation.
- Ordered bounded batches with per-operation outcomes and defined failure/undo semantics; no automatic replay after uncertain mutation.
- Save to an authorized artifact destination and reopen to verify independently. No arbitrary paths or artist-document edits in this initial slice.

## Acceptance

Use a real SDK MCP client to compose a scene from multiple individual primitive operations across one session, without calling generate_city. Verify identity continuity, hierarchy, transforms and parameters, invalid/stale/cross-session ID rejection, bounded requests, native owner-thread execution, clean session shutdown, and the saved/reopened editable artifact. Preserve prior regression and live gates. Test protocol, lifecycle and negative paths without licensing before authorized live evaluation.

## Subsequent work

Dynamic capability search/description from the Application Genome; reviewed mesh and spline construction; generators, deformers and modelling operations; materials, lights, cameras and animation; visual preview and iterative agent feedback. Persistent GUI service and production security need separate validation. Licensing behavior is not changed in this planning commit. A subsequent implementation must explicitly configure the branch-scoped live workflow without weakening its authorization restrictions.

## First implementation slice

Seven composable MCP tools: create null/cube/sphere, set/get local position, set/get cube dimensions, inspect object (type and parent), save/close. One authenticated connection, at most 32 requests and 64 objects; native owner-thread traversal resolves dense immutable IDs, and MCP wraps IDs in a random session namespace. The trusted Python harness retains the isolated document; only native C++ mutates geometry. No deletion, rotation, scale, arbitrary naming, dynamic parameters or batching yet. The first acceptance client composes four objects in 15 native calls, including native stale-ID and unsupported-parameter rejection, foreign-session and closed-session rejection; verifies independent reads and a reopened artifact. A failed or uncertain native response closes the session rather than replaying. Existing city, MCP and RPC gates remain. The exact licensed workflow branch guard moves to feature/persistent-scene-runtime; no licensing changes.
