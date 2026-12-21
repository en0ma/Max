# OmniBridge capability registry (R006.5)

Run from the repository root against the output directory of one trusted native lab run:

    python -m unittest discover -s tests/capability_registry -t . -v
    python -m capability_registry.registry --run-dir . --out capability-report

The registry combines reviewed typed binding details, expected PE exports and link
reports, automatic zero-argument candidate results, and parameterized signature
results. Canonical signature identity deduplicates matching signatures across
routes; overloads remain separate. It does not infer C++ alias equivalence or
prove functional equivalence. Only compile/link evidence is imported.

A linked export is recorded only when the accepted reviewed symbols exactly
match the expected export set and a successful link report confirms every
expected export. Input SHA-256 hashes identify the files, not authenticate them.
Use outputs from a single trusted run; do not mix experiments or SDK versions.
Missing or inconsistent evidence cannot promote a candidate.

This SDK research registry imports compile/link evidence, not runtime admission.
Separate native exporters now observe public descriptions, installed plugins,
registered commands and bounded reflection metadata. Their observations do not
automatically install routes. Reviewed managed, external and desktop execution
catalogs and their [bounded licensed evidence](../docs/managed-live-acceptance.md)
are separate from the candidate ledger. Research entries remain disabled by
default; no permissions or executable capabilities are inferred from discovery.

The detailed registry is private SDK-derived research. Only the aggregate
capability-summary.json is suitable for the existing public lab artifacts.
