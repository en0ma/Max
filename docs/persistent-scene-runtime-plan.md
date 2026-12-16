# Persistent scene runtime and composable modelling

> Historical implementation record, retained for evidence. The C++-only migration supersedes any earlier launch instructions, workflow names, Python SDK paths and coverage claims below. Use the [current roadmap](cinema4d-agent-roadmap.md) and [native licensed integration](local-licensed-integration.md).


## Verified baseline

PR #10 is merged into main at `319029f38cc5e7c0c56f8ae5a78d9d71ca368219`. [Live run 49543593736](https://github.com/en0ma/Max/actions/runs/49543593736) verified Cinema 4D 2027.1.1, native C++ execution, headless worker-owner mailbox, authenticated cross-process RPC, MCP discovery and read/write, and creation of a 36-building editable city with save/reopen and artifact integrity checks. All 80 regression tests and four PR checks passed. License release remains unverified. Historical experiment notes below describe their original evidence scope; the current roadmap is defined in [Cinema 4D agent execution](cinema4d-agent-roadmap.md).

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

Dynamic capability search/description from the Application Genome; reviewed mesh and spline construction; generators, deformers and modelling operations; materials, lights, cameras and animation; visual preview and iterative agent feedback. Persistent headless service and production security need separate validation. Licensing behavior is not changed in this planning commit. A subsequent implementation must explicitly configure the branch-scoped live workflow without weakening its authorization restrictions.

## First implementation slice

Seven composable MCP tools: create null/cube/sphere, set/get local position, set/get cube dimensions, inspect object (type and parent), save/close. One authenticated connection, at most 32 requests and 64 objects; native owner-thread traversal resolves dense immutable IDs, and MCP wraps IDs in a random session namespace. The trusted Python harness retains the isolated document; only native C++ mutates geometry. No deletion, rotation, scale, arbitrary naming, dynamic parameters or batching yet. The first acceptance client composes four objects in 15 native calls, including native stale-ID and unsupported-parameter rejection, foreign-session and closed-session rejection; verifies independent reads and a reopened artifact. A failed or uncertain native response closes the session rather than replaying. Existing city, MCP and RPC gates remain. The exact licensed workflow branch guard moves to feature/persistent-scene-runtime; no licensing changes.

## Application Genome connection (lab only)

The initial seven hardcoded MCP adapters are now registered from `capability_registry/scene_catalog.py`, with canonical semantic operation IDs, effects, native symbol dependencies and one related typed getter signature ID. The manual live workflow runs the existing real SDK syntax inventory and builds the candidate catalog before licensing; the scene MCP server validates that manifest against the reviewed local contracts. It exposes catalog discovery and binds adapters by reviewed names/opcodes. Syntax name matches do not prove exact overloads, linkage, or runtime authorization. All catalog entries remain `runtime_enabled:false` for production; the explicitly authorized isolated lab session is a separate acceptance path. The existing Linker/Dispatcher are still not the production execution path; no fake verification or review IDs are introduced. The next slice must import exact compiled signatures, reviewed routes and live host/binary evidence into the linker and route invocation through the dispatcher. The automatic diagnostics workflow also supports optional manual dispatch; the licensed workflow remains manual only, with its exact branch/repository/actor guard and all previous gates. The initial fixture failed before broker authentication; this change adds stable module loading, explicit root parent sentinel and more granular client stages. The root cause is not yet independently confirmed.

## Scene tool boundary diagnostics

License-free run 49550272308 reached catalog discovery and failed at first create_object before any broker authentication. Add a direct adapter contract test, safe server-side stage markers and allowlisted SDK error categories in the subprocess report. No raw SDK errors, credentials or tokens are logged. This is diagnostic work; exact cause and live behavior remain unverified.

## Primitive kind validation repair

Run 49551022920 passed the direct create adapter but the real MCP client failed at scene_create with the validation error category, zero broker batches, and no server handler entry. FastMCP string pre-parsing can coerce JSON-looking strings for non-plain-string annotations (upstream python-sdk issue #3055). The first requested kind is the literal string `null`, not JSON null. Accept a plain string on the MCP input and enforce the exact reviewed null/cube/sphere allowlist explicitly before native dispatch; retain typed output. The real MCP fixture rejects unknown kinds and JSON null, then creates the null object. No production promotion, native or licensing changes. Regression verification pending.

## Permanent regression policy

`headless-startup-tests.yml` and `capability-registry.yml` run on every pull request (including draft PRs and updates, independent of changed paths or target branch), every push to main, and manual dispatch. The Windows job discovers all Cinema 4D `test_*.py` modules; the Ubuntu job compiles and runs every native `*_test.cpp` fixture and the SDK discovery, binding, capability registry, linker, dispatcher and IPC suites. All run without Maxon credentials or licensed host execution. The separate authorized manual live workflow retains all prior live acceptance gates. Repository branch protection should require the `diagnostics` and `registry-fixtures` checks; CI trigger changes do not themselves enforce merge protection.

The existing `local-cinema4d-build.yml` is also a permanent regression check on every PR and main push, plus manual dispatch. It uses the signed official Cinema 4D 2027.1.1 installer (matching the live baseline), the bundled SDK and the same standalone `-BuildOnly` script from PR #10. It must compile/link the actual native module and validate SDK/binary fingerprints, then inventory the real SDK and verify the reviewed scene catalog. No license operations, host launch or private SDK artifact publication. Require `preflight` alongside `diagnostics` and `registry-fixtures` in branch protection. The licensed acceptance workflow remains separate and manual. The new build and discovery gates are pending CI verification.

The legacy `existing-host.yml` and `direct-account.yml` workflows are manual-only. Their fixture tests already run in the cumulative automatic diagnostics suite; the optional licensed jobs must not appear as skipped PR checks. Their existing private-repository, actor, main-branch and authorization restrictions remain unchanged. Automatic PR regression consists of diagnostics, registry-fixtures and actual SDK build preflight. The separate main-branch SDK research lab is unchanged.

## Centralized regression test layout

All test modules and native C++ test programs/IPC fixture now live in `tests/`, separated into Cinema 4D, native and research/control-plane suites. The automatic Windows job discovers Cinema 4D tests; Linux runs the native fixtures, registry/IPC and every other Python test package. The real SDK build remains an independent regression job; live workflows remain manual. Prior SDK build 49554835695 compiled and linked successfully but failed reviewed SDK symbol discovery. This change reports the specific missing reviewed hints without weakening that gate.

## Real SDK discovery evidence correction

Run 49557108951 compiled and linked the actual module but reported missing InsertObject and LoadDocument hints. The syntax inventory may store bare function identifiers rather than complete declarators; the catalog now accepts either form only in function-declaration/definition records. SaveDocument and LoadDocument are called by the trusted Python host adapter, not by the native module, so they are separately recorded as host API dependencies requiring live save/reopen evidence, not falsely required or counted as discovered C++ symbols. The native symbol gate remains fail-closed, including InsertObject. Fixture tests cover both bare identifiers and missing native dependencies. Actual SDK and live verification are pending.

## Artifact-based SDK regression caching

The previous report-only cache workflow was malformed; run 49560271371 failed before execution. The preceding uncached build/discovery passed (49559533632). Cache the signed official downloadable installer by its URL and the actual OmniBridge xdl64 plugin plus its build fingerprint by exact native/build input hash, SDK SHA-256, and runner image revision/architecture. The installer is signature-checked on each use and the extracted SDK hash verified after installation. The compiled plugin is reused only after validating its actual SHA-256 against the cached report and exact inputs. Native source or toolchain changes force compilation. The real SDK discovery scan runs every PR, including on cache hits. Force rebuild manually while reusing the installer. Cache only these artifacts, not license or credential state; no cached binary is executed by licensed live acceptance. First cold and warm runs need CI verification. GitHub cache scope/eviction may require a cold build.

## Generic capability MCP and owner-thread routing

The seven existing reviewed scene adapters retain their named MCP aliases but now also provide `search_capabilities`, `describe_capability` and `invoke_capability` using the stable semantic IDs. Typed schemas come from the reviewed adapter annotations (not generated from arbitrary C++ signatures). The official MCP client composition exercises generic IDs and rejects unknown IDs/extra arguments; existing negative identity/type tests remain. The authenticated owner receives the fixed native wire, maps its opcode to the reviewed catalog identity, then submits and pumps the existing dispatcher using a separate acceptance-only linker. Lab routes are disabled/unverified for production and require an isolated scope; no fabricated runtime evidence. The host supplies SDK/host/plugin identity and the fixture uses explicitly fictional identity. All 15 requests must be routed for the composed acceptance to pass. Production route generation, batch support and actual live acceptance remain pending. The previous PR #11 SDK build and discovery passed; new code and README require fresh CI.

## Generic-only scene surface and binding slice

Remove all seven individually named scene MCP endpoints and the redundant list endpoint; their reviewed operations remain discoverable through search, describe, invoke and bounded batch. Schema compiler consumes catalog input/output wire types and strictly rejects extra fields, invalid identities and out-of-range values. The real MCP client regression composes the original four objects, batches five edits, rejects a whole invalid batch before execution, checks a stale-ID batch stops without executing the following read, and preserves the exact 15 native request sequence and save/reopen gate. Batch semantics are ordered stop-on-error, not atomic undo. The native position readback now calls an internal generated wrapper from the existing reviewed signature compiler; an exact generated-header regression prevents drift. This is one compiled signature, not an automatic exposure of all SDK declarations. Production review/promotion, broader bindings and live verification remain pending.

## Generated native signature expansion

The Genome catalog adds `get_world_position` using the canonical reviewed `BaseObject::GetAbsPos() const -> Vector` signature. The binding generator now enumerates the referenced reviewed signatures and emits the internal C++ wrappers and opcode dispatch rather than selecting a single hardcoded getter. The schema compiler derives the position output from the native vector wire type plus the reviewed bounded integer codec. The regression retains all 15 previous native calls and adds a parent translation and world-position readback (17 total). The MCP surface remains four generic tools. New SDK compilation, regression and live evidence are required; no production route is promoted.

## Generated transform family and vector wire contracts

The previous baseline f861274 passed all three PR checks, including 84 host/MCP tests, 67 registry/research tests and real SDK compilation/discovery. Add `set_rotation`, `get_rotation`, `set_scale`, `get_scale` to the Genome (12 capabilities, same four MCP endpoints). Generate exact `void BaseObject::SetRel*(const Vector&)` setters and reviewed const vector getters, with a shared catalog-driven codec. The native codec rejects non-finite, non-representable or out-of-range data before conversion; the owner also verifies the typed wire result, including requested mutation readback. Rotation is bounded ±1000 milliradians and scale 100–10000 thousandths. The composition fixture and authorized live acceptance now require all 21 native operations (17 previous plus four), and the independent scene save/reopen verifier checks rotation and scale. Additional native codec tests, strict schema/wire bounds, canonical setter identity, and uncertain response quarantine are included. The new compile and live evidence are pending. No licensing changes.

## Review fixes and leaf lifetime management

Review findings 4930731034 and 4930731042 are addressed by a fixture that uses real Tree-sitter inventory labels and a fail-fast required scene manifest preflight (including actual archive digest comparison when supplied). Missing, null, invalid or tampered manifests fail before account login or host launch. The generic-only MCP catalog gains `delete_leaf_object`: native Remove/Free on an isolated leaf, followed by hierarchy and count verification. Creation identities use monotonic request sequence rather than live object count; sparse traversal is checked for duplicate and future identities. The regression retains the original 21 native operations and adds six operations (create/delete/recreate/stale inspect/non-leaf rejection/delete), preserving four final saved objects and requiring all 27 dispatcher-routed calls. No identity recycling, no subtree deletion or transactional undo. Fresh compilation and authorized live verification are pending. Four MCP endpoints remain unchanged.

## Typed scalar parameter family

Add generic `set_scalar_parameter` and `get_scalar_parameter` Genome capabilities (same four MCP endpoints). Reviewed selectors map to actual `PRIM_SPHERE_RAD` (Float) and `PRIM_SPHERE_SUB` (Int32), with native type/object/bounds checks, exact readback and generated table drift test. The independent save/reopen checks both parameters. Regression tests include selector, range, wrong object type and corrupt readback rejection. All previous 27 requests remain, plus five parameter requests (32 total, exact session budget); invalid local schema/parameter arguments do not consume native requests. General dynamic parameter discovery, vector parameters beyond the existing cube dimensions, and production authorization remain future work. New CI and live validation pending.

## Editable geometry and additional object kinds

Add seven reviewed Genome capabilities for mesh and linear spline allocation, point and triangle reads/writes and topology counts, plus camera/light/extrude object types through the existing create capability. Meshes allocate 3–16 points and 1–(points−2) triangle faces; splines allocate 2–16 points. Initial topology is valid and editable; native type, index, count, and response verification apply before/after mutation. The existing fixed-size scene wire uses its first reserved word only for geometry indices; all other reserved values fail closed. The session request budget increases to 64; identities remain monotonic and bounded. The existing 32-call composition regression grows to 48 requests and nine saved objects, including native geometry, an editable spline under an extrude generator, camera and light. Actual geometry is independently checked after save/reopen; generator output evaluation, closed spline/caps, general mesh topology resizing, materials, animation, rendering, and transactional undo remain pending. No new MCP endpoint or licensed run. New fixture/SDK verification pending.

## Managed materials and parameter expansion

Add five Genome capabilities for standard material creation, normalized RGB color read/write, assignment via a texture tag and assignment readback. Material identities use a distinct `:m` namespace and monotonic sequence, with type/ownership checks and save/reopen verification. The generated scalar selector table now covers camera focal length, light intensity in thousandths and extrude offset as well as sphere parameters. Fractional native Float values are accepted only within a small rounding-error tolerance after scaling. Cumulative regression grows to 60 native requests, nine objects and one material; the prior 48 operations remain. Standard material support does not imply Redshift node graphs, texture/shader creation, material deletion, generator evaluation, animation, rendering or undo transactions. New SDK compilation and live validation pending.

SDK build 49571295291 found that ConstDescID is a compile-time template, so it cannot receive the generated runtime parameter selector. Use the dynamic DescID constructor and keep the actual SDK compile gate; a source regression guards against reintroducing the incorrect helper. Latest material fixture run passed 92 tests; native compile on the corrected commit remains pending.

## Native animation, bend and reversible edit transactions

Add a bend object and reviewed strength parameter; exact scalar sphere-radius keyframes via CTrack/CCurve/CKey at 24 fps; native undo controls for the reviewed transform and scalar/cube edit subset. Each changed object is added to the native undo group once. The owner snapshots independent transform/parameter state at begin and verifies it after rollback; non-reversible operations and save are rejected while active. Native sequence is bound to the document and nonce and rejects replay; session bound increases to 96. The cumulative 78-request, ten-object, one-material regression checks keyframe write/read/missing key, bend parameter, multi-object rollback, and commit readback. No production routes are enabled. Geometry/material/deformer evaluation and actual animation/render output still require native compilation and authorized live acceptance. Rendering and broad transaction support are separate milestones.

## Verified preview artifact

The generic render_preview capability selects a managed camera and bounded 64–256 pixel dimensions. The C++ command validates camera/type/bounds, then the owner calls the trusted Cinema 4D Python RenderDocument API, saves an isolated PNG, reopens it and requires nonuniform pixels. The runner independently verifies PNG chunk CRC, dimensions and hash against the fresh receipt and uploads the PNG alongside the composed scene. It returns dimensions via MCP, not inline image content. Regression extends to 80 native requests (camera placement and preview added) and includes PNG fingerprint/corruption tests. The bounded scene timeout is increased for rendering; actual rendering is unverified until authorized live acceptance. Full render settings, animated render output, broader deformers, all-resource transactions, and production runtime remain pending.

SDK preflight 49575032124 rejected both one-argument DescID constructors (C2665). Cinema 4D 2027 documents DescID::Create for runtime levels; use that factory for both scalar selectors and animation track IDs. The compile gate remains mandatory; source regression checks both sites, but fresh SDK verification is required.

## Inline MCP visual feedback and binding candidate discovery

The existing generic invocation and batch endpoints now return MCP ImageContent alongside their structured results, with no additional endpoint. Successful preview requests carry a length-prefixed PNG after the fixed response over authenticated localhost RPC. The owner checks the artifact against its render receipt before sending; both ends enforce a 1 MiB cap, dimensions and PNG chunk CRC. No caller-supplied filesystem path or image data is accepted. The MCP integration fixture supplies a synthetic PNG and verifies decoded inline content; it does not claim actual host rendering. The typed binding candidate matcher also accepts exact bare and qualified declaration labels from the inventory instead of requiring parentheses. Production route promotion and broader binding families remain incomplete. No native change in this commit; the previous DescID fix still requires the real SDK build.

## Resource transaction expansion

The previously passing 80-call scene regression now adds a 15-call mixed-resource undo regression, keeping 95 requests within the existing 96-request budget. The Genome transaction allowlist generates the native policy; new object/material insertion records NEWOBJ, leaf removal records DELETEOBJ before removal, and edits record CHANGE_NOCHILDREN once per resource. Overlapping delete-after-change/create is rejected in the same transaction. The independent owner snapshot covers object hierarchy, transforms, typed parameters, mesh/spline points, polygons, material colors/links and exact scalar keyframes; rollback restores expected maps and compares actual state. The official MCP client tests rolled-back temporary object/material IDs, restored original leaf, geometry and missing key; fixture additionally checks topology and material restoration. This is scoped to the existing reviewed resource types, not arbitrary Cinema 4D resources. Save/render remain outside transactions. Native compile and live proof are pending.

## Build-stage binding generation

`python -m binding_codegen.scene_headers` deterministically emits all three generated native headers and reports their hashes. The actual SDK build checks the staged template for drift, then regenerates the headers before compilation. The plugin cache key includes the scene catalog and canonical registry, preventing reuse of a stale plugin after contract changes. Tests exercise deterministic generation, absent destination, and rejection without overwriting a modified header. This is generation for the reviewed binding families, not unrestricted SDK signature exposure.

## Per-capability execution evidence

The owner records successful vs explicitly rejected native responses for each reviewed capability. A completed official MCP composition now requires at least one successful call per capability and exact cumulative request count. Execution observations include SDK/plugin/host identity and canonical contract digest; fixture evidence is explicitly marked and cannot satisfy the live runner. The independent runner matches the evidence against the installed SDK manifest and actual plugin hash before publishing the composed scene and preview. No automatic route enabling or production authorization. Added tampering and rejected-only coverage tests. Real authorized live verification is still pending.


## Iterative previews and batch transaction preflight

Allow repeated bounded preview calls within the existing 96-request scene budget. Each render uses a fresh staged PNG; verify the previous receipt and the newly rendered artifact before atomically replacing the latest preview. On render failure preserve the previous artifact and retain existing uncertain-state handling. The official MCP client composition now verifies 96 native requests, including two inline images at different resolutions, while the independent runner continues to verify and publish the final 128×96 PNG. Batches now simulate transaction transitions before dispatch, so an invalid commit, rollback, nested begin, or forbidden operation does not partially execute an otherwise schema-valid batch. Native semantic failures still stop execution without automatic rollback. Regression fixtures cover repeated artifact publication, failed-render preservation, transaction transitions and no native request consumption by an invalid transaction batch. New CI and authorized live verification remain pending; no production promotion or license changes.


## Canonical Genome signature bridge

Join the research registry to the semantic scene catalog by exact canonical signature IDs and explicit readback/setter relationships. The registry CLI emits a private graph retaining research evidence separately from reviewed contracts. Four existing generated vector getters expose canonical read identities through the generic MCP interface and route through the owner-thread linker as acceptance-only generated C++ operations. Semantic IDs remain supported, with identical bounded codecs and native opcodes. Unknown research IDs, mismatched signatures and write-readback aliasing fail closed. The cumulative 96-call MCP composition uses the canonical getter IDs; no new native operation or license policy change. General SDK-wide generation, runtime adapters for other signature families and production authorization remain pending.


## Single canonical identity and generated Int32 reads

Remove compatibility aliases for generated operations. Transform getters and setters use their exact canonical signature IDs. Replace the redundant combined geometry count with canonical PointObject::GetPointCount and PolygonObject::GetPolygonCount, and add BaseDocument::GetFps. The reviewed scalar family generates typed receiver dispatch and output bounds, rejects wrong receivers and validates native results independently using the trusted Python host. The scene request limit is generated from the catalog and the cumulative conformance suite grows to 98 calls. No production routes or license changes. Fresh native SDK and licensed evidence are pending.


## Complete floating-point and matrix result transport

Extend the native mailbox result with an optional bounded 96-byte numeric payload. Keep existing fixed response headers for ordinary operations; generated wide reads carry a count and a complete little-endian binary64 payload. Validate sequence, result length, finite values, bounds and independent Python host readback. Generate BaseObject global/local/relative matrix reads and BaseTime::Get from the reviewed value receiver (frame at 24 fps). No per-component opcodes or integer quantization. Expand the conformance suite to 102 native requests, allowing three-digit scoped object identities; no new MCP endpoints or production authorization. Real SDK and licensed verification remain required.


## Parameterized reads and borrowed resource references

Generate exact BaseContainer::GetInt32/GetFloat wrappers with reviewed parameter-selector arguments, typed storage guards and a fixed invalid fallback. Raw stored reads complement rather than replace dynamic parameter APIs. Generate exact const BaseObject pointer getters for GetUp/GetDown/GetNext and map only managed objects to scoped IDs. No pointer escapes the owner; absent or internal root returns empty. Numeric transport preserves full values and rejects nonintegral Int32 results; independent Python host checks compare raw data and hierarchy identity. The 108-call acceptance composition covers all 44 reviewed contracts, including absent sibling and wrong parameter-type preflight. No production routes or license changes. Actual SDK and licensed execution gates remain required.

The real SDK compile of 8559ace rejected the by-value GetMl signature. Corrected to the actual `const Matrix&` return and immediate numeric copy; added exact-signature regression. The 2027 SDK documentation also confirms const borrowed hierarchy returns. No raw pointer/reference escapes the generated wrapper.


## Dynamic parameter adapter

Route reviewed cube and scalar GetParameter/SetParameter operations through dynamic_parameter; resolve exact single-level DescID from the live bounded description on every call. Reject hidden, missing, ambiguous or wrong-type metadata and explicit edit denials before mutation. Discovery advertises reviewed scalar names and editable subset, with masks bounded by object kind; independent Python metadata traversal verifies the result. Existing scalar codecs and transaction policy are reused. No unrestricted SDK IDs, unknown getters or authorization from metadata. The cumulative fixture now has 110 requests and 45 reviewed contracts. SDK compilation and licensed execution remain pending.


## Reviewed composition engine

Compile bounded reusable recipes from existing native identities and typed input/output mappings. Publish inspect_transform and set_transform through the four generic MCP endpoints and the private Genome. Reject unknown or unsupported dependencies, collisions, incompatible field types and incomplete results. Expand all recipes and validate every native frame, predicted transaction transition and cleanup budget before execution. Require an active transaction for writes and stop without implicit rollback on rejection. The 118-request conformance suite exercises both recipes with no new native opcodes; native execution evidence stays per primitive. Reflected invocation remains gated on verified exact reflected member identities and ABI contracts.


## Managed resource lifetime and subtree deletion

Replace leaf-only deletion with delete_object(expected_count), preflight all descendants and undo conflicts, delete leaves child-first, and independently verify remaining scene and rollback. Add unassigned material deletion with native reference checks and conservative transaction overlap rejection. The 137-request fixture covers stale descendants, subtree rollback, conflicting undo records, material rollback and assigned-material rejection. Existing resource identities remain stable; no new compatibility aliases. General owned-resource compiler and arbitrary document ownership remain pending.


## Integrated Genome, binding, dynamic and composition contracts

Derive reviewed value bindings from the catalog rather than maintaining a duplicate signature list. Genome v2 includes explicit reviewed parameter nodes, signature and composition dependency edges, and resource policies. Dynamic discovery covers cube dimensions alongside the six scalar fields. Compile typed forward edges for deterministic allocation results, preflight sequence-adjusted frames in batch, and exercise create_positioned_object. Add expected-material detach with rollback and fix the stale leaf-deletion regression test. The 147-request suite covers all 47 native primitives and three compositions. Native and licensed live verification remain separate; arbitrary SDK-wide generation, unreviewed parameter access and general ownership/undo are not claimed.


## SDK lexical semantics and broader automatic candidates

Extract scoped declarations, inheritance, alias targets, method spelling and ownership hypotheses across the SDK index. Preserve source provenance and unresolved types; never infer safe lifetime from naming alone. Build a private semantic graph with lexical edges and retain the reviewed runtime graph separately. Extend automatic candidate compilation to const Vector/Matrix reference returns and Matrix arguments. Compiler proof and runtime semantics remain separate. This is not a complete preprocessed C++ semantic model.


## Full reviewed description path matching and Boolean codec

Generate bounded complete description paths from the parameter catalog and compare every level against live metadata; reject wrong depth, type, creator and ambiguous matches. Add strict JSON Boolean invocation for the reviewed cube fillet parameter (SDK 2027 PRIM_CUBE_DOFILLET), including discovery, independent host verification and rollback. Native path matcher tests cover nested paths; no unrestricted dynamic mutation is authorized. The cumulative fixture increases to 154 calls.


## Typed DAG composition execution

Replace sequence-only recipes with reviewed typed dependency graphs. Topologically order and flatten nested recipes; reject cycles, unknown dependencies, invalid types and conditionally unavailable outputs. Select Boolean input-controlled branches at preflight; pass actual verified native results to consumers, validating dependent frames immediately before invocation. Static arguments and full selected budget are prevalidated; writes remain inside active transactions. Add nested cube and copy-position recipes and exercise both branch choices in the 165-request fixture. No arbitrary user-authored execution plans or result-dependent branches are enabled.


## Ordered overlapping resource undo

Replace the one-bit-per-resource rejection rule with an explicit lifetime event journal. Record one initial CHANGE or NEWOBJ plus a subsequent DELETEOBJ where applicable. Permit material deletion after detaching all managed references. Extend acceptance to edit/delete subtree, create/delete object and material, and detach/delete material followed by undo. Independent host state must match the original snapshot. 173 native requests in the cumulative fixture; real SDK and licensed undo evidence are separate gates.


## SDK-wide compile-candidate discovery and evidence pipeline

Remove the ten-class discovery limit for public const method candidates in Cinema framework headers; retain core-class prioritization and bounded compile trials. Add unsigned integer codecs, lexical return/parameter type relationships and exact-match edges to the canonical signature graph. Generate the private Genome in SDK discovery/build workflows, publishing only aggregate counts unless the repository is private. Consolidate the README's current-state descriptions. Compilation remains distinct from semantic review, runtime ABI and licensed acceptance.

## Verified result-dependent conditions

Boolean guards may depend on earlier verified results. Compile guard edges, reject unavailable conditional producers, reserve the worst-case native request budget, and skip guarded operations only on an exact false Boolean. The clear_fillet_if_enabled recipe exercises both paths in the 181-call fixture. Writes still require an active transaction.

## Generated owned resource factory contracts

Generate typed allocator wrappers and detached RAII guards from explicit reviewed lifetime contracts for primitive, mesh, spline, material and texture tag creation. The compiler checks concrete return and owner conversions. Scope ownership to detached allocations, release exactly at insertion, and preserve existing native undo/readback verification. Portable fixtures exercise destruction, move and ownership transfer. Runtime ownership is not inferred from arbitrary SDK method names.

## Compiler-resolved semantic evidence

Preserve Clang AST receiver/base declarations, public access, function types and desugared parameter types after successful selected-class translation-unit parsing. Hash the private artifact and join exact signature matches to the Genome without granting execution. Keep parsing evidence distinct from wrapper compile/link evidence. If Clang cannot parse the SDK, explicitly retain unavailable compiler semantics; MSVC signature checks remain independent.

## General mutation signature candidate generation

Extend the existing parameterized compiler to discover direct public mutable void Set* methods with supported value/const-reference argument codecs; emit exact mutable member-pointer wrappers for compile-only trials. Alternate reader and mutation trial budgets and retain canonical non-const signature identities in the registry. Mutations remain non-executable until reviewed effect/undo/readback contracts and live evidence are provided.

## Reviewed real nested description conformance

Use the 2027 SDK Description::CheckDescID completion API for the reviewed cube dimension vector's implicit XYZ subchannels. Validate complete level IDs, parent creator and value type, compare each component to whole-vector readback, and independently read nested Python DescIDs for cube get/set. No new opcodes or arbitrary parameter IDs. Existing conformance requests cover the native path on the next authorized licensed run.

## Managed multi-session lifecycle and checkpoint resumption

Replace the singleton native state with per-document owner-thread session slots, retaining retired nonces. Separate the identity budget from the conformance count. Add trusted local session lifecycle APIs, verified managed checkpoint publication, fresh nonce resumption and independent state verification. Network multiplexing, arbitrary foreign document import and licensed multi-document acceptance remain separate gates.

## General reviewed adapters and production approval

Add owner-thread command contracts with independently verified postconditions; compile a typed static scalar reflection adapter that rejects unknown/ambiguous ABI metadata. Add a trusted embedding production authorization gate binding signed time-limited reviews to installed route identities, contract hashes and licensed evidence. Preserve linker context/permission checks and dispatcher quarantine. Concrete reflected SDK member reviews, production transport and actual signed approvals require separate live evidence.

## Session integration and licensed conformance

Bind the same MCP schemas to a trusted selected owner-thread session, expose remapped scoped IDs in session descriptions, and exercise interleaved documents, independent undo, checkpoint/reload and monotonic allocation in the authorized live workflow. Fixture coverage verifies resumed dispatch and independent sequences. Production approval signatures cover exact permission and context requirements. The socket harness remains a single acceptance connection; no multi-client public service is enabled.

## Multi-client loopback transport and concrete registered command

Use a bounded loopback broker with one-use session-scoped credentials, separate worker sockets, owner-thread pumping, per-session native sequence validation and no automatic retry on disconnect. Use the real registered OmniBridge Native Probe command through the general command adapter and independently verify its receipt. Fixture tests cover simultaneous sessions and credential replay rejection. Licensed host acceptance remains separate.

## Trusted external C4D inspection and editable adoption

Add bounded local external-file inspection and explicit import of the reviewed static primitive subset into a new managed session. Preflight hierarchy, types, tracks, tags, numeric representation and resource budget before assigning managed identities; preserve source hash and original names and independently verify world transforms. Reject unsupported editable imports rather than silently drop resources. Add fixture tests and a real external-file conformance scenario. The source file is never overwritten; untrusted plugin-loaded files are not sandboxed.

## Concrete reflection invocation contract

Register Function::IsPure() const as the first reviewed reflected metadata capability. Match enclosing SDK interface ID, simple name, kind, exact return type and zero explicit arguments; pass only a borrowed SDK Function receiver and compare to direct SDK readback. Add native dispatch, MCP schema, fixture wire tests and 182-call licensed conformance coverage. No arbitrary reflection IDs or caller pointers are accepted.

## Licensed multi-client transport conformance

Run two actual authenticated socket clients against separate managed documents, with owner-thread pumping, independent native allocation/readback/save, checkpoint publication and retirement. Replayed connection credentials must be rejected. The same conformance function is exercised by fixture CI. Reject network grants while a transaction is active.

## Document-preserving external editor

Add a separate owner-thread external document editor instead of forcing arbitrary scenes into the native synthetic-root/ordinal-name contract. Preserve the loaded document, names, FPS, unknown nodes, materials and tracks. Use scoped identities, reviewed typed transforms/geometry/material/parameter edits, whole-file rollback snapshots and independent save/reopen readback. No arbitrary code or dynamic SDK method invocation. Owner-thread SDK execution is mandatory and does not require desktop interaction. Native production promotion remains evidence-gated.

## External existing animation key editing

Allow exact existing reviewed floating-point animation keys to be read and changed at the document's original FPS, preserving the track and its interpolation. Verify scalar type, resolved DescID, value-track category, exact frame and readback. Add licensed mixed-document conformance for a quad mesh, assigned material and animated sphere at 30 fps, with rollback and verified separate-copy save. Full animation creation, track restructuring and unreviewed plugin editing remain separate capabilities.

## Stable external hierarchy identities

Use stable session object IDs and explicit SDK identity remapping after topology changes, preserving the ordinal mapping in rollback snapshots. Support static branch reparenting, static tagless leaf cloning and explicit leaf deletion. Reject cycles and animated branch movement; verify world transform and membership. Retain monotonic IDs across rollback and independently restore the pre-transaction topology. Arbitrary plugin links remain outside verified deletion semantics.

## External geometry, animation and render settings expansion

Add bounded mesh replacement and resize (reject tags and existing n-gons), native n-gon grouping inspection, existing UVW corner read/write, classic shader tree inspection, active render size read/write and reviewed scalar track/key upsert with explicit interpolation. All writes retain snapshot rollback and save/reopen readback. Full n-gon modeling, graph edits and vector animation remain distinct reviewed capability families.

## External shader, node, plugin and asset adapters

Inspect classic shader hierarchies and known node spaces, assign existing bitmap shaders to locally provisioned immutable assets, and edit numeric defaults only on reviewed node paths/ports under SDK graph transactions. Enumerate plugin description metadata without arbitrary getters. Use the SDK no-dialog asset inventory and separate project packaging with file hashes, source integrity and reopened resolution checks. Node topology changes, arbitrary plugin-specific ownership and full package isolation remain separate verification tasks.

## Vector-channel animation and structural regression

Resolve exact reviewed relative-position XYZ component paths using SDK description completion, with value-track creation and interpolation through the shared key adapter. Add fixture coverage for cycle rejection, reparenting, clone/delete, stale handles, monotonic allocation after rollback, mesh resizing and render settings rollback.

## External modeling and expanded licensed conformance

Add deterministic quad splitting on the reviewed tagless non-n-gon mesh subset, with whole-mesh readback. Expand the real-host mixed-document scenario with hierarchy edits, triangulation, UVW updates, scalar key insertion, render size edits and rollback. Bound asset-package artifact hashing. Keep unsupported modeling and node graph topology changes outside the verified scope.

## Reviewed subtree and resource policies, UV remap and transform curves

Add trusted reference-policy hooks for subtree clone/delete, SDK alias translation, explicit reviewed plugin object allocation and stable IDs. Add UVW-only triangulation remap, synchronized transform XYZ keys and reviewed manual spline tangent offsets. Reject missing reference policy and unsupported tags; preserve snapshot recovery. Tests cover subtree clone/delete and restored identities.

## External graph topology, n-gon modeling, isolated packaging and frame rendering

Add installed graph recipes with exact pre/post node/edge inventories and SDK graph transactions, native untriangulate with n-gon count verification, strict resolved asset containment and bounded standard-render frame sequences using a disposable clone. Review renderer, range and multipass settings separately from actual multipass artifact output. No arbitrary graph templates or external destinations are accepted from the caller. Add fixture isolation tests and preserve licensed conformance gates.

## Stronger rollback observations and bounded multipass artifacts

Fingerprint supported value-track keys/tangents, UVW data, n-gon grouping and render options at save/reopen and rollback. Add multipass image-layer PNG export from a disposable document clone with configured reviewed render engine and no automatic disk outputs. Require an existing compatible Redshift video post. Expand the real-host fixture with UV remapping and synchronized rotation/scale keys. Full HDR/AOV fidelity and unreviewed renderer plugins remain outside the verified domain.

## Asset and ownership conformance

Add a real-host generated texture/bitmap-shader package test with independent source and copied-texture hashes and strict resolved path containment. Record original graph topology for rollback and reject direct polygon edits on n-gon topology. Exercise reviewed factory allocation and unknown-factory rejection in fixtures. Preserve the distinction between code, fixture, compilation and licensed evidence.

## Current roadmap direction

The sole planned host is Cinema 4D. The project no longer schedules additional hosts or desktop automation. Future implementation and acceptance priorities are defined in [Cinema 4D agent execution](cinema4d-agent-roadmap.md). Historical verification statements are not retroactively upgraded.
