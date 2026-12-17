# Cinema 4D native-only agent roadmap

The C++ plugin is the only SDK execution engine. External Python may handle discovery, generation, MCP and testing; it cannot call the Cinema 4D Python SDK. The older Python host implementations are available in Git history only. No capability is promoted from historical Python evidence.

See the [active implementation checklist](native-capability-todo.md) for offline work and current gaps. The milestone notes below describe the migration over time.

## Current implementation

- Native-only command-line worker with isolated owned document, correlated bounded native frames and the same four generic MCP tools.
- Existing generated C++ bindings and dispatch tables, typed signature transport, owner policy admission infrastructure and managed scene transactions.
- Native managed save/reopen, rollback observation and PNG preview implementation, subject to real SDK and licensed acceptance.
- SDK archive discovery, exact typed object/link evidence including static factory/release hypotheses, canonical Genome identities and distinct semantic admission gates.

## Remaining native work

1. Verify native worker startup, complete managed acceptance and persistence against an authorized installed host.
2. Extend the shared C++ binding grammar and owner admission to constructor/factory, owned and borrowed resource arguments/results, compound types and arrays. Make automatic discovery candidates executable only after explicit ownership, context and independent verification review.
3. Generalize durable document/object/material identities and scoped nested leases. Preserve expiration after writes. Port arbitrary external document load/edit, save and resume with exact identity remapping and independent readback.
4. Expose real Maxon graph receivers, node/port types, asset identifiers, typed values and native graph transaction semantics by canonical signatures; do not recreate a graph feature command vocabulary.
5. Expose documented simulation interfaces, time/evaluation contexts and cache resources through the same binding engine. Solver-specific control and baking depend on actual exposed SDK interfaces and verified behavior.
6. Restore staged job orchestration on native checkpoints; keep the MCP discovery/invocation surface unchanged.
7. Independently verify licensed cumulative scene, graph, simulation and document preservation conformance before production admission.

The managed runtime is a bounded subset, not UI parity or unrestricted SDK authority. The removal of legacy Python SDK code intentionally removes those unported execution routes rather than claiming native parity. Existing public API exposure remains subject to SDK availability, context, ownership and versioned evidence.

Native managed checkpoint resume is now wired to the existing native session ledger. The copied-state snapshot and saved document are checked on restart, preserving durable logical IDs and monotonic allocation sequence. Arbitrary external documents and unobserved graph/solver state are still outside the verified snapshot contract.

Local staged job orchestration now uses native managed checkpoint resume, existing capability IDs, result references, explicit cursor checks and immutable per-stage records. An interrupted stage requires explicit recovery from the prior verified artifact. Persistent jobs for arbitrary external documents, graphs and simulation require corresponding native state verification first.

The common native ABI and ownership primitives now support distinct textual IDs, resource references, Boolean/null/void values, typed owner-local leases and exact static factory transfer adapters. The remaining SDK-specific generated receiver integration and admission still require work; the resource fixture is not a licensed Maxon graph or simulation test.

Contextual acceptance candidates now invoke native timeline and evaluation methods directly and issue process-scoped read-only cache leases. The worker re-resolves the original cache owner on each access and invalidates leases before mutations. Evaluation prevents managed checkpoint publication until an independent observer can verify the relevant evaluated/solver state. Native SDK build and licensed runtime evidence remain distinct.

A native detached object factory/insert pair now exercises the shared typed lease and ownership transfer machinery with reviewed managed object types. Additional factory families and external document ownership remain open. The native worker independently rejects save after unverified evaluation; job controllers use an exclusive OS lock around advancement and recovery.

External document copy editing now has a separate native scope with name-independent traversal identities and independently reopened export verification for the supported authored properties. No source overwrite or synthetic renaming. This does not establish full external plugin, asset, topology, graph or simulation persistence equivalence.

Native graph inspection and Float64 input-port default edits now use actual Maxon node references, native transactions, post-commit verification and an external copy reopen journal. This is a bounded graph binding family rather than unrestricted graph editing or evaluation.

The graph family now includes guarded connection creation and reopen verification of edited wires. Graph topology creation/deletion and broader value codecs remain unadmitted.

The contextual factory surface now covers primitive, polygon, linear spline and standard material allocations and verified document transfers. It shares typed resource ownership rather than adding per-feature MCP tools; unrestricted allocation and plugin-specific initialization remain outside the reviewed contract.

External simulation control now admits sequential frame evaluation, authored/evaluated state separation and separately verified static polygonized exports. The external file is not overwritten. Solver-specific internal cache serialization, nondeterministic replay and full multi-frame baking still require licensed acceptance and independent observers.

Build gate: the previous CMake failure was for the incorrect plural `assets.framework`. The official 2027 SDK documents `asset.framework`; the build now checks that exact directory alongside `graph.framework` and `nodes.framework` and reports its installed framework inventory. Do not infer missing graph support from the earlier typo. Graph compilation and licensed acceptance remain distinct unverified evidence levels.

Graph construction candidates now include empty graph creation, native supported-asset discovery and direct AddChild with default arguments, scoped post-commit node leases and asset identity/version verification after reopen. Additional template arguments, nested group construction, deletions and general typed attributes remain outstanding.

External parameters now have common native description traversal and GeData read/write codecs, exact description path resolution and edited-value save/reopen verification. Custom data, resource links, arbitrary structural mutation and broader plugin side-effect verification still need native policy and evidence.

External authored-copy jobs now share the native stage controller and recovery lock, bind every checkpoint to its exact input and output bytes and native build identity, and require fresh process-scoped resource discovery. Solver state is not resumable; the checkpoint verifies the bounded external observer, not complete plugin-state equivalence.

Shared value codecs now include signed Int64 and resource arrays with exact framing, size validation and no integer-to-handle conversion. Native methods accepting collection arguments still need receiver-specific ownership and verification policies.

Graph deletion/grouping candidates now use the public Remove/MoveToGroup APIs and the shared resource array codec, with absence and membership readback and fresh leases. General nested topology edits and prior wire/default journal remapping remain incomplete. The SDK build identified a missing AssetDescription definition, addressed by the explicit assets header.

External structural editing now uses monotonic element IDs, plugin-registry-driven object/material allocation, verified insertion, detach and explicit free. Existing resource identities are not reassigned when hierarchy order changes. Full link remapping, detached-subtree edited journal remapping and other factory classes remain open.

The SDK build at 2928252 failed because the ocache header was unavailable; the native rigid-body tag path now uses the documented public trigidbody header and tag-specific PBD identifiers. Prior graph and factory builds through af1c149 passed; the corrected simulation build needs independent CI.

Cache-bearing save/reopen now has an explicit bounded rigid-body playback observer and separate artifact, checking cached tag identity and cache mode plus all-frame global transforms in a nonsequential order. It is terminal, separate from authored checkpoints, and requires licensed verification. Other solver families and full solver-state equivalence remain open.

The shared generated direct dispatch no longer filters object-compiled candidates through a fixed receiver list. Boolean, signed Int64 and Float32 copying use common ABI adaptation; only supported owner/context policies may admit a route. The native worker transport allows compiled reviewed discovery readers, not discovery writes. The native-only host embedding for independently observed generic reviews remains to be completed. No per-feature route expansion.

Managed native generated review installation now joins exact object/link evidence, the operator-selected manifest and compiled owner marker; no feature-specific route additions. The native worker journals verified setter/getter pairs and includes logical identities and typed values in the existing hash-bound snapshot, with save/reopen/resume verification. The current policy is bounded nonstructural static tagless leaves; generalized resource lifetimes, additional codecs, external discovery unification and licensed nonempty-manifest acceptance remain open.

The compiler now generates borrowed-result binding candidates from declared SDK class pointer signatures. Shared native lease storage supports move-only ownership, guarded one-time extraction, and owner/document scoped borrowed resolution. Managed detached factories use the common table rather than parallel owner fields. Automatic runtime lifetime policies for other resource families remain unimplemented; no per-feature admission added.

Generic reviewed copied-value reads accept bounded scalar/compound argument sequences, including exact signed Int64 decimal values. Authored GeData strings use a distinct validated UTF-8 wire tag; ASCII SDK paths/identifiers remain unchanged. Nonstructural mutation review and journal still cover the existing numeric setter families only.

Shared hierarchical membership paths now re-resolve borrowed list leases through live ancestor chains. Native nested shader insertion/navigation uses canonical signatures; authored snapshots include nested shader parent order, polygon topology and frozen transforms. Other SDK-owned resource families still require explicit reviewed resolvers.

A distinct flagged-link custom-data codec joins the common typed wire and GeData path. Ordered IDs, flags and metadata are copied and verified independently on reopen, with deletion guards for referenced resources. Full arbitrary custom containers and unrestricted link-list membership edits remain outside the verified scope.

Generated borrowed object bindings now use reviewed managed receiver/result families and live-tree identity resolution. Shared animation observation compares numeric key values, exact times, tangents and interpolation on save/reopen, with bounded counts. Nonnumeric animation data needs a typed observer; no handwritten animation invocation route added.

Generated material/BaseList2D managed resource resolution is installed through compiled review policies. Shared GeData observation handles bounded data-key payloads and recursively supported container/flagged link metadata. Unknown custom plugin values and unresolved links fail closed; structural edits to nonempty opaque entry data still require a reviewed codec.

The next architectural milestone is tracked in [public SDK parity](public-sdk-parity.md): systematic declaration/candidate evidence, one document owner, typed bulk and command families, graph/animation/asset/solver codecs and licensed creative acceptance. Combined managed contextual/generated sessions share the same worker, sequence and checkpoint guard. Full external/managed unification remains open.

Architecture decision: pursue user-accessible functional parity using documented public native SDK operations only, with no GUI automation or private interfaces. Prioritize empirical Maxon runtime reflection and registered command discovery, then typed public reflection/command/description-message invocation within the existing headless owner. Preserve generated C++ bindings for non-reflected APIs. Track each documented product feature against public native routes and independently verified headless outcomes; unresolved UI-only/private-only operations remain explicit gaps. See [native functional parity](public-sdk-parity.md).
