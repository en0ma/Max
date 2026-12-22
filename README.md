# OmniBridge

**Native Cinema 4D execution infrastructure for AI agents**

Discover native SDK signatures. Generate typed bindings. Execute reviewed SDK methods directly inside Cinema 4D.

> Research preview. Cinema 4D is the sole target host. No private binary interfaces, license circumvention, or production authorization are provided. Historical SDK and host evidence is retained in Git history; a new native-only runtime requires its own evidence.

## Architecture

The C++ plugin is the sole Cinema 4D SDK execution engine. Ordinary external Python is used for MCP, protocol validation, SDK research, binding generation and tests. No Cinema 4D Python SDK execution or fallback is installed.

```mermaid
flowchart TD
    SDK[Official C++ SDK] --> D[Discovery and binding compiler]
    D --> G[Application Genome]
    A[AI agent] --> M[Four generic MCP tools]
    G --> M
    M --> L[Linker and dispatcher]
    L --> T[Bounded local native transport]
    T --> P[C++ plugin on Cinema 4D owner thread]
    P --> SDK
```

The offline research plane can discover more signatures than can currently be executed. Discovery, object compilation, linking, reviewed semantics and licensed execution are distinct evidence levels. The registry is not authorization.

- [Discovery](research_sdk/), [parameter synthesis](parameter_synthesis/), [binding generation](binding_codegen/): inspect the official SDK archive, generate exact typed C++ wrappers and dispatch tables, and retain independently scoped compile/link evidence.
- [Application Genome](capability_registry/): canonical signature IDs, schemas, dependency/ownership metadata and review evidence; no additional manually authored creative tools.
- [MCP](host/cinema4d/scene_mcp.py): search_capabilities, describe_capability, invoke_capability, invoke_batch. The same four tools are used for the managed C++ runtime.
- [Native worker](native/cinema4d/module_template/source/omni_native_worker.h): dedicated Commandline.exe plugin entry point owns an isolated document on the main thread; only bounded correlated frames and artifacts cross into the external process.
- [Native dispatcher](native/cinema4d/module_template/source/omni_persistent_scene.h): typed OB01/OB02/OB03 calls, scoped resource identities, context checks, ownership transfers, undo and readback.
- [Native artifacts](native/cinema4d/module_template/source/omni_native_artifacts.h): bounded managed state observations, rollback checks, native save/reopen and PNG preview rendering.
- [External transport](host/cinema4d/native_mcp.py): ordinary Python starts the dedicated licensed host, verifies response correlation and artifact bytes, and serves the existing MCP interface. No scene objects or raw pointers cross into the client.
- [Desktop attach](docs/desktop-live-testing.md): an explicit Live Session panel binds the visible document to the same four tools through a private typed mailbox. Native main-thread edits have Undo entries. This Windows subset has offline transport/MCP coverage; licensed viewport and Undo verification remain pending. The 92-signature subset includes 60 reviewed modeling command policies, spline/attribute access, numeric key edits, joint/PSR/IK and Skin authoring, discrete frame previews and native clone-save/load checks. Use the matching build for `bell-smoke`, `modeling-smoke`, `animation-smoke`, `conversion-smoke`, `rigging-smoke`, `skin-smoke`, `skin-preview` or `timeline-smoke`. Conversions preserve their sources. Preview is a separate evaluated phase: only reads and further seeks remain until reconnecting.

## Current scope

The existing managed catalog covers reviewed primitive creation, mesh/spline editing, transforms, scalar/vector/Boolean parameters, standard materials, keyframes, subtree and material deletion, native undo, and save/preview contracts. The new native-only path must pass real SDK compilation and cumulative licensed acceptance; fixture success is not live evidence.

The previous Cinema 4D Python SDK execution path is retired. Current native implementations support staged external `.c4d` copies, managed checkpoints and bounded jobs, typed material-node graph edits, geometry/modeling operations and selected evaluation/cache policies. Each path retains explicit ownership and evidence requirements. Leases expire at mutation boundaries. See the [current scope and remaining contracts](docs/native-capability-todo.md); no catalog count establishes complete Cinema 4D parity.

| Current surface | Reviewed scope | Evidence limits |
| --- | --- | --- |
| Managed scene | 50 contracts | Historical 182-request licensed baseline |
| External native copy | 202 catalog entries, including 37 conditional material-graph entries | Bounded authored weight/field/render-resource passes; most expanded scenarios still need licensed results |
| Selected desktop | 94 canonical signatures, 60 modeling policies, PSR/IK and Skin authoring, discrete PSR/IK and Skin preview | Original 12-call licensed smoke; newer suites and manual viewport/Undo remain pending |

The desktop rig increment adds `Ojoint`, Constraint/IK tags, guarded settings and
target actions with tag Undo. [Desktop Skin authoring](docs/desktop-live-testing.md#desktop-skin-authoring)
includes binding, joint membership, staged weight maps and rest matrices.
Set `normalize=true` on every page to proportionally normalize each weighted
point. Indexed influence pages cross-check the dense maps in the desktop smoke
test. Evaluated cache reads accept `{"transforms": 240}` with a node offset
to inspect local matrices and parent ordinals at the sampled frame.

The [render-resource scenario](docs/windows-live-testing.md) now creates Blend,
material normal, material UV and motion-vector passes. It reopens the scene to
edit diffuse and shadow on the existing Blend pass, then saves and reopens again.
The two new Blend signatures change the external catalog digest. Finish older
external jobs with their original build and catalog, or start a fresh job from
a verified authored copy.

`skin-preview` samples evaluated deformation on a separate test scene. Frame
preview accepts paused integral frames 0–240 for reviewed object/tag families,
runs native passes and blocks authored edits/save until a fresh session. It
adds no continuous play/stop control. See [desktop testing](docs/desktop-live-testing.md#desktop-psrik-and-timeline-preview-batch).

## Build and run

Build using the official matching SDK and Visual Studio C++ toolchain:

```powershell
./scripts/build-and-test-cinema4d.ps1 -Cinema4D "C:\Program Files\Maxon Cinema 4D 2027" -SdkArchive "C:\sdk.zip" -BuildOnly
```

Build-only requires no license activation. A trusted operator can use the script with `-ConfirmAuthorizedHost` instead of `-BuildOnly` to generate the SDK catalog and run the native managed acceptance fixture on an already licensed dedicated host.

With a matching compiled plugin, SDK archive and reviewed scene catalog, configure the MCP stdio command:

```text
python -m host.cinema4d.native_mcp --commandline "C:\...\Commandline.exe" --module "C:\...\plugin" --catalog "C:\...\scene-catalog.json" --archive "C:\...\sdk.zip" --workspace "C:\...\private-workspace" --confirm-authorized-host
```

Use an exclusive OS-protected local workspace. No account login, activation, arbitrary remote file paths or public network service is provided. Add `--acceptance` to run the existing managed MCP conformance instead of serving stdio. The worker saves verified artifacts within the dedicated session directory. The external client does not make SDK calls.

## Evidence and roadmap

Run the credential-free registry, C++ fixture, compiler and transport tests through CI. The actual SDK build is independent of licensed runtime acceptance. [PR #10](https://github.com/en0ma/Max/pull/10) established historical native host evidence using the previous harness; it is not proof of the new transport.

See [the current native-only roadmap](docs/cinema4d-agent-roadmap.md) and [architecture diagrams](docs/architecture/README.md) (historical diagrams may show the retired host path).

The target is **headless functional parity with user-accessible Cinema 4D features wherever their implementation is reachable through documented public native APIs**. Cinema 4D's graphical interface and Max's native plugin are alternative consumers of existing application functionality; Max does not implement creative algorithms, replay GUI events, or depend on a desktop interaction fallback. Discover native methods, reflection, registered commands, public properties, resources and typed messages through a shared Application Genome, then invoke them through the same four generic MCP tools. A UI feature without a verified public headless route remains a documented coverage gap, not permission to access private interfaces. See [native functional parity](docs/public-sdk-parity.md).

### Native managed checkpoint resume

A successful native save publishes an independently observed bounded state snapshot alongside the .c4d artifact and an immutable manifest bound to the SDK archive, native plugin hash, host version, catalog digest, logical scene namespace and consumed sequence. A trusted local operator may pass `--resume <checkpoint-directory>` to start a new native process, stage verified bytes in its private workspace and independently compare the loaded scene against the snapshot before admitting further calls. The transport nonce changes, but durable managed resource IDs and sequence remain continuous. This is managed-document resume only, not arbitrary external document import or licensed acceptance evidence.

A local durable job controller, `python -m host.cinema4d.native_jobs`, runs bounded stages of canonical capability IDs using the same four-tool implementation and publishes one native checkpoint per stage. The plan is immutable, results can reference earlier call keys, and cursor advancement requires a verified checkpoint. A crash leaves an explicit uncertain marker; an operator can abandon that isolated attempt and resume from the previous checkpoint, never automatically replay a live mutation. This is external orchestration, not a second SDK execution engine or a new MCP tool. Use `--help` for create/status/advance/recover arguments.

If the controller exits during publication, `recover` preserves partial stage
files under `abandoned-*`. Only a published stage record with a verified
checkpoint advances the cursor. The [interruption tests](tests/cinema4d/test_job_interruptions.py)
exercise six process exits using synthetic scene bytes.

The shared OB03 typed ABI now distinguishes Boolean, opaque resource references, bounded ASCII SDK identifiers/paths, contextual null and void results in addition to the numeric and compound value codecs. A generic C++ typed lease table and exact static factory binding enforce owner/document scope, non-recycled lease IDs, reviewed adoption and independent membership verification. These are shared infrastructure; adding a codec does not automatically admit arbitrary graph, solver or factory signatures.

The opt-in `native_mcp --contextual` acceptance surface adds canonical `BaseDocument::GetTime`, `SetTime`, `ExecutePasses`, `BaseObject::GetCache`, `GetDeformCache`, and `C4DAtom::GetType` through the existing four MCP tools. Cache leases are process-scoped, typed, and invalidated before edits or evaluation. Authored timeline time is covered by the managed checkpoint observer; evaluation invalidates checkpoint admission because solver state has not been independently verified. This is not complete simulation support or graph execution.

The contextual factory pair invokes native `BaseObject::Alloc(Int32)` and `BaseDocument::InsertObject(...)` separately. Allocation returns an owner-held detached lease; insertion resolves both resources before invalidating leases, transfers ownership exactly once, and independently checks membership before returning a durable resource identity as a transfer receipt (the actual SDK return is void). The supported type IDs are intentionally limited to independently observed managed object families. Other mutations free untransferred allocations; this is not unrestricted plugin factory admission.

### External native document copy (acceptance)

`native_mcp --input <trusted-local.c4d>` stages a bounded input copy and opens it in a dedicated C++ document owner. It exposes the same four MCP tools with canonical hierarchy, material, name, transform and timeline signatures. It does not rename objects to assign IDs or require a synthetic root. IDs are scoped to this process, not persistent external document IDs. `external.document.save_copy.v1` writes `external-result.c4d` in the private workspace, reopens it and compares names, types, hierarchy, local transforms, FPS and time. The original is never overwritten. This observer is not full scene/plugin/asset equivalence; external assets may require separate path staging. Only bounded ASCII names are currently transported; Unicode names are preserved in the document but not editable through this codec. External jobs and reviewed topology edits now use native ownership, observation and checkpoint policies; arbitrary plugin topology/remaps remain excluded.

External node materials now expose native graph and node reference leases, view-root and child traversal, node IDs/kinds, port-list selection and Float64 input-port default read/write. The owner resolves each node against the material's current graph, rejects non-input/non-Float64 defaults, commits edits using the SDK graph transaction, re-reads the value, expires leases on mutations and journals edited node paths for verification in the reopened external copy. Subsequent native increments below add reviewed typed defaults, topology and connection edits. Arbitrary data types, asset resolution and material/solver output verification remain separate gaps.

The external graph owner also supports native connectability checks, default output-to-input value-wire connection creation, and value-wire mode readback. Connections require two live same-material/same-graph port leases, an unoccupied target, a successful SDK graph transaction and post-commit wire readback. Edited endpoint paths and full observed wire modes are verified in the reopened copy; graph lease IDs expire after mutation. The initial connection policy did not replace existing wires. The current native surface also admits guarded exact-wire disconnection, preserving unrelated connections; see the current parity guide for its scope.

The managed contextual factory family additionally supports reviewed polygon mesh and linear spline allocations with bounded initialized geometry, standard material allocation, and native material insertion. Detached resource types are resolved separately, cleanup occurs on invalidation, and object/material insertion verifies ownership and stable scene IDs. The semantic bounds remain deliberately limited to the managed checkpoint observer; arbitrary plugin constructors are not admitted.

External evaluation exposes native document FPS, sequential `SetTime` / `ExecutePasses` (starting at frame 0 and advancing at most to frame 240), and absolute object position readback. After evaluation, authored edits and ordinary save are rejected independently by the owner. Native `BaseDocument::Polygonize(false)` can instead produce a separately owned static C4D copy. Its polygon point coordinates and indices, hierarchy, names, transforms and time are independently compared after reopening; the artifact is not a solver cache or resumable simulation checkpoint. A subsequent reviewed rigid-body cache action supports internal bake/clear and separately observed cache-bearing playback copies. External cache paths and arbitrary solver messages remain excluded.

**SDK availability:** Maxon's public 2027 C++ SDK documentation lists `asset.framework` (singular), `graph.framework` and `nodes.framework`. The earlier configuration failure requested the misspelled `assets.framework`; it did not prove that the installed SDK lacks graph APIs. The build now inventories the actual framework directories and selects native Nodes API compilation using the correct names. The startup receipt gates graph discovery; compilation and licensed acceptance still need verification. See the [official API overview](https://developers.maxon.net/docs/cpp/2027_0_0/manual_api_overview.html).

Native graph construction candidates now expose the documented `NodeMaterial::CreateEmptyGraph`, `NodesGraphModelInterface::GetSupportedAssets` and `GraphModelInterface::AddChild` signatures (see [2027 GraphModelInterface](https://developers.maxon.net/docs/cpp/2027_0_0/classmaxon_1_1_graph_model_interface.html)). The asset-list callback is projected to a bounded index and returns the actual SDK asset ID. Creation requires a supported asset, explicit child ID and default native argument dictionary. Transaction commit verifies the resulting path and asset identity/version; all previous graph leases expire, with only a fresh return lease issued. Reopen verification covers newly created graph spaces and nodes as well as edited ports and wires. Native compilation/runtime evidence is pending; fixture tests are not licensed graph acceptance.

External property editing now has generic native `C4DAtom::GetDescription`, `GetParameter` and `SetParameter` candidates (no per-object property wrappers). The agent discovers visible primitive parameter rows and passes exact complete description paths, with tagged Boolean, Int32, Float, Vector/color or bounded text GeData values. The native owner checks current metadata, enabling state and type, re-resolves the path after mutation and journals the actual edited values for reopen verification. Unsupported custom data, hidden parameters and unobserved solver state are not admitted. Later native increments add scoped links and guarded containers. This verifies edited fields, not every side effect of arbitrary plugin code. Current SDK compilation and bounded licensed evidence are recorded separately in the [scope checklist](docs/native-capability-todo.md).

External authored-copy jobs use the same local `native_jobs` controller: create with `--input <trusted.c4d>` and a plan containing canonical external signature IDs. The document receiver can be expressed as `{"$document":true}`; rediscover element and graph handles each stage. Each stage writes an independently checked external copy and a hash-bound manifest; subsequent stages load only that verified artifact and confirm the matching SDK/binary/host identity. No automatic retry of uncertain stages, no source overwrite, and no cross-process live resource identity claim. Evaluation and polygonized export are excluded from authored resumable jobs. Verification remains limited to the external observer and edited fields.

The shared typed ABI additionally carries explicit signed 64-bit integers and bounded arrays of up to 16 opaque resource IDs. Arrays do not authorize their members: native owners must independently resolve every entry in the correct document, receiver family and mutation epoch. The existing frame budget still applies.

Native structural graph candidates add `GraphNodeFunctions::Remove` and `NodesGraphModelInterface::MoveToGroup` over a typed resource selection array. The initial policy handles direct children of the graph view root, checks absence of removed paths and grouped child membership, remaps created-node journals and invalidates leases. Grouping/deletion must precede port/wire edits on that graph until general path and connection journal remapping is implemented. The asset header is included explicitly to resolve the SDK build's incomplete AssetDescription type.

External native structural admission now enumerates registered object/material plugin types with `FilterPluginList` and invokes their common `Alloc`, `InsertObject`, `InsertMaterial`, `Remove` and `Free` signatures. Unlike the managed checkpoint catalog, it does not maintain a hardcoded list of primitive plugin IDs. Native ownership remains detached until verified insertion or explicit free. Existing attached identities are monotonic and stable when traversal order changes; removed IDs are never reused, and reopened scopes align the observed hierarchy before checking journaled properties. The first structural policy permits subtree detach and reinsertion, but does not remove journaled edited resources or claim arbitrary plugin side-effect equivalence. It does not cover every SDK factory class.


External parameter values also support Int64 (decimal string), Matrix (offset then three basis vectors), and exact rational BaseTime. Native plugin discovery returns registered plugin IDs, not their category IDs. The external timeline setter preserves exact frame fractions. Borrowed tags now have distinct mutation-expiring handles and direct GetFirstTag/GetNext traversal plus read-only description/parameter access. A native C4DAtom::Message admission accepts only the current visible enabled Cache Object/Clear Object Cache description button on a rigid-body tag configured for internal storage, with bounded timeline. Native cache-mode readback is checked; external file dialogs, scene-wide commands and authored checkpoint publication after cache mutation are not admitted. The current internal rigid-body path compares bounded cached-object playback after reopen; arbitrary solver-state serialization and licensed dynamics results remain separate.

Rigid-body cache admission uses the public cinema.framework `description/trigidbody.h` and its RIGIDBODY_PBD_* parameters, not the separate Cache object's ocache description. The prior header was not in the installed SDK. The rigid-body description documents cache mode and object cache calculate/clear buttons, but no cache-location selector; this path does not invoke file-based export or scene-wide cache operations. Cache-mode readback is not solver persistence evidence. See the [2027 rigid-body resource](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_trigidbody.html).

Manual hosted license acceptance is restored under `live-direct-native.yml`: owner-authorized dispatch, original Actions secrets, signed official Cinema 4D and Maxon App installers, matching C++ SDK build before login, vendor MX1 entitlement handling, native Commandline execution and cleanup. No Cinema 4D Python SDK dependency. See [licensed integration](docs/local-licensed-integration.md#manual-hosted-native-licensing). No licensed run has been claimed for this restored route.

The native registered factory family now additionally admits BaseTag::Alloc/Free and BaseObject::InsertTag. The tag factory owns a detached tag until transfer or free; insertion resolves an optional live predecessor and verifies exact object membership and order. Tags are borrowed after insertion and their leases expire at mutation boundaries. Authored document observation now includes ordered tag types/names. This extends factory coverage to installed tag plugins; shader/track/custom-data factory ownership and licensed acceptance remain separate work.

The shared GeData codec now includes document-scoped BaseList2D links and null links. It resolves target identities in the current native scope, performs native SetBaseList2D/GetLink conversion, and journals logical target IDs rather than SDK pointers. Reopen verification resolves those IDs in the aligned reopened document; deleting a journaled target is rejected until its link is updated. Nested borrowed targets and custom link containers are not yet admitted.

Native graph grouping now selects same-parent nodes at nested editable depths using the SDK CreateView with the exact absolute parent path. Nested Remove retires journal entries in the deleted subtree; grouping remaps descendant paths for defaults, created/removed nodes and internal wire journals and updates existing group membership. Journaled wires crossing the grouping boundary are rejected before mutation until the owner can independently trace the generated interface-port routes. All old leases expire. See the [NodesGraphModelInterface](https://developers.maxon.net/docs/cpp/2027_0_0/classmaxon_1_1nodes_1_1_nodes_graph_model_interface.html) documentation. Compile and live acceptance of this extension remain pending.

Cache-bearing persistence candidate: the existing native SaveDocument route writes a distinct `external-cached.c4d` only after a verified object-level rigid-body bake and before sequential evaluation. It checks the stored tag identity/cache mode and authored observation on reopen, then compares affected cached objects' global transforms at every frame in alternating-end order in the live and independently reopened documents. Clear-only state cannot publish a cached artifact. No ordinary external job checkpoint is emitted. This verifies observed playback only when native acceptance passes; it is not proof of arbitrary solver-memory serialization or that static poses imply nonempty solver bytes.

The manual licensed acceptance now also opens the freshly generated managed scene as an external copy, invokes the existing native cube and tag factory signatures, verifies ownership transfer, saves, then opens the artifact in a fresh Commandline process and checks the object type, transform and attached tag count. Managed and external proof fields are separate. The overall workflow requires both; this is not yet licensed nested-graph or rigid-body cache acceptance.

The external native owner now shares a typed borrowed-list adapter between shader and animation-track families: registered BaseShader allocation/release, InsertShader, CTrack allocation against a discovered animatable DescID, InsertTrackSorted, list traversal and track description readback. Detached values transfer only after native membership/order checks; borrowed leases expire on all relevant mutations. The authored observer compares top-level shader types/names and ordered track DescIDs on reopen. This initial extension covers lists attached directly to objects/materials, not nested shader subtrees, curve/key edits, or all shader-link assignments. See the official [BaseShader](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_baseshader.html) and [CTrack](https://developers.maxon.net/docs/cpp/2027_0_0/page_manual_ctrack.html) APIs.

### Shared direct binding expansion

The generated dispatch table derives receiver alternatives from object-compiled SDK signatures rather than restricting discovery to a fixed receiver-class list. The existing owner-resolver types are retained for empty manifests; additional types remain candidates until a trusted owner policy can resolve their context and lifetime. Shared ABI adapters support strict Boolean arguments/results, exact signed Int64 native values and copied Float32 results without feature-specific catalog entries. Int64 remains a native binding candidate pending exact host review/schema support; the managed owner admits only its existing scoped receiver and guard families. The native worker accepts installed, explicitly reviewed discovery readers at the transport boundary, with the existing owner checks still required. Discovery mutations remain blocked at that boundary until independent native persistence verification is available. No new MCP tools, manually registered external methods or production authorization are introduced. Native-only CLI installation of general discovery reviews and fresh licensed conformance remain outstanding.

### Native-only generated discovery installation and persistence

For a matching locally reviewed SDK build, the managed native CLI accepts `--discovery-object-evidence`, `--discovery-link-evidence` and `--discovery-reviews` together. The last file is the existing binary/host-bound review manifest. The host reconstructs the compiled policy from the exact object/link receipts, validates the SDK/binary identity and checks the native worker's compiled policy marker before exposing any selected signatures through the same four MCP tools. The C++ owner resolves resource membership and contextual guards. Nonstructural reviewed setter/getter pairs now record bounded logical object IDs and typed desired values in a native journal; live, save/reopen and checkpoint-resume verification use the generated getter independently of the setter receipt. A missing object, changed receiver context or mismatched value prevents publication. This does not establish arbitrary side-effect equivalence or enable unreviewed signatures. External input and contextual installation remain separate modes. Native-only licensed conformance with a nonempty compiled review manifest remains required.

The binding compiler also discovers const methods returning single declared SDK class pointers, preserving exact const qualification and typed scalar arguments. It generates owner-local borrowed-result adapters, never a pointer-valued export or wire result. A resolver must independently prove result membership and issue a scoped lease; compile/link evidence remains a hypothesis. The common native lease table now owns move-only detached resources as well as borrowed values, permits guarded one-time extraction before mutation invalidation, and releases untransferred allocations. Managed contextual object/material factories use that table; save rejects outstanding detached ownership. This does not yet install arbitrary borrowed-result routes without a reviewed lifetime resolver.

Reviewed copied-value reads now support a generic bounded-values guard (exact argument kinds and per-component bounds, no inferred contextual safety). Signed Int64 arguments/results are represented as exact decimal strings through host review/schema/transport, never rounded through double. The existing GeData text codec accepts bounded validated UTF-8 separately from ASCII SDK identifiers and paths, checks exact SDK conversion before writing, and retains the native save/reopen comparison. Other custom data containers and nested resource link policies still require shared ownership/codec work.

Generated copied-value readers accept SDK `Float32` and `const Float32&` arguments
over the existing OB03 real codec. Host preflight and native dispatch require an
exact finite binary32 value within reviewed bounds. For example, 0.125 is exact
and 0.1 would round. This extension grants no new runtime permissions. SDK
coverage reports distinguish deferred compilation from attempted compilation.

### Generated native acceptance increment

The credential-free SDK workflow now compiles and links a nonempty, explicitly reviewed generated getter/setter pair in its disposable build. The manual licensed native workflow stages the same reviewed plugin, verifies its exports and binary hash before login, and invokes the generated signatures through the existing four MCP tools. A fresh managed cube provides a bounded nonstructural frozen-position mutation; the test reads back the value, saves, resumes the verified checkpoint in a fresh native process, and mutates and saves again. These test-only signatures are not handwritten catalog entries or production approvals. License authorization, trial and commercial seat controls are unchanged. Real SDK and licensed evidence must succeed independently; no result is claimed solely from this wiring.

### Hierarchical native lifetime and structural observation

Borrowed list results now use a reusable owner-relative membership path with ancestor identity checks, bounded traversal and monotonic leases. Nested shader navigation uses the native BaseShader::GetDown and detached GeListNode::InsertUnder signatures; insertion verifies the immediate ordered child list and document membership before returning a fresh lease. Reacquire borrowed identities after allocation or mutation. Authored save/reopen independently observes nested shader topology, frozen transforms and bounded polygon coordinates/indices as well as existing checks. This is not a proof of arbitrary shader plugin internals, hidden shader ownership, animation data or arbitrary custom data.

The generic GetParameter/SetParameter path now supports bounded InExcludeData as ordered scoped object identities, signed flags and list metadata. Native writes preserve existing entry containers: flag updates retain order/membership, and an empty list can be populated. Other membership edits are denied rather than dropping opaque data. The journal stores logical identities, verifies the same typed value on reopen, and protects edited link targets against structural deletion. No additional feature-level capability is introduced.

Generated borrowed-result dispatch can now be installed using the same binary-bound native review manifest for managed object receiver/result families. It resolves returned pointers against a freshly walked document tree and exposes only a current logical managed ID (or null), never a cache pointer or detached allocation. Other resource families remain compile/link candidates until a corresponding lifetime resolver exists. No additional external method catalog entries are introduced by this increment.

The same read-only curve observer is shared by managed and external persistence checks. It observes scalar animation key times, values, interpolation and tangent data, track loop/evaluation settings and curve presence without allocating a curve. Key budgets are bounded; nonnumeric nonempty tracks fail closed instead of being silently compared only by description ID. Existing artifacts and tests are not proof of arbitrary animation-plugin payload equivalence.

For flagged link lists without opaque entry containers, the common parameter codec now permits removal and reordering by scoped IDs, preserving list metadata and checking that entry containers remain empty before/after mutation and reopen. Existing lists containing unknown entry data can only retain membership/order. The managed curve snapshot encodes exact time components in small integer limbs so numeric comparison tolerance cannot hide one-tick differences.

Generated managed discovery now includes material and BaseList2D receiver/result families alongside objects. The resolver uses the disjoint stable object/material identity space, validates current membership and only assigns exact compiled receiver alternatives. Detached, shader, tag and graph resources still require their own scoped lifetime resolver; they are not implicitly admitted as managed nodes.

A shared native GeData observation codec now snapshots bounded typed data keys and nested BaseContainer values, with exact integer/float tokens, UTF-8 bytes, rational times and scoped links. CTrack data keys use GetGeData rather than numeric tangent access. Flagged link-list edits preserve and independently compare supported nested entry metadata, rejecting unknown custom payloads before mutation. Opaque custom SDK types are still not interpreted by guessing their memory layout. Managed authored track admission remains bounded by its original scene contract.

The nested value observer has a standalone native regression fixture covering exact wide integers, text changes, nested link references, unresolved links, unsupported types, recursion and entry limits. Custom link-list writes now capture the complete desired typed snapshot before SetParameter and retain nested referenced IDs for deletion guards, rather than comparing a potentially changed desired value only after the SDK callback.

### Public SDK parity work

See [public SDK parity](docs/public-sdk-parity.md) for the coverage and execution strategy. The offline coverage ledger joins syntax observations and exact candidate/object/link evidence without presenting an unsupported percentage of Cinema 4D functionality. Managed contextual and generated discovery sessions can now be installed together with one native owner and sequence; external input remains a separate scope. Canonical collisions with existing contextual routes are rejected at owner policy generation.

OB03 now supports explicit bounded binary64 and signed Int32 bulk buffers (up to 4096 scalar elements, 64 KiB aggregate request cap). The original nonbulk argument budget is retained. The C++ mailbox and worker and external Python transport validate lengths, kinds, finite floats and receipt correlation; no addresses cross the wire. These are transport building blocks, not permission to access arbitrary SDK buffers. Larger geometry authoring still requires generated counted-buffer adapters and independent structural verification.

Generated reviewed readers may now be installed alongside the external authored-copy surface, with the same compiled owner marker, canonical dispatch and one native document sequence. Managed and external reads share a receiver adapter but use their respective live membership checks. External point/polygon casts are checked via SDK IsInstanceOf. External generated mutation reviews are explicitly rejected until their independent authored persistence contract is integrated. The existing managed-resource result bounds remain in effect.

The counted-buffer signature family now generates native copied slices for const Vector/CPolygon pointer results on point/polygon receivers. Offset and count are explicit result projections, not extra C++ arguments. A binary-bound review must attest the live point/polygon count relation; native bounds and typed bulk receipts are checked independently. These candidates can run in either document scope when compiled and reviewed. They do not admit arbitrary pointers, geometry mutation or unreviewed count assumptions.

The SDK coverage ledger also inventories command, message and modeling parameter identifier observations, with source locations retained privately. Actual SDK CI produces only the aggregate coverage summary as an artifact. The existing native cache description message now uses a reusable checked invocation adapter with explicit preflight, lease invalidation, native execution and independent postcondition observation. This is not generic modeling-command admission or permission to call arbitrary UI command IDs.

### Public runtime inventory increment

Start the existing native CLI with `--runtime-inventory` to collect a nonce/version-correlated bounded registry inventory before the owner accepts requests. It records public classic command names/help, aggregate reflection member kinds, the result of the existing exact public reflection `IsPure` probe, and aggregate modern CommandClasses registration counts when command.framework is present. Unclassified reflection IDs and modern command keys are not exported. Use `search_capabilities(query, include_observed=True)` to find up to 50 matching non-invocable classic command observations; `describe_capability` reports their missing execution gate. They cannot be passed to invocation or batch dispatch. Discovery is not headless availability or production authorization. The new native inventory requires real SDK and licensed runtime verification.

Modern command observations now join the installed public CommandClasses registry against a conservative generated inventory of explicit SDK-published declarations. Only matching declared IDs are returned; other registry keys remain aggregate counts. Raw SDK inventories stay local to the build. The existing manual licensed workflow opts into runtime inventory and retains aggregate evidence; no licensed execution is initiated by this change.

### Native modeling command execution

Use the existing four MCP tools on an external document copy. Search for `SendModelingCommand` or a public SDK symbol such as `MDATA_BEVEL_MITERING_PATCH`. Describe the returned capability to see supported modes, typed settings, enum choices and defaults. Its arguments are `[symbol, mode, selection, settings]`. The native owner validates the request, runs Cinema 4D on its owner thread, observes the result and blocks publication if an edit cannot be verified.

The registry contains 60 command policies, with 68 implemented reference cases. These routes are **acceptance-only**. The official SDK build checks compilation and linking. The manual licensed workflow separately checks behavior in Cinema 4D, including save and fresh-process reopen.

### Advanced mesh modeling

- Create and resize polygon meshes with complete buffers. The host automatically splits large inputs into validated frames. See [mesh transfer and budgets](docs/public-sdk-parity.md#mesh-transfer-and-budgets).
- Use signed extrusions, bevel profiles, subdivision patterns, cuts, mirror, welding, Bridge and N-gon operations. Read [command settings and verification](docs/public-sdk-parity.md#command-settings-and-verification) and [component selection examples](docs/public-sdk-parity.md#component-selection-and-face-editing).
- Project, unwrap, relax, pack and read UVs on supported meshes. See [surface attributes and UVs](docs/public-sdk-parity.md#surface-attributes-and-uvs).
- Combine static objects or evaluate native generators, including Boolean, symmetry and remesh. See [procedural sources and result ownership](docs/public-sdk-parity.md#procedural-sources-and-result-ownership).

[Remaining limits and test coverage](docs/public-sdk-parity.md#modeling-evidence-and-limits) describe where the adapter rejects uncertain results and which checks require a license.
