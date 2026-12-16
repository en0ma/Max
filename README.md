<div align="center">

# OmniBridge

**Native Cinema 4D execution infrastructure for AI agents**

*Discover native signatures. Generate typed bindings. Execute reviewed SDK methods directly inside the host.*

Cinema 4D · C++20 + Python · Headless SDK execution · Evidence-gated development

[Architecture](#architecture) · [Current evidence](#implementation--evidence) · [Getting started](#getting-started) · [Roadmap](#roadmap)

[![Capability fixtures](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml)
[![Startup regression tests](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml)

</div>

> **Research preview, December 2026.** OmniBridge is a native SDK research and runtime laboratory, not a released production MCP server. PR #10 verified actual Cinema 4D 2027.1.1 headless native execution, authenticated RPC, MCP read/write and an editable 36-building city saved and reopened. PR #11 integrates composable scene operations and generic capability-ID discovery/invocation with the owner-thread control plane. The new integration requires fresh CI and authorized live acceptance; production routes and full coverage remain incomplete.

## Why OmniBridge?

Cinema 4D exposes a rich native SDK, dynamic scene descriptions, plugin registries and command interfaces. A manually curated integration can cover common workflows but cannot scale to the breadth of complex professional Cinema 4D workflows.

OmniBridge explores a different approach: use official native SDKs to discover and compile candidate capabilities, record precise verification evidence, and admit reviewed operations through a constrained runtime. The goal is to support agents and tools that need to interact with the actual application rather than depend on a fixed list of hand-authored commands.

The project is independent of Maxon. It uses public, supported SDK interfaces and does not depend on private binary offsets, executable patching or licensing circumvention.

### Design principles

| Principle | Consequence |
| --- | --- |
| **Native first** | A native SDK signature or property is the agent's primary unit of execution; generate binding families rather than inventing feature-specific commands. The target runtime executes exclusively through the compiled C++ plugin. Legacy Python SDK paths are reference/acceptance fixtures during migration. |
| **Evidence before exposure** | A discovered declaration, compiled wrapper, linked symbol and successful host operation are distinct facts. |
| **Explicit semantics** | Routes must have reviewed effects, typed contracts, permissions and compatible host context. |
| **Owner-thread execution** | Host scene objects never cross the worker boundary as raw pointers. |
| **Bounded mutations** | Compare-and-set, readback and undo where appropriate; ambiguous state is quarantined, not blindly retried. |
| **Version-aware growth** | Track SDK, host and binary identity; discover candidates again as SDK versions change. |

## Architecture

![System architecture: research and request planes, capability control plane and native host bridge](docs/architecture/01-system-architecture.svg)

[Edit the Excalidraw source](docs/architecture/01-system-architecture.excalidraw) · [View the diagram collection](docs/architecture/README.md)

The architecture separates the **offline discovery plane** from the **runtime request plane**. The research pipeline can produce more candidates than the runtime is allowed to execute. A capability registry describes what is known; a reviewed route defines what is actually permitted.

The diagrams show the original target architecture; their evidence annotations predate PR #10. The headless external MCP/RPC transport was live-verified in PR #10. PR #11 connects the isolated scene acceptance path to the linker and dispatcher, using explicitly scoped acceptance-only routes that never masquerade as production runtime verification. The Cinema 4D native module compiles against the real SDK. Cinema 4D is the sole supported and planned host. The target is an SDK-native agent execution engine, not desktop automation.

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
| Automatic candidate synthesis | [auto_discovery](auto_discovery/) | Cinema-framework public const getter candidates |
| Full supported-signature schema synthesis | [binding_discovery](capability_registry/binding_discovery.py) | Automatically generated typed binding proposals joined to canonical SDK signature IDs |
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

### 3. Native-first Genome-to-MCP integration (PR #11)

The architectural unit is a **native SDK signature**, not a custom creative command. The agent discovers and invokes the signature ID itself. The registry uses the term capability for an executable identity; it does not imply another feature adapter or nested method selector.

For the external editor, `sdk.object.SetName`, `sdk.point.SetPoint` and `sdk.polygon.SetPolygon` are native signature routes. The two former generic method-wrapper contracts and five redundant point/polygon/rename aliases have been removed. Native description properties retain exact receiver/path identities and use a shared typed property binding. Scoped resource identities, snapshots, transaction readback and job persistence remain execution infrastructure. Multi-step operations retained during migration are compositions or runtime operations, not the primary mechanism for exposing SDK coverage.

A trusted local embedding can declare additional reviewed Python SDK reader signatures and nonstructural setter signatures paired with independent reader IDs. [The manifest compiler](capability_registry/sdk_readers.py) generates their exact schemas and individual permissioned routes; [the interpreter](host/cinema4d/sdk_methods.py) resolves native receivers, codecs and calls. [The durable job engine](host/cinema4d/agent_jobs.py) fingerprints the complete installed route manifest and verifies saved state. No new method-specific tool or dispatch handler is necessary within the supported families. The agent cannot install the trusted policy itself.

The C++ discovery pipeline generates typed wrappers and dispatch tables from the actual archive. Compile/link evidence and semantic admission are separate. OB03 supports copied scalar, vector and matrix arguments; reviewed object readers and paired nonstructural setters can join the managed catalog through an installed binary-bound owner policy. New setter persistence requires a document-relative observer installed with `PersistencePolicy`; the journal verifies the actual reopened document before publishing a checkpoint. Arbitrary SDK ownership transfer, topology-changing native calls, general complex types and licensed host verification remain open.

The existing managed C++ path is:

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
- 50 reviewed native capabilities and five compositions cover primitive allocation, editable triangle meshes and linear splines, transforms and matrices, scalar/vector/Boolean parameters, standard materials, keyframes, guarded subtree deletion, unassigned material deletion, save/reopen and repeatable verified PNG previews. The 182-request acceptance fixture includes typed parameter discovery, nested compositions, both Boolean branch choices, actual result dataflow, reference detachment, overlapping resource undo and independent restoration checks. Native calls use scoped monotonic identities and bounded codecs. The real SDK build regenerates headers and rejects checked-in drift. Each reviewed primitive must have an independently verified successful execution before licensed acceptance can pass; fixture and compiler results are not production authorization.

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

The [scratch IPC harness](capability_registry/scratch_ipc.py) executes a trusted local compiled fixture subprocess. It is not an authenticated network endpoint. The Cinema 4D command, native smoke assertions and headless mailbox worker-to-owner execution were live verified in PR #10. The production owner-thread service must not depend on interactive event delivery.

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
| Live native command and headless mailbox | PR #10 native assertions and owner-thread handoff | **Live verified** |
| Authenticated RPC and external MCP | PR #10 separate client process, authentication rejection, native read/write | **Live verified** |
| City regression | PR #10 36 editable buildings, saved and independently reopened | **Live verified** |
| Persistent scene and Genome routing | PR #11 thirty-five capabilities, generic discovery/invocation/batch, generated getter/setter dispatch, owner dispatcher; prior fixture/build baseline passed | **New integration CI/live pending** |
| External editor and complex scene conformance | 56 external acceptance-only operations; 50 native primitives and five compositions in the separate managed catalog | **Fixture/build baseline; licensed acceptance pending** |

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

Account and release command success alone never establishes trial transfer eligibility. License release verification remains separate from the verified headless results.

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

### Current Genome, compiler and runtime contracts

- The SDK inventory preserves lexical types, inheritance, aliases, method shapes, parameter/return type edges and conservative ownership hypotheses. The private Genome joins exact canonical research signatures to reviewed capabilities and lexical declaration matches. It preserves evidence provenance; syntax is not resolved C++ ABI or ownership proof.
- Automatic compile-only candidates span simple public const methods across Cinema framework classes; core classes are prioritized, not allowlisted. Supported value codecs include signed/unsigned integers, Boolean, floating-point, vectors, matrices, and immediate copies of const vector/matrix references. Parameterized candidates include Matrix inputs. Only the 19 explicitly reviewed generated native routes are executable in the isolated lab.
- Live dynamic descriptions resolve the complete reviewed path (up to 16 levels), validate visible metadata, types and editability, and support scalar, vector and Boolean codecs. Unknown selectors are not executable. Nested path matching is fixture-tested; nested real SDK parameters still require review and live verification.
- Five typed DAG compositions compile reviewed dependencies, flatten nesting, select Boolean input-controlled branches and pass verified results to subsequent operations. Static fields, known frames and selected request budgets are preflighted; dependent fields are checked before use. Writes require an active transaction; verified Boolean results may also guard steps; preflight reserves the worst-case branch budget. Arbitrary caller-authored plans are not enabled.
- Guarded resource deletion validates expected subtree counts, uses child-first removal and rejects referenced materials. The undo journal records distinct change/create/delete lifetime events; it supports overlapping edits and deletion within the reviewed object/material domain. Independent host rollback must restore the full tracked state. Arbitrary SDK ownership and native undo beyond the reviewed domain remain unverified.

The registry CLI emits the private graph and an aggregate public summary; real SDK CI generates the graph from the same-run index. Production routes remain disabled.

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

**Mission:** enable AI agents to create, inspect, iterate on and finish complex, editable, production-quality Cinema 4D scenes using the official SDK and a small generic tool surface. Success is measured by completed workflows and verified native artifacts, not a growing count of manually authored commands.

| Stage | Deliverable | State |
| --- | --- | --- |
| R1 — SDK research | Syntax inventory, compiler-resolved semantics, dependency and ownership evidence | Implemented in part; general semantic and lifetime coverage incomplete |
| R2 — Native kernel | Scoped handles, owner-thread execution, persistent transactions and resource lifetimes | Headless baseline live verified; expanded runtime requires licensed evidence |
| R3 — Capability control | Canonical Genome, generated contracts, typed routing, permissions and bounded dispatcher | Fixture/build verified; unify the managed and external catalogs |
| R4 — Live host | Authorized Cinema 4D 2027.1.1 execution and independently verified artifact round trips | PR #10 live verified; cumulative PR #11 acceptance pending |
| R5 — Agent execution | Generic discovery, typed invocation, composition, sessions, observations and visual feedback | Initial implementation; long-running agent jobs and recovery pending |
| R6 — Creative SDK coverage | General binding generation plus reviewed geometry, modeling, MoGraph, simulation, materials, animation, rendering and assets | Partial; expand by workflow and signature family |
| R7 — Complex scene conformance | Repeatable multi-stage creation and revision of product, motion, environment and character scenes | Planned |
| R8 — Production readiness | Unified authenticated runtime, licensed route evidence, scoped approvals, fault recovery, budgets and performance | Approval infrastructure implemented; deployment pending |

The next gate is authorized live acceptance of the existing 182-request managed scene suite and external editing, multi-document, transport and asset conformance. Then prioritize the architectural bottlenecks that prevent complex agent workflows: unify capability discovery and execution, make sessions resumable across many bounded batches, expand generated bindings and typed resource lifetimes, implement structured scene/evaluation observations, and exercise integrated workflows rather than isolated API calls. Production exposure remains evidence-gated.

See the [Cinema 4D agent execution roadmap](docs/cinema4d-agent-roadmap.md) for target architecture, coverage, benchmark scenes and release gates. Full creative parity remains a long-term goal, not a claim of existing coverage.

## Documentation and contribution

- [Architecture diagram collection](docs/architecture/README.md) — five editable Excalidraw drawings and matched SVG previews.
- [Runtime handoff](docs/live-runtime-handoff.md) — experiment history and workflow boundaries.
- [Pull requests](https://github.com/en0ma/Max/pulls) — implementation and experimental history.
- [GitHub Actions](https://github.com/en0ma/Max/actions) — reproducible evidence.

Changes to bindings should identify the SDK version, scope and type/lifetime contract; add a credential-free fixture; and keep compile, link and live verification results distinct. Do not introduce an automatically authorized route from discovered SDK metadata.

Cinema 4D is a Maxon product. Vendor SDKs and applications remain subject to their own licenses. This repository does not grant a license to those products.

---

<div align="center">

**OmniBridge** · Discover carefully. Verify explicitly. Execute natively.

</div>


Reviewed object, mesh, spline, material and texture-tag factories now use generated compiler-checked ownership contracts and move-only detached-resource guards. They transfer ownership at SDK insertion, release detached allocations on early failures, and record lifetime policy in the Genome. Actual SDK insertion/undo behavior still requires licensed evidence.

The Genome imports compiler-resolved declarations and base classes from successful selected-class Clang translation-unit scans, using a hashed private evidence artifact. Exact public method spelling matches link to canonical signatures without granting runtime access; absent compiler evidence remains explicitly unavailable. This complements MSVC's exact signature compilation, not full SDK-wide compiler resolution.

The compile-only parameterized candidate pipeline now also synthesizes mutable void setters for supported scalar/vector/matrix argument signatures. Candidate reports track read and mutation compilation separately and require reviewed mutation policy, undo and independent readback before execution. No newly discovered setters are linked into the runtime.

Cube dimension get/set additionally complete the real two-level XYZ vector paths through the Cinema 4D description API, verify each completed native ID and compare component values to the whole vector before and after writes. The independent Python host reads the same nested parameters directly. Existing cube conformance requests now exercise this path when licensed acceptance runs; fixture and compile evidence do not constitute live verification.

### Managed session lifecycle

The owner-thread native carrier maintains separate bounded document/nonce/sequence/undo slots (32 lifetime sessions per process). The trusted local SceneSessions API supports up to eight concurrently managed documents, explicit save/checkpoint, retirement and verified resumption of its own saved scenes with a fresh session identity and continued resource sequence. The request capacity is 1024, independent of the 182-call fixture. Checkpoint metadata binds the SDK/build/binary, contract digest and saved file hash and verifies independently observed state on load. This is an embedding API, not a multi-client network service or arbitrary third-party document importer. Licensed integration remains required.

### Reviewed invocation and production approval

The Cinema command adapter wraps locally installed numeric command contracts with owner-thread/active-document/name/enabled checks and independent before/after verification. The native reflection template matches an exact static pure scalar function ID, enclosing container, parameter ABI types/flags and unique overload before typed invocation; instance and non-scalar invocation are not supported and the first reviewed const-instance metadata contract is registered for isolated acceptance. The production runtime constructs routes only from HMAC-authenticated, expiring local approvals bound to installed contract hashes, SDK/build/binary identity and independent licensed route evidence. No approvals or production routes are shipped; the existing acceptance-only broker is not promoted.

The trusted local session manager also binds the existing four generic MCP tools to a selected session and its current sequence/namespace. Session descriptions enumerate remapped object and material identities after resumption. The authorized live acceptance path now runs a separate interleaved-document, isolated undo and checkpoint/resume conformance check before the original 182-call suite. Production approvals explicitly bind context and permission requirements as well as contract hashes.

### Authenticated managed session transport

The isolated loopback broker provisions one-use 256-bit connection tokens scoped to an existing managed document. Bounded client workers exchange native frames and preview bytes; a trusted owner-thread pump executes requests. Disconnects never replay calls or release ownership automatically. The registered OmniBridge command carrier uses the reviewed command handler with independent challenge/receipt validation. The broker is not a public network service and does not grant production permissions.

### External Cinema 4D files

Trusted local `.c4d` files can be loaded for bounded hierarchy/material/tag/track inventory without joining the editable scene runtime. The first editable import subset is 24-fps static null/cube/sphere hierarchies with reviewed numeric bounds, no materials, animation, custom user data or unsupported tags. Adoption wraps the loaded copy in a managed root, assigns new scoped identities, retains original names and source hash, verifies world transforms, and never overwrites the original file. Other documents remain inspectable; arbitrary plugin, animation, material and geometry editing is not authorized. The licensed conformance path now creates a separate external file, imports, edits and checkpoints it, and verifies its source hash is unchanged.

### Concrete reflected SDK member

The reviewed `verify_reflection_invocation` capability uses the actual SDK `maxon::reflection::Function::IsPure() const` member, selected by enclosing interface, simple name, const-instance kind, exact Bool return and zero explicit parameters. The receiver is the borrowed SDK metadata instance; reflected invocation is compared with its direct SDK call. The 182-request acceptance fixture now requires this operation. Missing or ambiguous reflection metadata is rejected, never substituted by a direct-call fallback. Licensed evidence is still required.

The authorized managed-session conformance path additionally exercises the actual loopback broker with two client threads, independent object creation/readback, save/checkpoint/retirement and credential replay rejection. The same test runs against the fixture owner in CI.

### Document-preserving external editor

For external files beyond the isolated native scene subset, use the trusted owner-thread `SceneSessions.open_external_editor` API. The SDK-loaded document is kept intact: no managed root, synthetic names, frame-rate conversion or reconstruction. It exposes a separate acceptance-only catalog through the same four generic MCP tools. Floating-point transforms and names, mesh/spline point edits, triangle/quad polygon edits, standard material color and locally reviewed typed description parameters work without discarding unknown objects or tags. Writes require a whole-document snapshot transaction, and save/reopen checks observed hierarchy and edited values. Existing animation is preserved, and exact existing reviewed scalar animation keys can be edited at the document's original FPS. Other animated-resource writes and arbitrary unreviewed plugin mutations are rejected. External asset packaging, arbitrary plugin serialization fidelity and licensed verification are not established. Headless SDK execution is the core path.

The external editor regression covers mixed unknown/plugin nodes, animated nodes, quad meshes and standard materials at 30 fps, including whole-document rollback and separate-copy save. Reflection syntax evidence is scoped to the actual core.framework reflection header instead of the unrelated Cinema header set.

The licensed acceptance workflow includes a separate 30-fps mixed document with a quad mesh, material and animated sphere, and exercises point/color/keyframe edits, snapshot rollback, save/reopen and source-file integrity. These are new conformance requirements, not claims of a completed live run.

External hierarchy editing now uses stable monotonic session identities independent of traversal order. Static branches can be reparented with world-transform readback; static tagless leaves can be duplicated or explicitly deleted, with whole-document rollback and stale-ID rejection. Unknown plugin reference effects are not certified. IDs created in rolled-back transactions are not reused.

Additional external SDK operations cover bounded tagless polygon mesh replacement/resizing, n-gon grouping inspection, existing UVW tag corner editing, classic shader-tree inspection, active render dimensions and reviewed scalar track/key creation with interpolation. The previously compiled GetMembers traversal remains a native compile requirement, but is not demanded as a lexical hint because the SDK syntax inventory does not recognize that declaration. The reflected member itself still requires IsPure/Invoke syntax and actual native compile/live verification.

External material and asset operations now include classic shader inventory, existing bitmap shader reassignment to trusted locally provisioned assets, Standard/Redshift node inventory, and numeric node default edits via locally reviewed node/port contracts. Plugin description discovery enumerates visible path metadata without calling arbitrary getters; custom typed parameter rules must be supplied by the trusted embedding. The asset API resolves references without dialogs and can package a separate project through the SDK, verifying file hashes, reopened observed structure and resolved assets. Node graph connection editing and plugin-specific resource allocation remain unverified.

The animation adapter supports reviewed relative-position X/Y/Z component keys using actual completed two-level description IDs. Rotation/scale vector synchronization remains separate. The hierarchy/mesh fixture covers stale identities, rollback without ID reuse, mesh resizing and render resolution restoration.

The editor includes deterministic quad triangulation for tagless non-n-gon meshes. The expanded real-host conformance scenario now checks reparent/clone/delete, triangulation, existing UVW edits, new scalar keys and interpolation, render dimensions, rollback and separate-copy save. SDK asset package artifact hashing is bounded. Native and licensed execution still require fresh evidence.

Subtree clone/delete now use a trusted reference-integrity policy with SDK AliasTrans for clone links, expected subtree counts, stable identities and independent policy postconditions. Locally reviewed object factories allocate only an explicitly installed type and verify insertion. Synchronized XYZ transform-channel animation and manual spline tangents are available under the external snapshot transaction. UV-aware triangulation remaps a sole UVW tag; other topology-dependent tags remain rejected. No universal plugin ownership or link inference is claimed.

External editing adds a native untriangulate-to-n-gon operation with expected-count and grouping readback, reviewed graph topology recipes for adding/removing nodes and replacing input connections under graph transactions, strict packaged file containment checks, reviewed render engine/multipass/range settings and bounded independent Standard PNG frame sequences. Graph recipes must supply exact before/after node and edge inventories. Packaging rejects unresolved or non-local paths even if the SDK finds them. Actual multipass layer export, arbitrary node graphs, general plugin ownership and licensed host verification remain outstanding.

Snapshot observations now include supported value-track keys and spline tangents, UVW fingerprints, n-gon groups and render size/engine state. A separate bounded multipass export uses the installed reviewed Standard or configured Redshift engine on a document clone and verifies PNG dimensions and hashes for returned image layers. Redshift requires a compatible existing video-post configuration; no renderer plugin is silently installed or removed. The mixed-document licensed scenario also checks UV-aware triangulation and synchronized rotation/scale keys.

Licensed external conformance includes a generated PNG texture, an actual bitmap shader/material assignment and a separate packaged project whose resolved assets must remain within the package and contain the original texture hash. This gate has not yet been run on a licensed host. Graph rollback records pre-transaction topology, and direct polygon editing rejects existing n-gons. Fixture tests verify locally reviewed object allocation, unregistered factory rejection and stable handles across rollback.

The Genome now publishes a unified operational inventory of managed, composition and external contracts. External MCP invocation uses the same reviewed Linker/Dispatcher as managed native requests, with an explicit reviewed Python SDK strategy, bounded message limits and an independently verified rollback recovery route. The catalog is not authorization; same-name contracts are not automatically equivalent.

The local agent job service supports staged external-document workflows with typed capability IDs, prior-result references, bounded transaction stages, verified immutable checkpoints and persistent progress. Interrupted stages are never automatically retried; explicit recovery verifies the previous checkpoint before resuming. Session-scoped object IDs survive checkpoint restore. Each stage has a fresh bounded dispatcher. No production or network job endpoint is enabled.

Agent observations include paginated scene search and bounded evaluated geometry fingerprints/counts/local bounds on a disposable document clone. The compiler candidate grammar supports scalar const references and six-argument signatures, without authorizing discovered candidates. Fixture tests cover the observation and candidate emission paths; native host cache behavior still requires licensed evidence.

Blank Cinema 4D documents can use the same external editor and staged job engine as imported documents. Reviewed primitive/camera/light/generator factories enable a small from-scratch agent-job conformance workflow, with persisted result references and evaluated geometry after resumption. The licensed scenario is wired into acceptance but not yet run.

### Resource lifetimes and creative runtime extensions

The document-preserving editor retains durable object and material identities. Attached tags, classic shaders, value tracks, curves and keys expose scoped live leases through `discover_native_resources`, then the same native-signature discovery/invocation interface. Leases expire on writes, rollback, close and editor recreation; they are not checkpoint IDs. A trusted local `attached_factories` policy can allocate and initialize tag/shader resources, with independent owner membership and copied-state verification. Dynamic node plans compile against a reviewed asset/port vocabulary before SDK graph transactions. Sequential evaluation compares observed geometry and transform fingerprints across two consecutive-frame clone passes; it does not certify simulation solver state or cache baking. These routes remain acceptance-only.

### Direct SDK call-family extension

The existing Python signature compiler accepts a trusted `native_call_policy` for instance methods, static factories and constructors, with exact declaring type, positional typed argument/result codecs and an individual Genome identity. It is exposed only through the same four MCP tools. Additional receivers include the scoped document and locally reviewed SDK resources returned by native getters. Borrowed results are re-resolved from the reviewed getter and checked for equality on use; leases expire at mutation boundaries. Typed codecs include resource references, native time, Maxon Id/NodePath, matrices and bounded arrays. No remote method names or raw pointers are accepted.

For reviewed writes the common interpreter calls the native SDK method, optionally inside a native transaction; semantic reviews supply guards, expected state, ownership handoff and an independent durable owner-relative observer. The existing document journal verifies rollback and save/reopen. New structural calls currently retain the durable object/material identity table; arbitrary insertion/remapping of those families, automatic C++ factory compilation, real Maxon graph/simulation policies and licensed execution remain outstanding. A write returning a resource requires reacquisition rather than exposing a stale handle. No additional feature-level operation contracts are added.

The generated C++ candidate dispatch table additionally adapts copied vector/matrix reader arguments from the existing typed ABI to the compiled wrapper ABI. Independent object/link evidence and explicit owner policy are still required; compound discovery reads are not silently admitted. The direct Python signature family supports bounded arrays of borrowed resources and precommit plus postcommit observation for native graph transactions.

Trusted embeddings can compose the documented graph and document-evaluation signature reviews from `host/cinema4d/native_review_policies.py`. The graph review accepts agent-selected native instance IDs and current paths within an explicitly reviewed node space and asset set; calls to GetGraph/GetNode/GetChildren/FindChild/AddChild/Connect/RemoveConnections/Remove use canonical SDK signatures rather than a feature plan vocabulary. Graph mutations retain native transaction and exact topology checks. The evaluation review exposes BaseDocument.GetTime/SetTime/ExecutePasses and BaseObject.GetCache/GetDeformCache through the same signature mechanism, with copied cache geometry and expiring cache leases. These are opt-in policies, not arbitrary SDK authority or licensed simulation/baking evidence. See the [GraphModelInterface](https://developers.maxon.net/docs/py/2026_2_0/modules/maxon_generated/frameworks/graph/interface/maxon.GraphModelInterface.html), [GraphNode](https://developers.maxon.net/docs/py/2026_2_0/modules/maxon_generated/frameworks/graph/datatype/maxon.GraphNode.html) and [BaseDocument](https://developers.maxon.net/docs/py/2026_2_0/modules/c4d.documents/BaseDocument/index.html) SDK references.

The existing C++ discovery/batch compiler also recognizes public static allocation candidates returning their own class pointer when an unambiguous matching static Free(T*&) declaration exists. Exact factory/release pointer types and the existing detached RAII guard are compiled in the same object/link evidence pipeline. The generated disposable probe does not expose a raw pointer or install a runtime route. The pair is an ownership hypothesis, not permission to call an arbitrary allocator; general C++ owner admission and transfer verification still require review.

Reviewed direct owned-object and owned-material constructors/factories may also transfer exactly one detached native allocation into the document and return its durable opaque identity. The interpreter independently reconciles all prior SDK object/material identities against the actual membership, checks the predicted topology, and does not recycle allocated IDs after rollback. Reviewed reorder policies must predict the exact topology and preserve the full existing membership. Nested resources still expire on mutation; arbitrary deletion/reference remapping and unreviewed ownership remain outside this family.

### C++-only runtime migration (current direction)

The supported target is one Cinema 4D execution engine: the native C++ plugin. Ordinary external Python remains for SDK indexing, code generation, MCP transport and test orchestration, not scene execution. The new opt-in native-only entry point is `python -m host.cinema4d.native_mcp`. It launches an explicitly authorized installed Commandline.exe with the compiled module and a private local workspace, receives the native startup receipt, and uses the existing four MCP tools and managed signature/wire dispatcher. The plugin creates its own isolated document on the Cinema 4D main thread, reads bounded native frames directly, and emits correlated receipts. It does not use c4dpy, Python SDK imports, scene-name request carriers, or a Python fallback. This is a single-document acceptance-only process; the trusted launcher must use an exclusive OS-protected workspace and compatible licensed installation. No login or activation is performed.

Example MCP stdio process (provide real local paths):

```text
python -m host.cinema4d.native_mcp --commandline "C:\\...\\Commandline.exe" --module "C:\\...\\plugin" --catalog "C:\\...\\scene-catalog.json" --archive "C:\\...\\sdk.zip" --workspace "C:\\...\\private-workspace"
```

The native-only catalog retains the existing managed save/reopen and PNG preview contracts. The C++ worker now independently captures bounded managed scene state for rollback and save/reopen, verifies a reopened native document, checks render camera restoration and unchanged observed state, and decodes each native PNG before publishing the receipt. The external client checks PNG bytes and saved file integrity without the Python SDK. Artifacts are written only within the dedicated workspace. These native implementations require actual SDK compilation and licensed verification; the host fixture only tests receipt handling. The older c4dpy-driven acceptance, external editor, graph/evaluation policies and independent observation code are retained as reference implementations and tests, not dependencies of this new entry point. Native graph, simulation, generalized factories, document import/save/resume, render artifacts and cumulative acceptance must be ported and independently verified before deleting those reference implementations. The native CLI startup and owner-thread behavior need licensed verification on the actual host. This is an explicit migration increment, not completion of all public SDK parity.
