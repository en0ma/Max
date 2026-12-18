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

### Modeling

- [x] Static spline reorder, break, join and insertion. Reorder a closed single segment with one nonzero selected knot. Break an open linear spline at one interior knot. Join exactly two open linear segments with the last and first endpoint indices in order. Insert at a normalized non-knot position on an open linear spline in all mode using `MDATA_SPLINE_ADDPOINTPOSITION`. Each edit requires a clean initial selection and no tags, children or animation. Unexpected native remapping blocks publication. See `tests/native/spline_patch_test.cpp` and `host/cinema4d/native_modeling_cases.py`. Native behavior still needs the comparison run.
- [x] Point adjacency and mirror selection policies with membership checks. Adjacency expects the union of seeds and one edge ring. Mirror requires unique partners within tolerance, using plane indices 0/1/2 for the reflected X/Y/Z coordinate. No N-gons. The offline checks cover triangles, quads, missing and ambiguous partners. Live SDK selection conventions are pending comparison.
