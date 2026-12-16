# Native functional parity: one headless execution architecture

## Architectural decision

Max is an alternative programmatic consumer of Cinema 4D's existing native functionality. The user-facing feature inventory is the target; the documented public native SDK is the execution boundary. Use the same native operations the application uses wherever a supported route exists, without the GUI itself. Keep the dedicated native owner, one Application Genome and the four generic MCP tools. Do not introduce an interactive desktop runtime, synthetic mouse/keyboard events, screenshots for navigation, arbitrary Python SDK execution, private ABI access, private keys/properties/messages or undocumented payloads. Do not recreate native creative algorithms.

A capability identifies an existing public native operation or registered command, not an agent-specific creative workflow. Distinguish operation identity from its execution strategy and required context. A documented public numeric command or plugin ID is not a private key; a discovered identifier alone is not proof of a supported invocation contract.

## Native execution strategies

| Strategy | Discovery | Execution boundary |
| --- | --- | --- |
| Runtime reflection | Public Maxon reflection packages, containers, functions and exact registered type identities | Invoke only when the public interface, receiver, argument/return types, lifetime and execution context are established |
| Generated native calls | Exact SDK declarations, compiler and link evidence | C++ generated typed adapters for non-reflected interfaces |
| Registered commands | Classic public plugin/command APIs and modern Maxon CommandClasses registries | Documented command context, availability and supported headless invocation; no arbitrary UI replay |
| Structured messages | Public node/tool description and message contracts | Explicitly typed documented payload, live receiver and independent postcondition |
| Registered resources/properties | Public plugin factories, descriptions, graph/node and asset registries | Native allocation, ownership, membership and typed value codecs |
| Evaluation/rendering | Public document, modeling, solver, cache and render APIs | Native owner-thread and worker lifecycle, documented dependencies and output verification |

These are execution strategies beneath the existing MCP interface, not six additional tools. Runtime reflection is an experiment until inventory and native execution are demonstrated; the generated compiler remains necessary for non-reflected public surfaces.

## Functional coverage and evidence

Maintain a user-facing feature inventory based on official product documentation and installed public registries. Link each feature to one or more canonical operation identities and a reproducible native scenario. Do not create a handcrafted wrapper per feature. Record documentation, SDK/host/plugin versions, required context and entitlements, execution strategy, candidate/compiled/linked/runtime-observed status and independent output evidence. Mark unresolved public routes, UI-required operations, absent plugins and undocumented/private-only paths separately. Do not count any of these as implemented. Measure functional coverage through reproducible headless outcomes, not a percentage inferred from header counts.

The next experimental milestone is bounded public runtime reflection and registered command inventory in the existing C++ worker, followed by exact typed invocation and independently observed native command scenarios. Preserve explicit review/evidence admission and licensing controls. Full GUI-feature coverage is an objective, not a guarantee that every feature exposes a public headless entry point.

## Enumerate surfaces

1. All SDK headers and exact compiler-resolved declarations: Classic Cinema API, Maxon interfaces, templates, enums, free functions and callbacks.
2. Runtime reflection and registered plugins, descriptions, assets, graph node spaces and commands: installed products and versions matter.
3. Contextual public operations: modeling and UV commands, typed messages, render settings and render execution. Use the explicit document/modeling APIs on the dedicated owner thread. Maxon's [command manual](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_command.html) cautions that UI CallCommand is intended for user interaction, not arbitrary asynchronous/headless command replay.
4. APIs outside the published SDK, UI-only features, licensing/entitlement requirements and unavailable renderer plugins: record as unavailable rather than bypassing them.

## Evidence and prioritization

Run `python -m binding_codegen.coverage --archive sdk.zip --out private-coverage` and optionally supply repeatable `--objects` and `--links` files from the matching SDK. The private ledger separates unique generated candidates, compile attempts, link exports by binary, and unmatched syntax observations by structural gap. These are not an exhaustive list of public functions, nor a percentage of GUI coverage. Do not ship raw SDK inventories publicly. For the next compiler pass, work through missing type/argument families rather than creative tool names. Compile deterministic candidate windows, preserve exact identity and inspect exports. A link does not authorize an invocation.

## Runtime milestones

| Layer | Required work and exit evidence |
| --- | --- |
| Unified owner | Same managed sequence for contextual and generated calls, then a shared external document owner with typed root/resource resolvers. Mixed calls, stale IDs and checkpoint guards tested. |
| Binding and bulk | Compiler-resolved enums, references, arrays, callbacks, output values, Maxon Result/Block and namespaced interfaces; bounded transport and large geometry read/write verified against live SDK buffers. |
| Command/message | Public SendModelingCommand and typed document-owned payloads with command-specific documented context, result ownership and independent structural verification. Never arbitrary UI CallCommand in the worker. |
| Value and graph | Shared typed registry for GeData and Maxon Data including colors, vectors, URLs, assets, gradients and other supported custom types; graph connections and readback across reopen. |
| Animation | Arbitrary reviewed animatable DescIDs, curves and key payloads, tangents, interpolation, live and reopened verification. |
| Assets/render | Locally staged or installed assets, dependency manifests, native RenderData and RenderDocument, bounded artifacts and diagnostics. |
| Simulation | Document-owned evaluated resources, typed solver inputs/outputs, bounded timeline and reproducible cache/playback evidence. |
| Continuous acceptance | Actual SDK build and separately authorized licensed creative scenarios; compare exact scene invariants and rendered artifacts. |

All agent actions remain search_capabilities, describe_capability, invoke_capability and invoke_batch. No per-creative-workflow wrapper or automatic elevation from discovery. A complete coverage ledger ultimately also needs runtime plugin/command availability and licensed invocation receipts; neither can be inferred from syntax.

Bulk transport increment: typed flat binary64 and signed Int32 buffers now traverse the existing correlated OB03 mailbox with an explicit element and aggregate frame bound. This does not by itself expose any new geometry function; attach reviewed shape/count and SDK buffer ownership adapters next.

Unified owner increment: generated read bindings now operate in both managed and external copy modes through a shared typed receiver adapter. Existing external canonical routes take precedence and conflicting reviews are rejected at compile-policy generation. External generated writes, nested resource families and arbitrary SDK buffers still require their own shared lifetime and persistence policies.

Counted geometry reader increment: compiler-generated const pointer result bindings can now copy bounded slices of known Vector/CPolygon element types through the shared bulk wire. The review selects the documented native count relation; no method-name allowlist or pointer on the wire. Independent licensed geometry fixtures and write/resize adapters remain outstanding.

Command inventory and execution increment: the coverage ledger records `MCOMMAND_`, `MDATA_`, `MSG_` and `IDM_` lexical observations, not resolved values or runtime availability. The shared checked command adapter is used by the existing typed cache message; a mutation cannot return success without independent observation. `SendModelingCommand` data/context/result ownership adapters and reviewed modeling policies remain to be integrated. Real SDK CI now produces the aggregate coverage summary (raw SDK-derived inventories remain private).

First runtime inventory increment: the native CLI can opt into bounded public classic command discovery, aggregate Maxon reflection and modern command registry counts, and an exact public reflected `IsPure` invocation probe. The existing search/describe tools can return observed classic commands distinctly from executable canonical signatures. Unclassified runtime reflection names and modern command keys are withheld until matched to documented public interfaces. No arbitrary command execution or GUI fallback is introduced. Next: public declaration/registry identity joins, reviewed reflected dispatch, and typed command context and observation.

Modern command discovery joins exact installed registry IDs with generated SDK declaration hypotheses (`MAXON_DECLARATION` in `CommandClasses`). Ambiguous declarations, private paths and unmatched runtime IDs are excluded. The result is searchable observation only, not a permission or proof of a documented headless context. Manual licensed acceptance records aggregate runtime inventory evidence.

### Modeling: use the native operation rather than GUI replay

`SendModelingCommand` is a documented public entry point into built-in modeling operations and `ToolData::DoCommand`. The first external native route supplies a document-owned polygon operand, a component selection, an explicit typed BaseContainer and SDK-resolved public command ID. The declarative command policies select initial in-place operations and independent postconditions. This is a single canonical SDK route, not separate creative capabilities. Next extend the same contract to edge/point selection, N-gon topology and tag preservation, result-object ownership for make-editable/current-state-to-object/join, and documented interactive tool command parameters for bevel, extrude and other advanced tools. See Maxon's [ModelingCommandData](https://developers.maxon.net/docs/cpp/2027_0_0/structcinema_1_1_modeling_command_data.html), [ToolData](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_tool_data.html) and [modeling command options](https://developers.maxon.net/docs/cpp/2027_0_0/group___m_d_a_t_a.html).

The public Extrude tool is a concrete example of the modeling-command route: its SDK-published tool ID and typed `MDATA_EXTRUDE_*` settings can be supplied to the same native `SendModelingCommand` operation without mouse dragging. The first policy uses selected polygons and disables N-gon creation and unbounded subdivision. A licensed extrusion/triangulation/subdivision chain is staged for testing. The next resource work remains edge selection, full N-gon and tag data observation, and commands returning new objects.

Component selection increment: use public writable point/polygon selection and Neighbor/SetSelectedEdges rather than raw edge flags. The same SendModelingCommand route handles native inset, component deletion and selection inversion; inversion verifies the native complement and returns current component indices. This provides a reusable selection context for additional native modeling tools. Selection persistence and commands creating output objects remain distinct work.

Bulk geometry authoring now has two public native entry points: counted polygon allocation and resize with complete point/polygon payloads. Both use existing OB03 buffers and native writable arrays; allocation returns the existing detached lease for explicit insertion. Resize rejects existing component data it cannot preserve and journals native geometry for independent reopen. The initial buffer limits are not SDK limits; larger streaming/chunked mutation and commands returning new native objects are still pending.

First result-ownership policy: Make Editable runs on a clone of a self-contained public cube in a temporary document because the native command may consume its input. The SDK-produced detached polygon is adopted by the existing owned-object lease, then explicitly inserted or freed. Native geometry and documented UVW corner/Phong values are compared at transfer and save/reopen. General generator dependencies, multiple results, result hierarchies and complete tag payload preservation remain open. This is native reuse, not manual primitive tessellation.

Topology observation now includes the public GetPolygonTranslationMap / GetNgonEdgesCompact data and component selections, Phong breaks and UV pins. SDK-owned result arrays are copied and released. This is a prerequisite for reviewed N-gon modeling and tagged mesh mutation, not an assertion that all tag or N-gon operations are supported. Native conversion can preserve an observed N-gon result.

Native external mesh readers now expose the documented point/face count, read-only geometry arrays and polygon translation map via bounded offset/count projections. These are canonical operations, not creative wrappers. The agent can plan a sequence using observed topology instead of relying on stale component IDs; the licensed fixture also checks fresh-process geometry slices. These readers do not yet add chunked topology writes or arbitrary tagged modeling.

Position-only chunked geometry writes use the existing public writable point array with offset and typed values. They can preserve existing observed N-gon topology and supported UVW/Phong tags, with exact before/after topology and tag checks and complete geometry readback. Unknown tags and topology-changing edits are not admitted by this policy. The licensed scenario edits a converted cube's point and compares it after reopen.

Native modeling policy increment: modern Bevel, point Weld-to-center and Edge Cut reuse SendModelingCommand with SDK-resolved public option symbols. Explicit symbolic cycle values are validated on the host and converted using compiled SDK constants in the worker. Unsupported variants (including arbitrary spline profiles, private parameters and topology-changing edits on tagged meshes) remain outside admission. Build/link evidence is distinct from the licensed tool outcomes.

Current State to Object reuses native cache evaluation and the existing detached-result ownership path. The temporary source clone is restricted to documented self-contained primitives or a static polygon/SDS single-child family; arbitrary linked generator/deformer graphs are not admitted. See [public BaseObject cache documentation](https://developers.maxon.net/docs/cpp/2027_0_0/classcinema_1_1_base_object.html) and [Current State to Object settings](https://developers.maxon.net/docs/cpp/2027_0_0/group___m_d_a_t_a___c_u_r_r_e_n_t_s_t_a_t_e_t_o_o_b_j_e_c_t.html). Unambiguously detached native roots are owned before checking expected result shape; multiple results are still rejected rather than silently discarded or transferred.

Native Join uses the documented parent-of-operands command context (see [MCOMMAND](https://developers.maxon.net/docs/cpp/2026_1_0/group___m_c_o_m_m_a_n_d.html)). A scratch clone of a null with static tagless polygon children is passed to the existing result-command adapter. Counts and detached ownership are verified; original scene members are unchanged. Tagged joins, arbitrary hierarchies and multiple output roots are not admitted.

Modeling setting discovery now has an offline evidence stage using the SDK description header and matching description resource when present. It observes public parameter symbols and basic declared types, and relates them to current command policies without treating a header enum as execution permission. The next stage is compiled public description loading and native parameter/context verification. See [Maxon Description Resource](https://developers.maxon.net/docs/cpp/2026_0_0/page_description_resource.html).

Registered modeling metadata now has a native read route through public Description::LoadDescription and BrowseInit/GetNext. The projection only reports already-reviewed setting symbols and type/visibility/editability/cycle agreement; no arbitrary IDs or undocumented payloads. Commands without registered descriptions return unavailable, and dynamic tool settings and context still need independent verification. See [Description API](https://developers.maxon.net/docs/cpp/2027_0_0/group__group__descriptionlibrary.html).

Native Split uses the documented MDATA_SPLIT_KEEPPOLYGONS option and the existing scratch-document and detached polygon lease. The public selection adapter supplies the operand faces; exact selected-face corner-coordinate comparison independently checks the native result, without reconstructing the mesh. See [MCOMMAND](https://developers.maxon.net/docs/cpp/2027_0_0/group___m_c_o_m_m_a_n_d.html). General multi-result and tagged topology changes remain open.

Bounded Boolean evaluation reuses the public Oboole/Obooleangenerator objects and Current State to Object, not a feature-specific geometry implementation. The native result ownership adapter accepts null/polygon output hierarchies, groups independent detached roots under a native null, observes the actual returned hierarchy and verifies transfer. Public resource references: https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_oboole.html and https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_obooleangenerator.html. This covers only closed static two-operand sources and observed output types; other tags, linked dependencies and empty results remain unsupported.

A licensed Boolean acceptance scenario is staged: configure a two-cube legacy Boole through public descriptions, evaluate using the generic command, verify source ownership, insert the returned hierarchy, and compare all observed polygon leaves after reopening. This tests native execution and persistence, not complete Boolean mathematical equivalence or modern Boolean variants.

First topology-changing tagged policy: all-face native triangulation on static clean UVW/Phong meshes. Public UVWTag corner data are checked against an independent oriented triangle-to-source-face map; the SDK alone generates geometry. Both legal diagonals are supported, duplicate or ambiguous source faces are rejected, and pin/hidden/selection/Phong-break remapping is not yet admitted. Journaled tag observations must also match after reopen. See [UVWTag manual](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_uvwtag.html).

Closed native evaluation sources now use a recursive bounded hierarchy policy rather than one special case per generator. Supported public static families include primitive/polygon geometry with Bend, Bulge, Shear, Taper and Twist children, null groups, SDS and two-operand Boolean subtrees. All are passed to the same Current State to Object command. This is not a general link graph clone; arbitrary references, animation, solver dependencies and unobserved data remain excluded. See https://developers.maxon.net/docs/cpp/2027_0_0/group___object_types.html.

Closed-deformer acceptance increment: the staged native modeling scenario uses the existing managed `bend.strength_mrad` SDK-resolved property to seed a nonzero Bend on a static triangle mesh, invokes the existing external Current State to Object route, rejects unchanged point sets even when reordered, preserves the original authored hierarchy and reads back the native result after fresh-process reopen. The independent result observer rejects malformed slices and over-budget aggregate geometry. No new feature route, Python SDK execution or solver equivalence claim is introduced; licensed execution remains pending.

Triangulation observation now covers selected tagless faces using the shared native oriented-face verifier. Unselected quads are independently matched without changing winding; existing triangles and selected quad diagonals are checked rather than trusting only aggregate triangle counts. Ambiguous source attribution fails closed. This does not add a new operation or broaden tagged mutation admission.

The staged licensed selected-triangulation scenario exercises two adjacent quads and checks the unchanged neighbor plus either legal selected-face diagonal via independent native reads and fresh-process reopen. No additional modeling tool or algorithm is installed.

Native N-gon creation and selection increment: the existing SendModelingCommand route admits MCOMMAND_UNTRIANGULATE with explicit public MDATA angle/N-gon settings on static tagless triangle meshes. The narrow first policy requires unchanged point/face buffers, actual native merged groups and independently edge-connected group membership. Canonical `ngon` selection IDs now project through the current native polygon map for selection inversion, returning group IDs. The existing growth policies also admit Phong-only static triangle/quad meshes with no hidden components or explicit Phong breaks, comparing exact tag identity, names and settings before/after; UVW/normal/weight remapping is still excluded. No new creative MCP routes. Real SDK and licensed verification remain required. See https://developers.maxon.net/docs/cpp/2027_0_0/group___m_d_a_t_a___u_n_t_r_i_a_n_g_u_l_a_t_e.html.
