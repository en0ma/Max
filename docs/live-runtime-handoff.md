# Live runtime handoff

For the current C++ runtime, see the [successful managed live acceptance record](managed-live-acceptance.md). The implementation and licensing history below predates that result.

> Historical implementation record, retained for evidence. The C++-only migration supersedes any earlier launch instructions, workflow names, Python SDK paths and coverage claims below. Use the [current roadmap](cinema4d-agent-roadmap.md) and [native licensed integration](local-licensed-integration.md).


The native SDK, generated bindings, capability registry, dispatcher and mailbox remain in their existing main-branch locations. This integration adds the tested licensing and direct-account launcher changes from PRs 1, 3, 4, 5 and 6 without copying automatic secret-bearing PR triggers into main.

## Evidence

- Native compilation: run 49317887974, exit 0.
- Account login and trial start, identifier discovery, same-device release and logout: run 49317887974. Host baseline failed; native runtime was not reached.
- Unlicensed preflight: runs 49322531698 and 49323966436, interactive prompt and 180-second timeout.
- Post-release account audit: run 49326474599, trial remains listed.
- Commercial lifecycle and startup fixtures: run 49326474469, 19 passing tests.
- Direct-account and startup fixtures: run 49329455456, 8 passing tests.
- Live direct-account experiment: PR 6, [run 49330996404](https://github.com/en0ma/Max/actions/runs/49330996404). Native build, MX1 login, entitlement list, release and logout succeeded. The baseline timed out after 180.08 seconds at a licensing prompt; no host report was produced and native command verification was not reached.
- Consolidated licensing, startup and direct-account fixture suite: [run 49331924974](https://github.com/en0ma/Max/actions/runs/49331924974), 22 tests passed.

## Workflows

- `headless-startup-tests.yml`: credential-free consolidated regression suite.
- `direct-account.yml`: fixtures and explicit manual authorized self-hosted native test.
- `live-direct-native.yml`: explicit manual evaluation on an authorized Windows runner, build before login; attempt local release/logout.
- `maxon-trial-evaluation.yml`: existing explicit single-device evaluation.
- `maxon-licensed-lab.yml`: existing manual account check / commercial baseline.
- `startup-preflight.yml`: manual unlicensed configuration observation.

No matching commercial license was detected in the last audit. A successful trial release is not proof of permission to use a trial on another device. Do not repeat a denied licensing operation, or assume cleanup ran after a hard cancellation. Use a license authorized for the selected host. No credentials, SDK archives or native binary artifacts are committed. Lab plugin IDs are not production registrations. The compiled native module has not yet been verified inside a licensed host.
