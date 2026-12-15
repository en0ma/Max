# Capability Linker — R006.6

This is a deterministic, metadata-only route resolver. The registry generated
by registry.py is research evidence and cannot grant permissions. A separately
reviewed in-process route catalog must supply runtime verification, exact
SDK/host/binary identity, effects, required context and permissions. Alternative
strategies additionally require explicit equivalence review.

Route and Context objects are trusted inputs to a future host adapter, NOT
client request schemas, authentication tokens or proof of verification.
The fixture uses invented review IDs and simulated host identity solely to
exercise routing logic. There are no real authorized routes.

A decision is not execution. The eventual dispatcher must authenticate clients,
resolve real document/object context, check thread ownership and revalidate
permissions and identity immediately before execution. The current module does
not load plugins, invoke functions, execute commands, or retry failed mutations.
It does not infer semantic equivalence or synthesize compositions.

Run the complete fixture suite:
    python -m unittest discover -s tests/capability_registry -t . -v
