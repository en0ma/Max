# OmniBridge regression tests

All regression tests live here, not beside production implementation.

- `cinema4d/`: launcher, native protocol, MCP, scene, diagnostics and evidence fixtures (Windows CI).
- `native/`: license-free C++ tests and private scratch IPC executable (Linux CI).
- Other Python packages: SDK discovery, dependency analysis, binding generation, capability registry, linker and dispatcher (Linux CI).

From the repository root, install the pinned MCP requirements and discovery dependencies (`tree-sitter==0.25.2`, `tree-sitter-cpp==0.23.4`). Run the appropriate suites:

```sh
python -m unittest discover -s tests/cinema4d -t . -v
python -m unittest discover -s tests/capability_registry -t . -v
```

The native IPC tests require the compiled `scratch_wire_host.cpp` executable and `OMNI_SCRATCH_HOST` as in CI. Automatic PR CI splits Windows host fixtures and Linux research/native fixtures and separately compiles the real plugin against the installed official SDK without a license. Live Cinema 4D acceptance is manually triggered.

Add new Python test packages with an `__init__.py` and `test_*.py` files; put standalone C++ regression programs in `native/*_test.cpp`. CI discovers them automatically. Do not place regression files outside this directory.
