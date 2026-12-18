# Native implementation plan for PR 11

Keep the four discovery and invocation tools. Use canonical SDK methods, scoped resource IDs and the existing Cinema 4D owner thread. Work in the sequence below. A check means the stated contract has implementation and offline tests. SDK builds and licensed scene comparisons are separate evidence.

1. **Modeling**. Exercise each remaining public command with a bounded input policy, native invocation, independently specified expected output and a comparison fixture. Track individual symbols in [the command ledger](../host/cinema4d/modeling_parity.py). Verify selection membership, knot and attribute remapping, hierarchy changes and world transforms.
2. **MoGraph**. Resolve cloners, matrix objects and effectors using public registration data. Support effector lists, nested fields and evaluated clone transforms and colors. Reject foreign dependencies and cycles.
3. **Materials**. Extend graph asset, shader and resource handling. Preserve port values and unrelated connections across transactions. Support multiple connections without clearing other edges.
4. **Rigging**. Cover joint rest state, weight maps, normalization, constraints and joint remapping. Test stale data and compare all affected joints.
5. **Simulation**. Expose authored settings, evaluation and cache inspection separately. Include deformable systems and validate frame identity and dependencies.
6. **Rendering**. Extend pass and render settings access, output verification and resource resolution. Restrict writes to the job workspace.
7. **Cross-cutting checks**. Run Python host and C++ fixture suites, regenerate checked-in tables, and check checkpoint integrity. Track unsupported custom data and environments in [the native checklist](native-capability-todo.md).

A command registration alone does not complete a feature. Do not report unverified application behavior as established. Each batch must keep public SDK types and owner checks intact.
