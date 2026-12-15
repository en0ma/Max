<div align="center">

# OmniBridge

**Native automation infrastructure for digital content creation applications**

*Discover the SDK. Compile typed capabilities. Route only verified operations. Execute inside the host.*

Cinema 4D first · Houdini planned · C++20 + Python · Evidence-gated development

[Architecture](#architecture) · [Current evidence](#implementation--evidence) · [Getting started](#getting-started) · [Roadmap](#roadmap)

[![Capability fixtures](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/capability-registry.yml)
[![Startup regression tests](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml/badge.svg)](https://github.com/en0ma/Max/actions/workflows/headless-startup-tests.yml)

</div>

> **Research preview, December 2026.** OmniBridge is a native SDK research and runtime laboratory, not a released MCP server. Actual Cinema 4D SDK compilation and isolated runtime fixtures have passed. Licensed host execution, end-to-end transport and full application coverage remain unverified.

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

The control-plane components and bounded native protocol exist as implementations and fixtures. They are not yet connected as a production external MCP transport. The Cinema 4D native module compiles against the real SDK; the Houdini adapter is a future target.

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

The strategy model defines deterministic precedence: generated C++ → dynamic parameter → reflection → registered command → composition. This is a selection policy, not a claim that all five strategies are connected to live handlers.

The [dispatcher](capability_registry/dispatcher.py) implements bounded JSON parsing, duplicate prevention, session and queue constraints, execution-time permission checks and result verification. It rejects unknown or unauthorized operations, and quarantines ambiguous mutation outcomes.

### 3. Native runtime and object ownership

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

The [scratch IPC harness](capability_registry/scratch_ipc.py) executes a trusted local compiled fixture subprocess. It is not an authenticated network endpoint. The Cinema 4D callback adapter compiles, but its in-host event delivery and native smoke assertions still require a licensed live test.

### 4. Verification and lifecycle

![CI lifecycle: fixture tests, signed SDK installation, native compile, host baseline, native assertions and cleanup](docs/architecture/05-validation-lifecycle.svg)

[Excalidraw source](docs/architecture/05-validation-lifecycle.excalidraw)

Verification is intentionally staged. Build success never substitutes for a real host result. A host baseline first creates an isolated cube, writes dimensions and verifies the result. Only after that succeeds does the native smoke launcher locate the plugin, invoke its command and require the expected verification markers. Asynchronous mailbox execution is tracked separately.

Licensed jobs use official vendor authentication interfaces and require an entitlement authorized for the selected host. They attempt appropriate release/logout cleanup and record its outcome. Hard runner termination can prevent cleanup; successful release is not proof that a device-bound trial may be moved.

## Implementation & evidence

The following results are observations from CI, not estimates of complete SDK coverage.

| Milestone | Evidence | Status |
| --- | --- | --- |
| Official Cinema 4D 2027.0 installer and SDK | Signed installer, bundled SDK and native target build | **Verified** |
| SDK syntax inventory | 2,777 files; 2,073 headers; 24 frameworks; 36,641 function-declarator syntax nodes | **Research evidence** |
| Reviewed typed native bindings | 11 compiled and linked exports | **Build verified** |
| Automatic const candidates | 11 compiled candidates | **Compile verified** |
| Parameterized candidate | 1 compiled candidate | **Compile verified** |
| Registry, dispatcher, scratch IPC and mailbox | 38 passing Python fixture tests and native mailbox fixture | **Fixture verified** |
| Licensing and startup diagnostics | 22 consolidated regression tests | **Fixture verified** |
| Maxon account operations | MX1 login, trial start, entitlement lookup, release and logout succeeded | **Observed** |
| Licensed Cinema 4D baseline | Latest direct-account launch timed out at licensing prompt; no host report | **Not verified** |
| Live native command / callback | Baseline gate not reached | **Not verified** |
| External MCP server and Houdini adapter | Planned | **Not implemented** |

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

The latest experiment confirms that account authentication and license-management command success alone do not prove a usable Cinema 4D runtime session. It does not establish trial transfer eligibility.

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

See the [capability registry workflow](.github/workflows/capability-registry.yml) and [startup regression workflow](.github/workflows/headless-startup-tests.yml) for the CI reference commands.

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

The public CI publishes aggregate evidence, not vendor SDK contents or proprietary native binaries. See the workflow for private-artifact conditions.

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
├── native/
│   ├── cinema4d/           Native C++ module template and adapters
│   └── tests/              C++ fixture executables
├── host/cinema4d/          Licensing, launchers and live smoke tests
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
- **Publication is controlled.** Keep credentials, vendor binaries and detailed restricted SDK-derived artifacts out of the public repository.

## Roadmap

| Stage | Deliverable | State |
| --- | --- | --- |
| R1 — SDK research | Syntax inventory, dependency graph, compiler checks | Implemented; semantic extraction incomplete |
| R2 — Native kernel | Scoped handles, observation, scratch mutations, wire and mailbox | Compiled; fixtures verified |
| R3 — Capability control | Registry, reviewed routing, bounded dispatcher | Fixture verified |
| R4 — Live host | Licensed baseline, plugin load, native assertions, actual event callback | In progress; licensing prompt blocker |
| R5 — Integrated transport | Authenticated local RPC, explicit tool schemas, MCP server and client integration | Planned |
| R6 — Expanding coverage | Live contract verification, broader types/lifetimes, command and parameter adapters, GUI-dependent operations | Planned |
| R7 — Multi-host | Houdini adapter and host-independent conformance suite | Planned |

Full application parity is the long-term research objective, not a current release claim. The next acceptance gate is a successful licensed Cinema 4D baseline followed by verified native plugin execution.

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
