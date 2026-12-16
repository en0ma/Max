# Cinema 4D agent execution roadmap

## Mission and scope

OmniBridge should allow an AI agent to build, modify, evaluate, render and hand off complex Cinema 4D projects as native editable documents. Cinema 4D is the sole planned application. Use official SDKs, documented commands and description APIs inside the owner thread. Desktop interaction is not an execution requirement. Do not treat pixel-only output, a flat mesh export, a demo script, or a successful wrapper compile as proof of a completed editable workflow.

The initial live baseline is PR #10's 36-building city on Cinema 4D 2027.1.1. PR #11 adds a managed runtime, an external document editor, five strategy families, 50 native primitives, five compositions and 56 external operations. These are overlapping acceptance-only catalogs, not a count of distinct Cinema 4D features or production-enabled operations. The preceding revision 38dd3c9 passed the registry, headless and local SDK build workflows; licensed verification of the cumulative expanded path is pending.

## Architecture required for complex agent work

```text
Agent: intent → decomposition → capability discovery → plan
                  ↑                                   ↓
       observations + previews               typed DAG / batches
                  ↑                                   ↓
           verified results ← session owner ← policy + dispatcher
                                  ↓
                 generated C++ / dynamic parameter / reflection
                    / registered command / composition
                                  ↓
                   Cinema 4D native editable document
                                  ↓
            evaluate → verify → checkpoint → render → package
```

The agent owns the creative plan, not arbitrary host execution authority. OmniBridge supplies discoverable contracts, state observations, execution, verification and recovery. The core need not embed a particular LLM or orchestration vendor.

| Layer | Required architecture | Current gap |
| --- | --- | --- |
| Genome | One canonical semantic capability graph with types, units, roles, effects, preconditions, related operations, result schemas and evidence provenance | Separate managed/external catalogs and research candidates; compiler-resolved SDK coverage is partial |
| Compiler | General signature-family generation with typed argument/return codecs, resource references, ownership, mutation/undo and independent verification contracts | Selected reviewed families; lexical discovery alone cannot prove semantics or lifetime |
| Routing | Five strategies selected by semantic equivalence, actual host availability and signed scope; no arbitrary caller-selected SDK symbols | Existing strategy paths are bounded; external Python SDK editor is not yet unified under the production dispatcher |
| Resources | Durable opaque IDs, relationship graph, references, scene revisions, deletion/remap rules and owned/borrowed lifetimes for objects, materials, shaders, tracks, tags, caches and assets | Managed identities and external stable object handles exist; not general across resource families |
| Execution | Long-lived owner-thread service, typed DAGs with dependencies, bounded chunks, cancellation at safe points, checkpoints, atomic scopes, recovery and idempotency | Local broker and composition fixtures exist; fixed request and identity budgets, no general durable job protocol |
| Observation | Searchable scene graph, resource descriptions, evaluated geometry and caches, bounds, topology, animation/curve samples, render configuration, artifact receipts and image previews | Partial readback; evaluated scene and visual feedback need systematic integration |
| Persistence | Native document save/reopen, explicit asset dependencies, immutable checkpoints, resumption and provenance across versions and clients | Managed checkpoint and external save paths exist; general external resumption and recovery not established |
| Production | Capability-level permission and evidence bound to SDK/build/binary, user-approved assets/output locations, quotas, audit records and quarantine on ambiguity | Signed gate exists; no production routes approved or deployed |

### Design invariants

- Keep four generic MCP tool families (search, describe, invoke, batch) as the creative capability interface. Session/job lifecycle may use a separate authenticated control plane; do not expose thousands of individually named tools.
- Generate schemas and wrappers from SDK evidence and reviewed semantic contracts where possible. Use hand-written adapters for unsupported signatures, host operations or semantic verification, not as the primary scaling mechanism.
- Do not authorize discovery, successful compilation or a reported success flag by itself. Review effects, lifetime, context, permissions and independent native readback. Preserve actual host identity and version boundaries.
- Keep raw SDK pointers and host objects on the owner thread. Agents exchange typed values, scoped handles, revisions and artifact receipts. No arbitrary source code, dynamic command IDs or file paths from untrusted callers.
- Separate operation limits from workflow limits: long tasks must compose many bounded batches and checkpoints without changing object identities or silently losing state. Measure memory, time, scene size and artifact sizes; reject unsupported work explicitly.
- Preserve artist-editable procedural structure and existing document content. Unsupported plugin-owned data is not assumed safe to mutate, clone, delete or serialize losslessly.
- Make writes transactional at the appropriate scope. Verify before/after state and actual evaluated results, not only setter return values. Unknown outcomes are quarantined; recovery and retry rules must be explicit.
- Provide intermediate render/geometry observations for iterative agent decisions. Visual quality and physical correctness are separate from API conformance.

## Creative capability coverage targets

| Family | Target capabilities and outcomes |
| --- | --- |
| Scene and references | Native hierarchy, layers, instances, selections, naming, tags, links, reference-safe cloning/deletion, imported document preservation |
| Modeling | Editable meshes/splines, n-gons, UVs, normals, selections, modeling operations, procedural primitives and topology-aware tag remapping |
| Procedural and MoGraph | Generators, deformers, fields, effectors, cloners, instance distribution, evaluated caches and procedural dependency relationships |
| Materials and lighting | Classic shaders and node graphs, textures, UV mapping, material assignments, lights, cameras, reviewed Standard/Redshift renderer setup |
| Animation and rigging | Tracks and curves, transform synchronization, constraints, joints, skin/weights, pose controls, retiming and timeline evaluation |
| Simulation | Reviewed rigid/soft-body, cloth and particle setup, deterministic evaluation where supported, cache management, reproducible bake/export |
| Rendering | Preview and final output, camera sequences, animation ranges, multipass/AOV, color and output configuration, artifact verification |
| Assets and delivery | Dependency resolution, trusted asset access, package containment, editable scene handoff, image/sequence export and independent reopen |

These are target families, not completed features. Prefer general typed bindings and evaluated observation over dozens of narrowly named wrappers. Plugin-specific ownership, node-space semantics and simulations require their own review and live evidence.

## Workflow-based acceptance suite

Use repeatable reference projects with explicit requirements, permitted assets, SDK/renderer versions and measurable invariants. Build each project through the public generic agent interface; fixture or direct SDK setup may prepare inputs but must not construct the final scene on the agent's behalf.

| Benchmark | Required workflow | Independent checks |
| --- | --- | --- |
| Product visualization | Model a multi-part product, UV/material graph, studio lights, multiple cameras, render and package | Editable hierarchy and geometry; assigned materials; evaluated bounds; camera renders; packaged assets; reopen |
| Procedural motion design | Cloners, fields/effectors, generators/deformers, animated controls, camera and sequence | Live evaluated instance transforms/counts, frame-dependent output, preserved procedural controls and reproducible keyframes |
| Architectural environment | Modular multi-building scene, roads/terrain, instances, lighting, assets, selective revision | Reference integrity, repeatable placements, scalable memory/time, checkpoint/resume, independent reopen and preview |
| Character/rig workflow | Import mesh, build reviewed rig/weights, pose and animate, evaluate deformation and render | Joint/weight relationships, sampled pose and deformed vertices, timeline, editable rig and save/reopen |
| Simulation shot | Set up reviewed dynamics, animate drivers, evaluate/cache selected frames, render | Cache identity, expected sampled state, replay with defined tolerances, recoverable checkpoints and saved artifacts |
| Existing complex scene revision | Inspect an artist document, edit targeted resources, preserve unrelated content, roll back and reapply changes | Source hash unchanged; unaffected observed state; dependency/asset containment; recovery after interruption |

Benchmarks are specifications to implement, not evidence of success. Define quantitative tolerances, budgets and expected outputs per fixture before running; do not invent numerical targets unsupported by a baseline. Record capability coverage by successful workflow requirement and SDK signature family, not raw operation count.

## Ordered implementation and release gates

1. **Establish the live baseline.** Run the authorized licensed PR #11 acceptance suite: 182 managed calls, external mixed-document edits, asset packaging, multi-session transport and checkpoints. Fix failures against real SDK behavior. Record exact build/host identities. No license policy changes.
2. **Unify the execution model.** Move external document contracts and handlers into the canonical Genome and reviewed owner dispatcher; use the same identity, evidence, permissions and transaction model across managed and external documents. Eliminate redundant interfaces where they do not serve distinct host constraints.
3. **Scale agent workflows.** Add durable jobs, scene revisions, resource relations, checkpoint/resume across bounded batches, cancellation, progress, audit and recovery. Test interrupted and long-running work, stale IDs, dependencies and resource exhaustion.
4. **Generalize the compiler and observations.** Expand compiler-resolved type and lifetime contracts, generated codecs/dispatch, dynamic parameter support, evaluated geometry/animation caches, scene search and visual feedback. Use existing reviewed operations as regression examples, not as the final catalog.
5. **Deliver creative benchmarks.** Start with product visualization and procedural motion design, then environment, character/rig, simulation and complex document revision. Add missing SDK capability families as benchmark requirements reveal them. Verify actual editable native artifacts and quality criteria.
6. **Production readiness.** Independently validate and sign routes, establish authenticated session lifecycle, isolate assets/artifacts, measure performance and fault recovery, and promote only evidenced capabilities. A benchmark passing in the lab does not automatically grant production access.

No additional application integration is scheduled. No desktop automation milestone is required. This document supersedes older multi-host and interactive delivery targets; historical experiment evidence remains unchanged.

### P1 integration increment

The canonical operational inventory now includes managed native contracts, compositions and external SDK contracts with scoped identities and contract digests. External MCP bindings use the same Linker/Dispatcher and session context model as native requests. Direct reviewed Python SDK execution is explicitly labelled `sdk_python` rather than falsely classified as generated C++ or registered commands. No production routes are enabled. Identical names with different units or effects remain separate contracts until semantic equivalence is independently reviewed. The two document adapters and their transaction semantics remain distinct; a single cross-mode resource model is still outstanding.

### P2 integration increment

The trusted external editor has immutable, identity/policy/contract-bound checkpoints preserving scoped handles and next-ID allocation. A durable stage journal supports bounded transactional stages, result references across stages, explicit recovery from the previous checkpoint after interruption, and cancellation at committed boundaries. A new owner dispatcher is opened for each stage, separating per-dispatch budgets from workflow length. This is a single-owner local service, not yet a remote authenticated job protocol or power-loss-tested journal. Licensed checkpoint/resumption and resource families beyond existing external handles remain outstanding.

### P3 integration increment

The external catalog includes paginated scene search and evaluated geometry observation on a disposable SDK document clone. It follows generator and deformer caches, returns local mesh bounds, point/polygon counts and fingerprints, and never exposes cache pointers or claims simulation replay verification. The compile-only signature grammar now supports scalar const references and up to six parameters with wrapper-owned input temporaries. Licensed evaluated cache verification and generalized ownership-aware runtime binding generation remain pending.

### Initial creation benchmark

The same external editor can now create a blank document with a reviewed frame rate. Trusted local acceptance policies provide native primitive, camera, light and selected generator/deformer factories. The licensed agent-job conformance builds a four-object product-assembly skeleton from a blank document via capability IDs and prior-result handles, checkpoints/resumes, edits a transform and observes evaluated geometry. This is an initial architecture conformance workload, not a finished product-visualization benchmark. Read-only observation stages execute outside write transactions. Full creative benchmarks remain pending.

The initial blank-scene benchmark also runs against the fixture SDK, through the same job and dispatcher path. Job plans reject missing/forward result references before checkpoint creation; result fields remain subject to the target capability's validation. No actual Cinema 4D generator evaluation is inferred from the fixture.

### P2 source provenance and plan preflight

Source-backed external checkpoints now retain the original trusted absolute path and SHA-256 across job restarts. Restoring a checkpoint verifies the original file before loading the SDK document, even when the caller omits a source path; a conflicting path is rejected. Legacy schema-1 source-backed checkpoints require an explicit original path. Blank-document checkpoints have no source. Job creation validates exact argument fields and static literals (including array elements with deferred result references) before any scene checkpoint is written; dependent values still pass through the reviewed owner dispatcher. This is local fixture-level hardening, not licensed execution evidence or a general remote job service.

### P3 multi-frame observations

A new acceptance-only `sample_evaluated_geometry` contract samples one scoped object at up to eight strictly increasing frames through the same four generic MCP tools. Each frame evaluates an independent disposable clone, returns a compact local-geometry fingerprint, topology counts and evaluated source global matrix, and enforces per-frame and cumulative geometry/node budgets. Sampling is read-only, rejected inside a write stage, and makes no claim of deterministic simulation replay, baking, or cache-world transforms. The blank-scene staged product skeleton now checks repeatable static frame observations at frames 0, 12 and 24. Fixture tests also exercise frame-dependent geometry and transforms, invalid frame orders, aggregate limits and preservation of the original scene. Licensed host verification is still required.

### P5 standard material creation and assignment

External standard materials now have monotonic scoped identities with an explicit ordered handle table persisted in checkpoints. Rollback restores the table without rewinding the allocation counter. The acceptance-only editor can create a classic material with bounded RGB and attach a single unrestricted texture tag to reviewed static geometry with only supported existing tags. Readback, rollback and independent save/reopen check the material link and classic color. Existing texture tags, restricted/multiple assignments, unreviewed tags, arbitrary shader/node creation and material deletion remain outside this increment. Added fixture coverage; licensed host verification is still pending. Catalog fingerprints change and old contract-bound checkpoints are not silently migrated.

### P4/P7 editable mesh creation through agent jobs

The external editor now allocates bounded triangle/quad meshes directly from typed point/face arrays, validates topology indices before allocation, verifies geometry/hierarchy readback and preserves monotonic identities across rollback. The staged product skeleton now creates a five-object assembly including a separate editable base mesh, a standard finish material and two verified assignments. Read-only observations verify the mesh, material, and links after checkpoint resumption. This remains a small acceptance-only product skeleton, not a studio-rendered product benchmark or general procedural modeling engine. Fixture and authorized live conformance entrypoints exercise the same job plan.

### P4 editable spline profiles

Added acceptance-only single-segment linear spline creation, readback and closure editing using native SplineObject. Creation validates point arrays, minimum closed-profile size and consecutive duplicates. Scene observations include spline interpolation, closure and segment metadata; save/reopen and transaction rollback verify the edited geometry. Existing point edits update the recorded whole-spline readback. The local reviewed object factory also recognizes the native joint symbol when installed, which is allocation only, not skinning or rig verification. Multi-segment and Bezier editing, general generators and rigging remain pending.

### P4/P5 procedural profile and reviewed lighting

Extended the existing dynamic description rules with documented Extrude direction/offset and standard light type/color/brightness fields. Enum writes accept only explicitly reviewed SDK choices; discovery exposes those choices and numeric bounds. Runtime metadata and typed readback remain mandatory. A second staged procedural benchmark builds an editable closed profile under an Extrude generator, configures its direction/depth and a light, restores a checkpoint, and changes depth; independent cache observations must show generated polygons and changed geometry. The licensed suite now invokes this benchmark. The fixture uses a synthetic cache to test orchestration only; no native extrusion, lighting quality, MoGraph or simulation success is claimed without licensed evidence.

### P1/P2 relationship observation and job budgets

Added a paginated read-only relationship view for scoped hierarchy and texture-material links, including restricted assignments, unresolved link counts and explicit coverage limits. Tag ordinals are observations, not persistent resource handles; this is not a plugin dependency or deletion-safety proof. Local jobs now enforce an 8 MiB cumulative result budget and prospective journal size before committing a stage, and checkpoint storage enforces count and byte quotas (4,096 files / 8 GiB by default, plus existing per-file load limits). Failed unpublished saves clean up only their own file; published and orphaned checkpoints are never silently pruned. Regression fixtures verify interrupted-state recovery and prior checkpoint retention. The canonical light brightness field retains the existing `light.intensity_permille` token (external native float units), avoiding duplicate aliases for the same SDK parameter.

### P3 compile-only borrowed resource input family

Parameterized signature discovery now recognizes a bounded family of const native object/document/material pointer arguments for const readers. The private candidate schema describes a future scoped resource ID, not a pointer on the wire; generated compile-only code takes a trusted resolved native argument, checks non-null and uses the exact member signature. Candidates require explicit borrowed lifetime, retention and document-context review. Mutable pointers, pointer-to-pointer forms, pointer setters and arbitrary pointer families remain rejected. The real SDK trial selector reserves a bounded trial for this family if discovered and reports its compilation results separately. No candidate is linked or runtime-enabled by this research increment.

### P5/P6 classic bitmap creation and joint pose sampling

The external editor can now create and attach a standard material color bitmap from a provisioned, digest-checked asset, with verified ownership/link, no overwrite of an existing shader tree, rollback, checkpoint and existing bitmap reassignment support. Licensed asset packaging now constructs its scene via reviewed capability IDs rather than direct SDK fixture authoring. Added bounded independent-frame joint-only hierarchy sampling using stable scoped object IDs and evaluated global matrices. A licensed three-joint animation job now checks actual tip movement across frames and checkpoint resumption; the credential-free fixture tests only the observation and contract path. Skinning, weights, IK/constraints and dynamic replay remain unverified and outstanding.

### P4 MoGraph linear cloner controls and observations

Added a locally reviewed Cloner factory and dynamic linear-mode, per-step, bounded count and position rules. The read-only `observe_mograph_clones` capability evaluates a disposable document clone and reads native MoData matrices, with a 4,096-clone observation cap, paginated matrices and complete matrix fingerprint. Clone indices are transient observations rather than persistent resources; no world-space or simulation claim is made. The staged licensed benchmark creates a native cloner with an editable source cube, verifies four distinct clone placements, resumes and revises the count to six. Credential-free tests use synthetic MoData and do not establish native plugin behavior. Fields, effectors, generalized distribution and dynamics are still outstanding.

### Direct SDK property execution (P1/P2/P3)

The agent can now discover an exact native description property ID from receiver type and full DescID path, then call the existing generic `get_parameter` / `set_parameter` contracts with that ID rather than a hand-authored operation per property. A trusted embedding may opt exact receiver types into bounded reads of visible, unique, direct scalar/Boolean/vector fields; unknown receivers, nested user data, resource links, strings, unsupported types and ambiguous paths are not admitted by discovery. Writes still require a reviewed field rule and live editability. Reviewed aliases canonicalize before journaling, so name-based and ID-based writes update the same readback expectation. The symbolic field policy compiler resolves SDK constants without custom execution code and reports missing fields. Checkpoints bind the actual property read/write policy digest, not only a caller-selected policy revision. A staged fixture uses discovered IDs through result references, including after restoration. No arbitrary Python, SDK pointers, caller-chosen symbols or production authority are exposed. This is a reusable description binding family rather than a new adapter per property; arbitrary method invocation and generalized generated C++ runtime binding remain separate work.

### Direct SDK signature-family invocation (P1/P3/P7)

The unified Genome now carries a declarative direct SDK reader signature manifest (13 initial readers). Two generic internal contracts discover supported methods on a scoped receiver and invoke by signature ID; the interpreter chooses the local reviewed method, validates arity, types and index guards, copies vectors/matrices and maps borrowed object results to scoped IDs. Method names supplied by the agent, arbitrary pointers, setters and unknown signatures are rejected. This Python SDK reader family is separate from compiled C++ candidates and does not assert ABI equivalence. The procedural benchmark now consumes discovered property and method IDs through persisted result references to revise extrusion depth and verify the native spline parent/point after resumption. Adding another supported reader signature is a data-row change, not a new per-method MCP endpoint. Automatic admission of compiler discoveries, broader argument/return families and generalized verified mutation remain outstanding.

### Direct SDK mutation signature family

A generic `invoke_sdk_writer` contract now interprets five reviewed direct setters (relative position/rotation/scale, name and point) from declarative signature metadata. It enforces a write permission boundary, a snapshot transaction, typed arguments, receiver/point-index bounds, animation restrictions and independent canonical readback. The paired readback journal is shared with existing semantic operations so interleaving a direct setter with an existing transform or mesh edit does not leave contradictory save/reopen expectations. The procedural job now also invokes a discovered native SetName signature after resumption. The writer manifest is included in the Genome and checkpoint contract fingerprint; arbitrary discovered setters remain unauthorized. This is a reusable verified mutation interpreter, not a separate hand-coded tool for each method.

### Bound durable job lifecycle (P2)

A separate owner-thread MCP lifecycle registration provides create, status, advance, recover, cancel and individual published result retrieval for a trusted external editor. A trusted embedding supplies an authenticated principal and permission set; the job journal pins both, and capability and transaction permissions are checked before checkpoint creation. Expected-cursor comparisons prevent stale repeated requests from silently advancing another stage. No file paths, principal or permission claims are accepted from the client. This is a local control-plane binding, not an independently authenticated network server; the embedding still must authenticate clients and run on the document owner thread. Cross-process scheduling, durable client authentication and secure production exposure remain separate work. The changed job envelope requires explicit migration of older journals.

### Native reference-list property family (P1/P4/P5/P6)

The generic SDK property path now supports scoped material receivers in addition to objects, using the same description rules and canonical transaction journal. Added declarative property rows for standard material luminance/brightness, light shadows, Bend keep-length, Plain Effector transforms and joint length. The reviewed InExcludeData codec reads ordered scoped object references and flags, and can append a locally approved top-level effector while retaining existing entries. It accepts the discovered full property ID or a reviewed symbolic field, verifies readback after save/reopen, and rejects deleting a referenced effector from a surviving reviewed Cloner. This is not a complete plugin dependency graph, field-list or skin-weight codec. The documented SDK symbols come from Maxon's [base effector](https://developers.maxon.net/docs/py/2026_2_0/cinema_resource/object/obaseeffector.html), [InExcludeData](https://developers.maxon.net/docs/py/2026_2_0/modules/c4d/CustomDataType/InExcludeData/index.html), [Cloner base resource](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_obasemogen.html), [joint](https://developers.maxon.net/docs/py/2026_2_0/cinema_resource/object/ocajoint.html), [light](https://developers.maxon.net/docs/py/2026_2_0/cinema_resource/object/olight.html) and [material](https://developers.maxon.net/docs/cpp/2027_0_0/page_resource_mmaterial.html) references. Runtime availability and licensed behavior remain unverified.

### Native skin-weight map codec (P1/P6/P7)

Implemented bounded native CAWeightTag creation, ordered same-document joint references, normalized joint-major weight maps, bind-geometry/rest-matrix observation, and map replacement with unchanged joint order and bind-state verification. The common owner-thread transaction journal verifies edits across rollback and independent save/reopen. Deletion rejects joints referenced by surviving weight tags. The licensed joint workflow now creates an editable weighted mesh and verifies the persisted native maps alongside evaluated joint movement. No Skin deformer, skinning result, automatic weight calculation, IK or dynamics is certified by this increment. The credential-free fixture uses synthetic weight tags. API family: [Maxon CAWeightTag Python SDK](https://developers.maxon.net/docs/py/2026_2_0/modules/c4d.modules/character/CAWeightTag/index.html).

### Durable preview artifact lifecycle (P5/P7)

Bounded Standard PNG renders may now execute as separate committed-boundary read stages in the durable job plan. A trusted workspace quota caps render directories and artifact bytes; each frame evaluates an independent disposable clone and the job service independently verifies frame ranges, PNG dimensions, byte counts and hashes before publishing results. The owner-bound job control plane retrieves verified images by job/result/frame, never by caller-provided path. Interrupted render artifacts remain counted against quota and are not blindly deleted or retried. The licensed product skeleton now positions the camera and key light through capability IDs and renders two frames after restoration. Fixture coverage uses synthetic PNGs to test transport, quota and tamper rejection only. Actual studio rendering, visual quality, full animation and asset packaging benchmark integration remain licensed or future acceptance work.

### Native-first operational Genome (supersedes nested method wrappers)

Reviewed Python SDK signatures are now first-class operational rows in the same Genome as generated C++ signatures. The separate reader/writer inventory and nested `invoke_sdk_reader` / `invoke_sdk_writer` contracts are removed. Each method's existing signature ID is the actual dispatch identity, with a generated exact argument schema and independent permission, route, effect and checkpoint fingerprint. The same `invoke_capability` transport executes the method itself; it does not accept a second method selector. Durable jobs use the identical direct IDs. Existing semantic operations are retained as transitional runtime operations and independent readback/reference fixtures, not a requirement for adding a new supported method. The Python signature identities are not silently equated to C++ signatures. No discovery-only signature is automatically executable. The procedural conformance benchmark now invokes native signature IDs directly and checks that live discovery returns those same IDs. Old wrapper-based plans and inventory fingerprints require explicit migration.

### Removal of redundant external operation aliases

Removed `get_point`, `set_point` and `rename_object` from the external executable catalog and dispatch implementation. Clients, licensed conformance and fixture jobs now invoke the canonical GetPoint, SetPoint and SetName signature IDs directly. Internal readback functions remain private and continue to verify the transaction journal; they are not callable as separate public operations. Existing multi-method operations are marked compositions and typed description/link access is marked native property binding, distinguishing infrastructure and convenience from primitive methods. Managed C++ routes are unchanged. Further aliases should be removed only when their direct native replacements preserve the relevant effects and verification semantics.

### Full supported-signature schema synthesis in the real SDK build

The local SDK CI now scans the exact archive through both zero-argument and parameterized discovery engines, generating typed binding schemas for every unambiguous signature within supported grammar rather than only the small sampled compile trials. Schemas join the canonical C++ signature node and retain existing independent compile/link evidence. The generated schema is a binding proposal, never a new operational route or an assertion of semantic authorization. Archive fingerprints and exclusion counts are recorded. This provides a scalable review and binding-generation input rather than a feature-specific operation backlog. Automatic native compilation/linking of the complete family and runtime resource/ownership admission are still required.

### Data-driven direct native reader admission

Trusted local embeddings can now install a reviewed reader signature manifest using supported receiver, argument and result codec families. The compiler produces a canonical signature ID, exact input schema and individual owner-dispatch route without a hand-written operation. The same identities participate in MCP discovery, direct execution and durable jobs. Checkpoints fingerprint the complete session catalog, including reviewed extensions; a changed or absent manifest cannot restore the checkpoint. Review IDs are local policy provenance, not proof of SDK compatibility or production authority. Initial extension support covers zero-argument readers and guarded point/polygon-index readers. No remote manifest installation, arbitrary function names, unreviewed C++/Python equivalence or automatic write authorization is provided.

### Data-driven native mutations with paired reader contracts

Trusted local manifests may also declare nonstructural setter signatures paired to an independent locally reviewed reader ID. Supported initial value codecs are integer, float, Boolean, vector and text, with explicit bounds and optional reviewed index guards. Generated routes use the common transaction and save/reopen journal via the paired reader on the actual snapshot document, not a method-specific mutation handler. Local setters require static tagless leaf objects, and semantic review must establish non-overlap with existing journaled fields. Reader and writer policy manifests are included in the checkpoint contract identity. This is a narrow reusable family, not arbitrary native calls or automatic approval from a method name. Ambiguous discovered method names are no longer emitted in the convenience name index; signature IDs remain distinct.

### Native CPolygon codec and removal of polygon adapters

The direct method interpreter now copies native polygon values and encodes triangle/quad index arrays into CPolygon inputs. The same generated signature schemas and guarded native call path support GetPolygon and SetPolygon, including point-index bounds, triangle encoding, n-gon mutation restrictions, independent readback and the existing canonical journal. The redundant public get_polygon/set_polygon operations are removed. Licensed external-document conformance and fixture tests use the native IDs. This extends reusable native value handling rather than adding another feature-specific operation.

### Generic typed native C++ reader ABI (P2/P3)

The generated C++ scene reader table now uses exact canonical SDK signature strings to select a typed native callable. A reusable SDK-independent ABI validates receiver variant, scalar argument types/arity, finite inputs and copied outputs; no remote pointers enter the ABI. Existing managed vector/scalar/matrix/container reads now flow through this table after their existing document/type/context guards. Existing opcodes remain a compatibility transport, not the reader's internal identity. The new C++ fixture checks receiver mismatch, null receiver, unknown/duplicate signatures, arity/type rejection, nonfinite values, output capacity and exact copying. This is an initial scalar-input reader ABI, not yet a universal transport, writer ABI or admission of arbitrary discovered methods.

### Typed C++ mutation dispatch

The three existing native transform setters now resolve exact signature strings to a generated mutable receiver dispatch table. The common ABI validates vector arity/type/finiteness before calling an SDK setter; existing scene bounds, document identity, undo and independent readback remain at the owner boundary. The const reader and mutable writer entrypoints are intentionally separate effect boundaries. A generic C++ fixture verifies that invalid arguments or receiver mismatches do not perform mutations. This extends the shared compiled binding ABI rather than adding a creative tool or operation.

### Batched compile verification for discovered native signatures

The batch compiler enumerates supported syntax candidates, emits independent namespaced native wrappers by canonical signature and compiles bounded windows using the actual SDK build's MSVC flags. Failed groups are bisected to obtain per-signature results. Untested signatures remain explicitly deferred. Fresh PR native builds run an initial 32-signature window and merge exact archive-matched successful object receipts into the Genome; cached plugin checks do not fabricate new compilation evidence. Private source and receipts remain local. Full-window compilation, linkage of arbitrary candidates, owner-context admission and licensed execution remain separate work.

### Shared native borrowed-result binding family

Managed GetUp/GetDown/GetNext now use a generated signature-keyed borrowed-result dispatch table. Native pointers remain inside the typed call and are immediately translated by the trusted document owner into existing scoped IDs. Null/root results preserve the previous null semantics, and foreign, self or stale targets fail closed. The fixture checks null, valid, foreign and mismatched-receiver results. Together with scalar/vector/matrix readers and vector setters, this moves the existing managed generated methods onto reusable binding families while retaining the compatibility opcode transport.

### Signature-addressed native command envelope (P2)

The managed live host now sends generated C++ routes using OB02, a 40-byte command envelope containing the complete canonical 128-bit Genome signature ID, sequence, scoped receiver and three reviewed value fields. The generated native ID table derives from the same reviewed Genome rows. Native parsing rejects unknown IDs and translates admitted signatures to existing owner policy checks before mailbox execution. This preserves existing bounds, undo, independent readback and checkpoint identities. The public broker and non-generated operations retain OB01 for compatibility. This is the host-to-native boundary migration, not yet a general arbitrary-arity wire protocol or automatic runtime admission of newly compiled candidates. C++ and Python fixtures cover every existing generated route and unknown IDs.

### Independent discovery binding linkage (P3)

Fresh SDK CI builds now stage object-verified generated wrapper exports into a separate disposable rebuild after the baseline binary has been copied into its cache. Exact canonical export names are independently inspected from the resulting native binary, and only archive-matched signatures with existing successful object evidence gain linked-export evidence in the Genome. Candidate headers and binaries are not published as a runtime plugin, and the live owner route table is not extended automatically. Link evidence is not semantic admission or licensed execution. The initial bounded compilation window remains 32 signatures; unsupported or uncompiled signatures are not staged.

### Signature-native owner execution for zero-argument readers

OB02 calls for the 13 zero-argument managed object/document readers now enter a shared owner policy interpreter directly. Generated policy rows carry the canonical signature, receiver family, permitted object kinds and result codec/bounds. After existing document membership and topology validation, the interpreter resolves the typed receiver and uses the generic reader/borrowed-result ABI by signature, without selecting a method through the compatibility opcode switch. Existing legacy calls still use the original dispatcher; contextual time/container readers and writers still normalize through compatibility operations. The policy table is generated from the reviewed Genome; this does not yet authorize arbitrary discovered signatures or change the external MCP transport.

### Complete signature-directed execution of the current managed C++ family

The remaining three contextual readers (frame-time and two stored-container signatures) now use the shared generated reader policy, including receiver construction, reviewed parameter selector/type checks and typed scalar arguments. The three transform setters use generated writer policies carrying their exact native setter and independent readback signatures and vector codec. The owner performs the existing undo journal and verifies the resulting value. Every OB02 identity now resolves to exactly one generated read or write policy, covering 16 readers and three writers; no OB02 method falls back to the legacy per-operation method switch. OB01 remains available to compatibility clients and non-generated operations. This migration does not increase the set of admitted SDK methods, change managed quantization limits, or establish licensed execution.

### Discovery-to-native dispatch generation

The disposable discovery link build now also generates a canonical-ID C++ dispatch table for object-compiled candidates compatible with the existing shared typed reader ABI. The generator derives the receiver and wire types from discovery, not per-method handlers, and instantiates the existing Binding template against the exact wrapper symbol. Initial support covers six existing receiver classes, copied Int32/Float/vector/matrix outputs and Int32/Float scalar arguments. Unsupported signatures remain link-only evidence. The table is compiled in the disposable build and has no remote endpoint or implicit authorization. This separates reusable ABI compatibility from the next owner-policy admission gate; it is not yet live execution evidence.

### Local semantic admission compiler for linked native readers

A trusted embedding can now compile exact per-signature review manifests into acceptance-only Linker routes and Dispatcher handlers from the original SDK archive, object receipts and independently inspected linked exports. The manifest pins the SDK, host build and linked binary identity, declares typed argument/result bounds and records review provenance. The generated handlers use one backend interface for current scoped receiver/context validation and native calls, and a separate independent observer for result verification. Unknown or unlinked signatures, unsupported binding families, mismatched identities and invalid values fail before execution; post-call verification failure quarantines the session. The fixture exercises the actual dispatcher with a synthetic backend. The real Cinema 4D backend must still implement the generic transport to the generated dispatch table and independent observation; these acceptance routes are not installed into the existing live MCP session yet and are never production-enabled by the compiler.

### Bounded variable-arity typed native reader envelope (OB03)

Added matching C++/Python codecs for complete signature IDs, scoped receiver integers, sequence correlation and up to six typed arguments (Int32, Float64, Vector), with copied scalar/vector/matrix results. Both sides reject malformed, nonfinite or mismatched frames. The C++ exchange accepts an explicit trusted owner callback, and the Python WireReadBackend implements the interface required by the local admission compiler, with exact codec selection and failure quarantine. Fixtures exercise encoding, decoding, malformed frames and correlation. This is reusable transport infrastructure, not an installed Cinema 4D endpoint: real owner-side receiver/policy resolution and mailbox integration are still required before OB03 can control a licensed scene.

### Cross-language generated native invocation fixture

A credential-free regression now generates native wrappers and dispatch entries from a synthetic SDK archive, compiles the wrappers and executable with the real C++ compiler, independently inspects native symbols, binds the actual fixture binary fingerprint to a local review manifest, then calls two discovered signatures through the Python Dispatcher, OB03 binary transport and generated C++ invocation table. This exercises scalar arguments and vector results without method-specific execution handlers. The fixture's SDK, owner policy and independent observer are synthetic; its success proves reusable mechanics, not live Cinema 4D execution.

### OB03 managed owner integration

Nine already-reviewed object value readers now use OB03 in the managed Cinema 4D host: four vectors, two geometry counts and three matrices. Native execution shares the existing session nonce and sequence ledger, validates owner thread, managed topology, receiver kind and generated result policy, and invokes the signature-keyed typed table. The Python host converts correlated typed receipts to the unchanged broker result contract and continues existing independent readback. Existing quantization and bounds are preserved deliberately. Contextual receivers, borrowed results and writes retain their previous transport. This is the first live-owner code path for OB03, but its carrier is currently limited to zero-argument requests and synchronously drains on the main thread; the variable-length mailbox and installation of newly discovered exports remain outstanding. Licensed execution has not been performed.

### Variable-length typed mailbox and contextual read integration

OB03 now uses a bounded single-flight mailbox with byte-only submissions and owner-thread take/complete. Its headless owner drain is synchronous; a credential-free fixture verifies producer-thread submission/collection, wrong-thread rejection, ticket correlation and stale receipts. The native command carrier selects the typed frame by magic and accepts bounded variable-length inputs. Two previously reviewed stored-container readers now use an Int32 selector argument with the existing owner-side parameter/type/context checks and exact native scalar result. The managed bridge preserves the broker's prior numeric payload and independent readback. This expands the integrated OB03 read family to 11 existing signatures; neither arbitrary discovered exports nor unreviewed raw parameter IDs are admitted yet.

### Opt-in generated discovery policies in the native owner

The local discovery staging command accepts an optional trusted pre-link owner manifest, pinned to the exact SDK archive and reviewed signatures. It generates an owner policy header only for object/point/polygon copied-value readers with zero arguments or an independently guarded point/polygon index. Existing managed signature IDs cannot be overridden. The optional header is compiled into the native owner, which resolves the current scoped object, validates topology, receiver, index and result bounds, and calls the generated discovery table by canonical ID. Baseline and ordinary disposable link builds do not install this header or authorize discovered calls. The linked receipt includes the installed owner reviews for subsequent binary-bound host admission. The feature is local acceptance infrastructure, not production admission; the Python owner exchange and licensed execution still require verification.

### Binary-bound discovery host session

The optional generated owner header exports a manifest-digest marker. Independent export inspection requires the exact marker before reporting owner-policy verification; ordinary link-only probes cannot manufacture that marker from candidate metadata alone. A local DiscoverySession connects the reviewed manifest, linked binary hash, scoped managed LiveScene and OB03 backend to the existing acceptance Dispatcher. It checks exact installed review bounds, receiver membership and contextual index guards, shares the native scene's sequence, and invokes the real command carrier through the LiveScene owner. An independent observer is required; post-call uncertainty closes the managed scene. The adapter is a trusted local embedding API, not yet exposed via the remote MCP catalog or broker. Actual installed-plugin identity is supplied by the embedding and the file hash is checked; licensed host conformance is still required. No production route is enabled.

### Compile verification of the optional owner branch

Fresh SDK CI disposable link builds now stage an explicitly empty trusted owner manifest. This compiles the optional native owner branch and independently checks its policy marker without admitting discovered methods. The new credential-free C++ fixture generates a nonempty point-index review header, compiles the actual generated wrapper and policy against a synthetic SDK, invokes the wrapper by canonical ID and verifies the context and result guard. Neither test proves execution inside licensed Cinema 4D.

### Generic MCP surface for installed native discovery signatures

The trusted local managed session manager can bind a reviewed DiscoverySession to the same four generic MCP tools. Search and description expose only permitted installed signatures, exact positional schemas are generated from the binding descriptors, and batch preflight validates every scoped receiver and argument before issuing a native request. This is an exclusive read-only discovery binding, rather than a second client sharing the managed command sequence. Closing a healthy binding rebuilds the compatibility owner from the current sequence; closing an uncertain binding discards the isolated document. No fresh full acceptance evidence is claimed for a resumed compatibility owner. This is not yet the combined managed/discovery catalog, a network broker integration, or production authorization. Headless CI now installs the pinned SDK parser dependencies required by discovery tests.

The discovery lifecycle regression additionally verifies permission-filtered search, exclusive manager binding, invalidation of old MCP closures, resumption of ordinary managed commands at the actual advanced native sequence, and disposal of an uncertain document after batch execution stops. Direct local invocations now also reserve the native cleanup sequence and dispatcher budget.

### Shared typed transform mutation path

The existing three reviewed native transform setters now use OB03 vector arguments and return copied native readbacks, retaining managed units and bounds. OB02 and OB03 call one shared vector-mutation helper that normalizes the reviewed quantization, records undo if a transaction is active, invokes the generated setter, independently reads the matching native getter and rejects a mismatch. The Python carrier continues its own readback and existing compatibility result validation. Native discovery reads are now explicitly rejected inside an active transaction even if a raw command bypasses the Python guard. This migrates existing writes to reusable typed transport, not automatic admission of newly discovered setters. Licensed host conformance remains outstanding.

### P1: shared native allocation ownership handoff

Object (including polygon/spline), material and texture-tag allocation now use a common detached-to-host ownership transfer helper. It verifies insertion against the actual owner hierarchy/material membership after transfer and distinguishes missing allocation from uncertain membership. An uncertain transfer never frees an SDK-owned pointer or returns a usable handle; the isolated session is quarantined by the existing uncertain-result path. The generic fixture checks verified and uncertain handoffs and prevents double-free. This consolidates existing native allocation families; arbitrary discovered factories and stable identities for every resource family are still not admitted.

### P2/P3: generated compound mutation dispatch

OB03 now accepts copied 12-component matrix arguments in addition to vectors and scalars, within the existing total frame byte budget. The discovery linker generates a separate typed mutation table for compatible void setters, automatically adapting scalar, vector and matrix inputs to the flattened compiled wrapper ABI. The compiled fixture exercises real generated scalar-plus-vector and matrix setters, rejects nonfinite inputs and decodes a matrix frame. These tables are staged in disposable builds, not yet installed as owner-authorized mutations. Pairing each reviewed setter with a valid independent observer and undo policy remains necessary before admission.

### P3: combined managed and discovered native MCP catalog

A trusted local managed session can now install reviewed discovery readers alongside the existing managed operations through a single set of four MCP tools. Search/describe include both canonical identity families, mixed batches preflight all known inputs and reject discovery inside predicted transactions, and discovery execution rechecks dynamic membership. The shared sequence advances across both paths: managed operations synchronize the discovery backend, and discovery calls rebuild the compatibility owner at the actual sequence without claiming fresh execution evidence. The combined fixture exercises managed/discovered/managed calls in one batch and preflight rejection without side effects. This is a local owner-bound integration, not a network broker change or a production authorization.

### P2/P4/P5: copied geometry arrays and scoped material methods

The direct Python SDK signature interpreter now reads bounded whole point and polygon arrays, checking counts before creating the SDK copy. The native SetAllPoints signature accepts same-size arrays on tagless non-n-gon polygon meshes and uses the existing whole-mesh journal, preserving topology, undo/snapshot restoration and save/reopen checks. Material receivers use their existing scoped identities, including a native SetName signature and opt-in nonstructural material setters with empty shader trees; matrix argument codecs support reviewed local setters. These are generic SDK signature families, not new creative MCP tools. Arbitrary topology-changing native arrays, shader/node graph ownership and broader animation resource types remain separate work.

### P6/P7: native-signature creative benchmark migration

The staged product benchmark now invokes native SetRelPos, SetAllPoints, GetAllPoints, GetAllPolygons and scoped native material name reads through canonical signatures, alongside allocation, material assignment, checkpoint recovery and evaluated geometry/render evidence. The joint/weight benchmark uses direct native transform setters and verifies the native hierarchy reference and local joint position independently of evaluated pose sampling. These expand existing licensed acceptance plans; fixtures are not evidence that the updated plans executed in Cinema 4D. Material rename updates only the explicitly reviewed material name in the topology proof and verifies actual native membership before save/reopen.

### P3: generated native setter owner admission

A trusted pre-link review can now pair a discovered, compiled single-value BaseObject void setter with an exact zero-argument getter of the same value codec. The owner policy includes the setter and getter identities and reviewed argument/result bounds in the compiled policy digest. Native execution resolves a static tagless leaf, requires no active managed transaction, records a standalone SDK undo action, calls the generated setter, verifies unchanged object/material topology and exact getter readback, and retires the isolated session on uncertainty. Initial scope is nonstructural scalar/vector/matrix setters only. Host-side permission, independent observation, and licensed verification remain separate gates; the generated policy is not a blanket grant to discovered Set methods.

The host admission compiler now recognizes installed reviewed setter/getter pairs, checks the exact binary-bound owner manifest and successful link evidence for both signatures, requires explicit write permission, validates compound argument bounds, and compares the native result against both the requested value and an independent observer of the getter. The existing DiscoverySession and generic MCP schema compiler carry the write effect and copied vector/matrix values; the standalone owner mutation remains disallowed inside managed transactions. Fixture tests cover missing policy, changed review, write authorization and quarantine on observation mismatch. Real SDK compilation and licensed execution are not yet established.

New native discovery mutations currently remain isolated acceptance experiments: successful writes explicitly mark the managed scene uncheckpointable because the managed save/reopen receipt does not yet include their additional property readbacks. Save preflight and checkpoint publication reject such scenes; closing an exclusive discovery binding discards the isolated mutated scene instead of silently exporting it. This does not affect the existing external editor's verified snapshot journal or the previously reviewed managed mutation routes. Registry and headless fixtures must remain green before expanding this family.

### Discovery mutation persistence journal

A trusted document-relative observer can now be installed with a binary-bound PersistencePolicy. Verified setter receipts are journaled by canonical signature and stable numeric receiver, then checked against the actual live document and the independently reopened saved document. Checkpoint publication persists the policy digest and values only after successful save/reopen; resumption requires the same locally configured observer revision, owner-policy digest and binary identity. Mismatched or missing properties fail closed. Without an explicit persistence policy the previous uncheckpointable-write safeguard remains. This does not infer Python/C++ semantic equivalence from a name: the local observer must independently implement the reviewed getter for the supplied document. Synthetic persistence tests do not prove licensed behavior.

### Nested SDK resource lifetimes and direct signature receivers

Tags, classic shaders, animation tracks, curves and keys are now addressable through owner-thread resource leases. The common lease table uses scoped monotonic identities, re-resolves current membership and SDK equality on each invocation, and invalidates all nested handles on writes, rollback and close. Durable object/material IDs remain unchanged; nested handles are explicitly live-only and are not serialized into checkpoints. The existing native SDK signature interpreter supports tag/shader/track readers and copied curve/key values, with locally reviewed reader extensions. This is a shared lifetime mechanism for attached resources, not arbitrary allocation or deletion authority. Native pointer addresses are never returned.

### Data-driven native graph editing

The native Maxon graph adapter now accepts a bounded agent-composed edit plan rather than requiring a pre-authored complete recipe. A trusted local graph vocabulary pins node instance IDs, asset IDs, paths, allowed port pairs and removal policy. The compiler derives exact expected node and edge sets before SDK mutation; the existing graph transaction and document snapshot journal verify the actual before/after state and save/reopen. Unknown assets, unreviewed connections, connected removals and replacement of unreviewed existing input edges fail preflight. This enables reusable graph composition within a reviewed vocabulary, not unrestricted node-space discovery or arbitrary asset admission. Planner tests are synthetic; a licensed nonempty graph run is outstanding.

### Sequential native evaluation and observed replay comparison

A shared cache observer now supports both independent-frame sampling and sequential evaluation. The new bounded read-only sequential route evaluates up to sixteen consecutive frames on each of two independent document clones, retains each clone across its frame sequence, compares copied geometry fingerprints and source transforms, and reports exact mismatch frames. Aggregate observation limits and source-state verification remain mandatory. This tests observed replay repeatability from equivalent cloned state, not solver correctness, initial simulation cache reset, baking or unrestricted dynamics. The synthetic stateful fixture confirms cumulative evaluation and differing replay results. Real dynamics fixtures remain a licensed acceptance task.

### Shared reviewed attached-resource allocation

A common external SDK factory interpreter now allocates detached tags and classic shaders from trusted local type/owner/argument policies, initializes and inserts them with native SDK calls, independently verifies collection membership and copied reviewed state, and journals the complete owner collection for snapshot rollback and save/reopen. The returned identity is the durable owner/factory/name locator; live SDK receivers are acquired through nested resource leases. Local policies can optionally link an attached resource to its owner and observe the resulting state. The synthetic tag/shader fixture covers validation, duplicate rejection, checkpoint restoration and rollback. No arbitrary plugin type ID or unreviewed allocation/deletion is accepted, and track/curve/key construction still uses the existing reviewed animation path.

The persistence regression now drives an admitted C++ setter through the actual DiscoverySession and typed wire adapter with synthetic transport, records its verified receipt, updates the same journal entry on subsequent writes and rejects mismatched reopened-document observations. README describes the OB03 path, local persistence policy and live-only resource leases. Licensed SDK execution of these new routes is still a separate gate.

### Generalized direct Python SDK call family

The reviewed signature compiler now generates individual direct identities for instance calls, static factories and constructors from local typed manifests. The existing owner dispatcher and transaction journal execute them. Native borrowed results can become live leases with getter-based re-resolution, including graph and other nested receiver types, while typed resource arguments are checked against the current scoped document. Native time, Maxon Id/NodePath and bounded array codecs support graph/evaluation signature shapes. Mutations require independent owner-relative observation, exact expected state and explicit transfer review for owned results; no raw native object is returned. The generalized path still needs real SDK graph and simulation policies, C++ constructor/factory generation and native verification. Synthetic conformance does not prove SDK coverage or license-host behavior.

Copied compound C++ reader arguments now share the generated dispatch adapter used for compiled setter families. Native graph calls can use resource-array getters and exact owner-relative graph precommit/postcommit checks through direct SDK signature identities. No new feature-specific catalog entry is introduced.

Opt-in graph and evaluation review manifests now use documented native SDK method signatures and the common direct-call family. The graph policy does not prescribe instance IDs or individual connection pairs. Local asset scope, current native port direction, same graph identity, native transactions and independent exact topology remain required. Document SetTime/ExecutePasses and borrowed cache observation form a direct execution path, not full solver/bake control; live native graph/cache and persistence behavior still require acceptance.

The native batch pipeline now includes exact static factory/Free signature hypotheses in its canonical discovery proposals, with detached RAII compile/link probes. A factory pair cannot enter copied-value reader or mutation dispatch automatically. This extends discovery and compilation, not licensed factory execution or universal ownership inference.

The direct-call family now reconciles exactly one verified owned object/material transfer against the previous native membership and stable ID table, retaining monotonic identities across rollback and checkpoint restoration. Reviewed reorder policies can preserve and remap the same membership only after exact topology prediction. Arbitrary resource deletion and reference remapping still require explicit ownership and dependency review.

### Superseding runtime direction: C++ only

The production target has exactly one SDK execution engine, the native C++ plugin. Ordinary Python may run external MCP, discovery/compiler tools and tests; it must not use the Cinema 4D Python SDK in the target execution path. The native-only local lab uses the existing managed signatures and dispatcher through an explicitly launched Commandline.exe plugin worker; document allocation, scene calls and response generation are owned by C++. Legacy Python SDK paths remain independent reference fixtures during migration. Do not expose unported save/reopen, preview, external-document, graph or solver semantics as native-only verified functionality. Port and verify native ownership, artifact persistence and general bindings before retiring reference code. No production authorization is added.

The native-only worker now ports the managed rollback observation, save/reopen and bounded Standard PNG artifact paths to C++ using the existing operation identities. The external client validates artifact receipts as ordinary bytes. This does not replace full external-document or arbitrary SDK state verification, nor establish licensed execution.
