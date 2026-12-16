# Public SDK parity: one native execution architecture

The target is reachable **public** Cinema 4D functionality for a matching installation, not private C++ ABI calls or a claim that every GUI feature has a headless API.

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
