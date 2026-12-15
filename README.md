<div align="center">

# OmniBridge

**Native automation infrastructure for digital content creation applications**

*Discover the SDK. Compile typed capabilities. Route only verified operations. Execute inside the host.*

Cinema 4D first · Houdini planned · C++20 + Python · Evidence-gated development

[Architecture](#architecture) · [Current evidence](#implementation--evidence) · [Getting started](#getting-started) · [Roadmap](#roadmap)

[![Capability fixtures](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml)
[![Startup regression tests](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml)

</div>

> **Research preview, December 2026.** OmniBridge is a native SDK research and runtime laboratory, not a released production MCP server. PR #10 verified actual Cinema 4D 2027.1.1 headless native execution, authenticated RPC, MCP read/write and an editable 36-building city saved and reopened. PR #11 integrates composable scene operations and generic capability-ID discovery/invocation with the owner-thread control plane. The new integration requires fresh CI and authorized live acceptance; production routes, GUI execution and full coverage remain incomplete.

## Why OmniBridge?

Digital content creation (DCC) applications expose rich native SDKs, dynamic scene descriptions, plugin registries and command interfaces. A manually curated integration can cover common workflows but becomes difficult to maintain as applications evolve.

OmniBridge explores a different approach: use official native SDKs to discover and compile candidate capabilities, record precise verification evidence, and admit reviewed operations through a constrained runtime. The goal is to support agents and tools that need to interact with the actual application rather than depend on a fixed list of hand-authored commands.

The project is independent of Maxon and SideFX. It uses public, supported SDK interfaces and does not depend on private binary offsets, executable patching or licensing circumvention.

### Design principles

| Principle | Consequence |
| --- | --- |
| **Native first** | Use C++ SDK adapters where supported; Python orchestrates research, tests and control-plane fixtures. |
| **Evidence before exposure** | A discovered declaration, compiled wrapper, linked symbol and successful host operation are distinct facts. |
| **Explicit semantics** | Routes must have reviewed effects, typed contracts, permissions and compatible host context. |
| **Owner-thread execution** | Host scene objects never cross the worker boundary as raw pointers. |
| **Bounded mutations** | Compare-and-set, readback and undo where appropriate; ambiguous state is quarantined, not blindly retried. |
| **Version-aware growth** | Track SDK, host and binary identity; discover candidates again as SDK versions change. |

## Architecture

![System architecture: research and request planes, capability control plane and native host bridge](docs/architecture/01-system-architecture.svg)

[Edit the Excalidraw source](docs/architecture/01-system-architecture.excalidraw) · [View the diagram collection](docs/architecture/README.md)

The architecture separates the **offline discovery plane** from the **runtime request plane**. The research pipeline can produce more candidates than the runtime is allowed to execute. A capability registry describes what is known; a reviewed route defines what is actually permitted.

The diagrams show the original target architecture; their evidence annotations predate PR #10. The headless external MCP/RPC transport was live-verified in PR #10. PR #11 connects the isolated scene acceptance path to the linker and dispatcher, using explicitly scoped acceptance-only routes that never masquerade as production runtime verification. The Cinema 4D native module compiles against the real SDK; the Houdini adapter remains a future target.

### 1. SDK discovery and binding compiler

![SDK discovery and binding compiler: syntax inventory, dependency graph, candidate synthesis, compile gate and route review](docs/architecture/02-binding-pipeline.svg)

[Excalidraw source](docs/architecture/02-binding-pipeline.excalidraw)

The compiler research pipeline works against an official SDK archive, identified by version and content digest. It indexes C++ syntax, resolves include dependencies where possible, synthesizes constrained signatures, and checks generated wrappers using the actual native build configuration.

| Stage | Source | Output |
| --- | --- | --- |
| Syntax discovery | [research_sdk](research_sdk/) | Unpreprocessed header/declaration inventory |
| Dependency analysis | [dependency_engine](dependency_engine/) | Include graph, ambiguity and unresolved references |
| Compiler verification | [sdk_compiler](sdk_compiler/) | Real MSVC build context and signature checks |
| Reviewed binding generation | [binding_codegen](binding_codegen/) | Typed getter wrappers and compile/link evidence |
| Automatic candidate synthesis | [auto_discovery](auto_discovery/) | Class-scoped const getter candidates |
| Parameterized candidates | [parameter_synthesis](parameter_synthesis/) | Constrained typed parameter signatures |
| Canonical inventory | [capability_registry](capability_registry/) | Deduplicated capability identities and evidence levels |

A syntax-tree match is not proof of a callable C++ API. Preprocessor branches, templates, overloads, access control, lifetime constraints and host state require further verification. Clang semantic extraction remains incomplete; verified MSVC results are not affected by that separate limitation.

### 2. Application Genome and capability routing

![Capability dispatch: strict requests, reviewed policy routes, owner-thread execution and quarantine](docs/architecture/03-capability-dispatch.svg)

[Excalidraw source](docs/architecture/03-capability-dispatch.excalidraw)

The **Application Genome** is the proposed capability knowledge layer. Its implemented registry canonicalizes signatures, deduplicates research entries and tracks the evidence required for promotion.

The [registry](capability_registry/registry.py) distinguishes discovered, object-compiled and linked-export evidence. The [linker](capability_registry/linker.py) independently evaluates reviewed route objects, checking host and binary identity, session, effect, permission, owner-thread requirements and explicit semantic equivalence.

The strategy model defines deterministic precedence: generated C++ → dynamic parameter → reflection → registered command → composition. This is a selection policy, not a claim that all five strategies are connected to live handlers. The production linker still requires reviewed, runtime-verified routes. The isolated acceptance mode permits only separately scoped, disabled/unverified acceptance contracts in a trusted lab context; it cannot resolve them in production mode.

The [dispatcher](capability_registry/dispatcher.py) implements bounded JSON parsing, duplicate prevention, session and queue constraints, execution-time permission checks and result verification. It rejects unknown or unauthorized operations, and quarantines ambiguous mutation outcomes.

### 3. Genome-to-MCP integration (PR #11)

The current path is:

```mermaid
flowchart TD
    SDK[Official SDK] --> Inventory[Syntax inventory and binding research]
    Inventory --> Genome[Application Genome / canonical registry]
    Genome --> Catalog[Reviewed scene catalog]
    Agent[Agent] --> MCP[Generic MCP search / describe / invoke / batch]
    Catalog --> MCP
    MCP --> RPC[Authenticated localhost RPC]
    RPC --> Owner[Host owner-thread capability lookup]
    Catalog --> Owner
    Owner --> Linker[Capability linker: acceptance scope]
    Linker --> Dispatcher[Bounded dispatcher and verified response]
    Dispatcher --> Mailbox[Native command and mailbox]
    Mailbox --> Host[Cinema 4D C++ SDK]
```

- [Scene catalog](capability_registry/scene_catalog.py): stable semantic IDs, reviewed operation contracts, actual SDK syntax name evidence, separate Python host persistence dependencies; no production authorization.
- [Scene MCP](host/cinema4d/scene_mcp.py): `search_capabilities`, `describe_capability`, `invoke_capability`, and `invoke_batch` by ID. Strict input/output schemas are generated from the reviewed Genome wire contracts; no per-operation scene MCP endpoints remain. The bounded batch validates every call's schema and transaction-state transitions before execution, runs in order, stops on the first native or uncertain failure and reports per-call outcomes; it does not roll back prior writes.
- [Scene owner](host/cinema4d/scene_owner.py): resolves the authenticated frame's reviewed opcode to the canonical capability, passes through the linker and dispatcher on the host owner thread, validates the response and closes on uncertain failure. The fixture uses explicit fictional identity; the real lab uses the actual SDK digest, host version and plugin digest.
- Forty-seven reviewed capabilities cover null/cube/sphere/camera/light/extrude/bend creation, editable triangle meshes and linear splines with point and triangle editing and topology readback, local and world position, local rotation and scale, cube dimensions, reviewed scalar parameters, object inspection, explicit-count subtree deletion and unassigned material deletion and save/reopen. The scalar parameter catalog supports sphere radius (Float), segment count (Int32), camera focal length, light intensity and extrusion offset, with generated native selectors, owner/type checks and per-parameter bounds. Managed standard materials support creation, RGB color read/write and assignment through texture tags; separate typed identities prevent material/object confusion. The runtime verifies both editable object geometry and material links on save/reopen; it does not accept arbitrary SDK parameter IDs. Object identities are allocated from the monotonic request sequence, so deleted identities are never reused during a session. Deletion rejects non-leaf objects, verifies surviving hierarchy and independently verifies the document; general subtree deletion remains future work. A bounded native undo transaction covers the existing editable resource families: transforms, scalar/cube parameters, geometry, object/material creation, explicit-count subtree deletion and unassigned material deletion, material assignment/color, and scalar keyframes. Native undo entries use CHANGE_NOCHILDREN, NEWOBJ and DELETEOBJ, with a generated Genome policy and independent state comparison. Deletion of a node already changed or created in that same transaction is rejected; a rolled-back deletion restores the original identity. Save and rendering are excluded. New resource-transaction acceptance is pending real SDK and live testing. Scalar sphere-radius keyframes are authored and read at exact 24 fps frame times; saved tracks are independently checked. A bounded preview capability validates the native camera and invokes the trusted host renderer, then decodes the nonuniform PNG and checks its dimensions, CRC and fingerprint. Repeated previews render into fresh temporary files and replace the last verified artifact only after validation; MCP returns each image with verified dimensions and a bounded inline `image/png` content block over the authenticated transport. The live workflow publishes the latest PNG separately. The cumulative 147-request acceptance now checks two preview dimensions and invalid batch transaction preflight; live proof is pending. The compiler emits typed getter and setter dispatch from reviewed canonical signatures; vector bounds, scales and wire offsets are defined in the Genome and generate both JSON schemas and native codecs. Rotation uses bounded milliradians (±1000), scale uses positive thousandths (100–10000), and position uses bounded integer scene units. Out-of-contract values are rejected rather than rounded silently. The real SDK build regenerates native headers from the reviewed Genome, rejects checked-in drift before compiling, and fingerprints the catalog as a native cache input. Generated header drift and non-finite/readback failure tests are automatic. Production promotion, automatic bindings for other signature families, subtree deletion, GUI and broader modeling remain future work. The new scene route is acceptance-only. The live gate requires at least one successful independently checked execution of each reviewed capability, distinguishes rejected requests from successful calls, and binds the observations to the actual SDK, plugin, host and contract digests. These observations are not production authorization; an independent review and promotion decision remains required.

### 4. Native runtime and object ownership

![Native runtime: fixed messages, thread-safe mailbox, owner-thread callback, scoped handles and guarded writes](docs/architecture/04-native-runtime.svg)

[Excalidraw source](docs/architecture/04-native-runtime.excalidraw)

The native plugin deliberately isolates host-dependent operations behind bounded, command-scoped interfaces.

| Subsystem | Implementation |
| --- | --- |
| Lifetime and identity | [Scoped native handles](native/cinema4d/module_template/source/omni_cinema_handles.h) use scope, generation and slot identity; weak links are checked against document membership. |
| Scene traversal | [Bounded scene snapshot](native/cinema4d/module_template/source/omni_scene_snapshot.h) records hierarchy and truncation instead of returning unrestricted object graphs. |
| Parameters | [Description adapter](native/cinema4d/module_template/source/omni_cinema_parameters.h) preserves parameter IDs, metadata and supported tagged values. Editability metadata is a hint, not authorization. |
| Mutations | [Guarded scratch writes](native/cinema4d/module_template/source/omni_cinema_parameter_write.h) validate expected values, use undo and verify readback in isolated scratch documents. |
| Reflection | [Native reflection snapshot](native/cinema4d/module_template/source/omni_cinema_reflection.h) observes bounded member and function metadata; it does not invoke discovered functions. |
| Wire format | [OB01 scratch protocol](native/cinema4d/module_template/source/omni_scratch_wire.h) uses fixed little-endian frames with monotonic sequence and typed status. |
| Thread handoff | [Main-thread mailbox](native/cinema4d/module_template/source/omni_main_mailbox.h) uses bounded fixed-frame batches and explicit ticket/state transitions. |

The [scratch IPC harness](capability_registry/scratch_ipc.py) executes a trusted local compiled fixture subprocess. It is not an authenticated network endpoint. The Cinema 4D command, native smoke assertions and headless mailbox worker-to-owner execution were live verified in PR #10. The separate GUI CoreMessage event-delivery path remains unverified.

### 5. Verification and lifecycle

![CI lifecycle: fixture tests, signed SDK installation, native compile, host baseline, native assertions and cleanup](docs/architecture/05-validation-lifecycle.svg)

[Excalidraw source](docs/architecture/05-validation-lifecycle.excalidraw)

Verification is intentionally staged. Build success never substitutes for a real host result. A host baseline first creates an isolated cube, writes dimensions and verifies the result. Only after that succeeds does the native smoke launcher locate the plugin, invoke its command and require the expected verification markers. Asynchronous mailbox execution is tracked separately.

Licensed jobs use official vendor authentication interfaces and require an entitlement authorized for the selected host. They attempt appropriate release/logout cleanup and record its outcome. Hard runner termination can prevent cleanup; successful release is not proof that a device-bound trial may be moved.

## Implementation & evidence

The following results are observations from CI, not estimates of complete SDK coverage.

| Milestone | Evidence | Status |
| --- | --- | --- |
| Official Cinema 4D 2027.1.1 installer and SDK | Signed installer, bundled SDK and native target build | **Verified** |
| SDK syntax inventory | 2,777 files; 2,073 headers; 24 frameworks; 36,641 function-declarator syntax nodes | **Research evidence** |
| Reviewed typed native bindings | 11 compiled and linked exports | **Build verified** |
| Automatic const candidates | 11 compiled candidates | **Compile verified** |
| Parameterized candidate | 1 compiled candidate | **Compile verified** |
| Registry, dispatcher, scratch IPC and mailbox | 38 passing Python fixture tests and native mailbox fixture | **Fixture verified** |
| Cinema 4D host, protocol and MCP regression | 84 Python tests on the preceding PR #11 CI; new tests added in this integration | **Fixture baseline verified** |
| Maxon account operations | MX1 login, trial start, entitlement lookup, release and logout succeeded | **Observed** |
| Licensed Cinema 4D baseline | PR #10 stock cube readback and host identity | **Live verified** |
| Live native command and headless mailbox | PR #10 native assertions and owner-thread handoff | **Live verified; GUI pending** |
| Authenticated RPC and external MCP | PR #10 separate client process, authentication rejection, native read/write | **Live verified** |
| City regression | PR #10 36 editable buildings, saved and independently reopened | **Live verified** |
| Persistent scene and Genome routing | PR #11 thirty-five capabilities, generic discovery/invocation/batch, generated getter/setter dispatch, owner dispatcher; prior fixture/build baseline passed | **New integration CI/live pending** |
| Houdini adapter | Planned | **Not implemented** |

Counts refer to separate research cohorts and may overlap. Declaration nodes are not unique APIs; exported wrappers are not a remotely callable public ABI. No percentage of Cinema 4D feature coverage is asserted.

### Reproducible CI evidence

| Run | Observation |
| --- | --- |
| [Native SDK compilation and typed exports · #64](https://github.com/en0ma/Max/actions/runs/49308110582) | Real Windows SDK build and 11 linked reviewed exports |
| [Registry and mailbox fixtures](https://github.com/en0ma/Max/actions/runs/49308144941) | Native mailbox fixture and 38 Python tests |
| [Single-device trial evaluation](https://github.com/en0ma/Max/actions/runs/49317887974) | Native compile, trial start and release succeeded; host baseline failed |
| [Post-release entitlement audit](https://github.com/en0ma/Max/actions/runs/49326474599) | Trial entitlement remained visible; no matching commercial entitlement |
| [Consolidated licensing regression tests](https://github.com/en0ma/Max/actions/runs/49331924974) | 22 tests passed |
| [Latest direct-account evaluation](https://github.com/en0ma/Max/actions/runs/49330996404) | Native compile and MX1 login passed; c4dpy timed out after 180.08 seconds at a licensing prompt; release and logout returned success |

Additional evidence:

| Run | Observation |
| --- | --- |
| [PR #10 live acceptance](https://github.com/en0ma/Max/actions/runs/49543593736) | Cinema 4D 2027.1.1, native assertions, headless mailbox, RPC, MCP and editable city save/reopen passed |
| [PR #11 real SDK build and Genome discovery](https://github.com/en0ma/Max/actions/runs/49559533632) | Actual native compile/link and reviewed SDK syntax gate passed |
| [PR #11 artifact-cache cold build](https://github.com/en0ma/Max/actions/runs/49561749087) | SDK preflight completed successfully; cache-hit path still needs observation |

Account and release command success alone never establishes trial transfer eligibility. GUI CoreMessage and license release verification remain separate from the verified headless results.

## Getting started

### Prerequisites

- Python 3 and a C++20-capable compiler for credential-free fixtures.
- Windows x64, Visual Studio 2022 / MSVC and CMake for the Cinema 4D native build.
- An official supported Cinema 4D SDK archive (bundled with the tested installer or supplied through an official Maxon HTTPS URL).
- For live testing only: a dedicated trusted host with a valid license authorized for that device.

Clone this repository:

```bash
git clone https://github.com/en0ma/Max.git
cd Max
```

### Run credential-free regression tests

On a Unix-like environment with `g++` installed, reproduce the registry CI fixture:

```bash
mkdir -p build
g++ -std=c++20 -Wall -Wextra -Werror -pthread \
  -I native/cinema4d/module_template/source \
  tests/native/scratch_wire_host.cpp -o build/omni-scratch-host

g++ -std=c++20 -Wall -Wextra -Werror -pthread \
  -I native/cinema4d/module_template/source \
  tests/native/main_mailbox_test.cpp -o build/main-mailbox-test

./build/main-mailbox-test
OMNI_SCRATCH_HOST="$PWD/build/omni-scratch-host" \
  python3 -m unittest discover -s tests/capability_registry -t . -v
```

The licensing and startup suite uses fictional credentials and mocked processes; it does not contact Maxon or activate a license.

```bash
python -m unittest tests.cinema4d.test_license_lab \
  tests.cinema4d.test_trial_host \
  tests.cinema4d.test_direct_account -v
```

All regression tests live in [tests/](tests/). Every PR runs [capability registry fixtures](.github/workflows/capability-registry.yml), [host and MCP diagnostics](.github/workflows/headless-startup-tests.yml), and [actual SDK preflight](.github/workflows/local-cinema4d-build.yml). New tests are discovered automatically. The SDK preflight reuses an exact cached signed installer and compiled OmniBridge binary where possible, checks the SDK and plugin fingerprints, and rescans actual SDK discovery; a changed native input or runner triggers recompilation. Licensed live acceptance remains manual.

### Build the real native candidate

Open **Actions → [Cinema 4D native lab](https://github.com/en0ma/Max/actions/workflows/cinema4d-lab.yml)**. Enable the SDK compilation input for a manual build. The workflow verifies the signed installer, locates the SDK, configures the native module using the installed Windows toolchain, compiles the plugin and records wrapper evidence.

| Repository variable | Purpose |
| --- | --- |
| `C4D_PLUGIN_ID` | Vendor-assigned command plugin ID; lab defaults are experimental |
| `C4D_MESSAGE_ID` | Distinct message plugin ID |
| `C4D_MODULE_ID` | Owned reverse-domain module identifier |
| `C4D_SDK_URL` | Optional official HTTPS SDK archive when no SDK is bundled |
| `C4DPY_PATH` | Installed headless executable on a dedicated authorized host |
| `C4D_MODULE_PATH` | Locally built plugin directory for direct-account native testing |

CI uploads aggregate verification reports. The build workflow caches the signed downloadable installer and our compiled plugin for CI reuse, not credentials, licensing state or private syntax indexes.

### Live runtime workflows

| Workflow | Purpose |
| --- | --- |
| [Cinema 4D native lab](.github/workflows/cinema4d-lab.yml) | SDK acquisition, research, compilation and optional licensed host check |
| [Maxon licensed lab](.github/workflows/maxon-licensed-lab.yml) | Read-only entitlement audit or explicitly authorized commercial smoke |
| [Direct account](.github/workflows/direct-account.yml) | Mocked launcher tests and manual authorized self-hosted baseline/native probe |
| [Live direct native evaluation](.github/workflows/live-direct-native.yml) | Explicit manual Windows evaluation: compile first, direct login, native assertions, cleanup |
| [Trial evaluation](.github/workflows/maxon-trial-evaluation.yml) | Explicit single-device evaluation only |
| [Startup preflight](.github/workflows/startup-preflight.yml) | Unlicensed startup observation; no credential use |

For credentialed runs, configure `MAXON_EMAIL` and `MAXON_PASSWORD` as GitHub Actions secrets. Do not commit credentials or enter them in source files, command logs or reports. Direct account login passes credentials to the vendor process through documented command-line options; privileged local processes may be able to inspect these arguments. Use a dedicated trusted machine.

**Make the repository private before attaching a self-hosted runner.** Never run untrusted pull-request code on a machine with credentials, proprietary SDKs or a licensed host. Keep production plugin identifiers separate from experimental defaults. Only activate or assign licenses permitted on the chosen device.

### Canonical signature execution

The registry CLI emits a private Application Genome graph joining research observations to reviewed semantic contracts by exact signature ID. Generated operations have one canonical identity: four vector getters, three transform setters with readback, three Int32 getters, four Float/Matrix reads, two parameterized typed BaseContainer getters and three borrowed hierarchy reference getters. Matrix reads return all 12 binary64 components. Parameterized reads resolve reviewed scalar selectors to SDK IDs, validate receiver and stored data types, and pass a fixed invalid fallback sentinel; absent storage is rejected rather than masked. They do not replace dynamic GetParameter/SetParameter. Borrowed hierarchy pointers are translated to existing managed object IDs (empty for absent or internal root), never exposed as addresses. The 147-call composition exercises all 47 contracts through the same four MCP endpoints. Research observations do not authorize execution; all routes remain acceptance-only. General parameterized methods, other resource ownership families and production promotion remain incomplete.

### Dynamic parameter execution

The reviewed cube-vector and scalar GetParameter/SetParameter paths use the dynamic-parameter linker strategy. On the owner thread, each invocation resolves the exact visible single-level DescID from the current SDK description, rejects duplicate or incomplete metadata, checks the native value type before mutation, and honors explicit editing denials. The discovery operation lists the reviewed scalar selectors actually present on a managed object and their editing metadata; it does not expose arbitrary IDs or authorize unknown parameters. The host independently enumerates the description and checks scalar results. All routes remain isolated and acceptance-only.

### Reviewed capability compositions

The private Genome also contains compiled composition recipes. The MCP catalog exposes two reusable capabilities, inspect_transform and set_transform, built from three existing canonical native operations each. Input fields and outputs are checked against their dependency contracts; all expanded frames, transaction transitions and request budgets are preflighted before execution. Write compositions require an active transaction and do not implicitly commit, retry or roll back on failure. Both single invocation and batch use the same preparation and execution path. The session reserves sufficient requests for transaction cleanup and final save. The 147-call conformance fixture exercises both recipes; they add no native opcodes and are distinct from the 47 native capability evidence rows. Production authorization remains disabled.

### Managed resource deletion

The leaf-only API is replaced by delete_object with an explicit expected subtree count. The native owner validates all descendants and conflicting undo records before mutation, then removes leaves in child-first order so undo can restore parents before children. The isolated host checks the complete remaining scene and independently compares rollback state. Unassigned standard materials can be deleted with undo; material deletion rejects existing texture-tag references and prior edits in the active transaction. These are bounded isolated operations, not general resource lifetime or ownership compilation.

## Repository map

```text
Max/
├── research_sdk/          SDK syntax inventory
├── dependency_engine/     Include and dependency analysis
├── sdk_compiler/          Native compiler verification
├── binding_codegen/       Reviewed typed wrapper generation
├── auto_discovery/        Automatic constrained candidate synthesis
├── parameter_synthesis/   Parameterized signature research
├── capability_registry/   Evidence, routing, dispatcher, scratch IPC
├── native/cinema4d/        Native C++ module template and adapters
├── host/cinema4d/          Host launchers, RPC, MCP, scene owner bridge
├── tests/                  Centralized Python and native C++ regression suites
├── .github/workflows/      CI and explicit live evaluation workflows
└── docs/
    ├── architecture/      Editable Excalidraw diagrams + SVG previews
    └── live-runtime-handoff.md
```

This is the primary GitHub implementation. Earlier downloadable R001–R003 prototypes are historical snapshots and are not individually imported.

## Safety and trust boundaries

- **SDK inventory is not an invocation allowlist.** Runtime admission needs a reviewed contract and compatible host context.
- **Pointers stay local.** Opaque handles are scoped, invalidated and checked against the owning document. The scratch wire is not a generic SDK-pointer RPC.
- **Mutations are verified.** Scratch writes validate preconditions and readback, use undo where supported and report uncertainty rather than retry automatically.
- **Evidence is bounded.** Research snapshots have capacity limits and report truncation; aggregate counts are not coverage claims.
- **Licensing is separate.** Use official mechanisms and authorized entitlements. No trial resets, device spoofing or binary modifications.
- **Publication is controlled.** Do not commit credentials, vendor binaries or restricted SDK-derived artifacts to source control. CI caches the signed downloadable installer and our build output separately from the repository.

## Roadmap

| Stage | Deliverable | State |
| --- | --- | --- |
| R1 — SDK research | Syntax inventory, dependency graph, compiler checks | Implemented; semantic extraction incomplete |
| R2 — Native kernel | Scoped handles, observation, scratch mutations, wire and mailbox | Headless baseline live verified |
| R3 — Capability control | Registry, reviewed routing, bounded dispatcher | Fixture verified; isolated scene integration added, CI/live pending |
| R4 — Live host | Licensed baseline, plugin load, native assertions, actual event callback | Headless verified; GUI callback pending |
| R5 — Integrated transport | Authenticated local RPC, explicit tool schemas, MCP server and client integration | PR #10 live verified; generic capability-ID path added in PR #11 |
| R6 — Expanding coverage | Persistent scene, general binding/schema generation, broader types/lifetimes, command and parameter adapters, GUI | Started; live scene acceptance and production promotion pending |
| R7 — Multi-host | Houdini adapter and host-independent conformance suite | Planned |

Full application parity is the long-term research objective, not a current release claim. The next acceptance gate is a fresh authorized live run of the existing city and the ten-object scene composed through generic MCP capability IDs, including editable geometry, transforms, deletion and stale-identity rejection, with every native request routed by the owner dispatcher. Then expand the binding and schema compiler and promote only independently verified routes.

## Documentation and contribution

- [Architecture diagram collection](docs/architecture/README.md) — five editable Excalidraw drawings and matched SVG previews.
- [Runtime handoff](docs/live-runtime-handoff.md) — experiment history and workflow boundaries.
- [Pull requests](https://github.com/en0ma/Max/pulls) — implementation and experimental history.
- [GitHub Actions](https://github.com/en0ma/Max/actions) — reproducible evidence.

Changes to bindings should identify the SDK version, scope and type/lifetime contract; add a credential-free fixture; and keep compile, link and live verification results distinct. Do not introduce an automatically authorized route from discovered SDK metadata.

Cinema 4D and Houdini are products of their respective owners. Vendor SDKs and applications remain subject to their own licenses. This repository does not grant a license to those products.

---

<div align="center">

**OmniBridge** · Discover carefully. Verify explicitly. Execute natively.

</div>

### Integrated Genome contracts

The value binding compiler derives its reviewed getter signatures directly from the scene catalog, eliminating a duplicate signature list. The private Genome includes explicit parameter nodes, native-signature and composition-dependency edges, and scoped resource-lifetime policies. Dynamic discovery includes the reviewed cube vector and scalar fields. The composition engine supports typed forward dependencies on deterministic allocated object identities, with all native frames preflighted; create_transformed_cube uses that mechanism. Material references may be detached with expected identity and transaction rollback. The 147-request acceptance fixture covers these paths; this is not SDK-wide arbitrary invocation or complete production runtime verification.

### SDK lexical semantics and wider compiler candidates

The SDK inventory now records qualified type declarations, declared inheritance/aliases, method return and parameter spelling, qualifiers and conservative ownership hints. The private Genome includes the lexical SDK graph; these observations are not resolved ABI declarations or ownership grants. Automatic compile-only candidates now include const Vector/Matrix reference returns copied immediately and parameterized Matrix value/const-reference arguments. Runtime authorization remains restricted to reviewed contracts. Use the registry CLI with the same-run syntax index (or --syntax-index) to include these observations.

### Complete reviewed description paths

Dynamic description matching compares all levels (up to sixteen) of a reviewed path, including data types and explicit creator constraints, and copies the actual resolved SDK DescID. Strict Boolean set/get operations are available for cube fillet, with independent host readback and rollback checks. The 165-request fixture now covers 49 native contracts and four compositions. Nested path matching is tested in a portable native fixture; new nested SDK parameters still need reviewed selectors and licensed evidence.

### Typed DAG composition execution

Reviewed recipes compile a topologically ordered dependency graph, flatten nested compositions, select Boolean input-controlled branches, and use actual verified native results for dataflow. All static fields, known frames and the complete selected request budget are checked before execution. Dependent arguments are validated before their consuming operation. Write recipes require an active transaction; failure stops the plan without automatic retry or commit. The nested cube recipe replaces the old position-only recipe, and copy_position demonstrates read-to-write dataflow. The 165-request fixture exercises both conditional branches. Arbitrary user-supplied plans and result-dependent branching are not authorized.

### Overlapping resource undo journal

The owner records CHANGE, NEWOBJ and DELETEOBJ as distinct ordered lifetime events. Existing objects can be edited then deleted, and new objects/materials can be created then deleted in a transaction; a material can be deleted after detaching its last managed reference. Subtree preflight and independent host rollback checks remain mandatory. A portable journal fixture tests state transitions; the 173-request scene fixture covers the overlap cases. This does not establish arbitrary SDK resource ownership or actual host undo behavior until licensed acceptance passes.
