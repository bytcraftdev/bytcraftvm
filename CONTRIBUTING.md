# Contributing

Contributions that make the VM smaller, clearer, or easier to verify are welcome.

1. Discuss ISA or trust-boundary changes before implementation.
2. Keep guest code deterministic, allocation-free, and independent of host I/O.
3. Add a regression case in `tests/smoke.py` for each fault or semantic change.
4. Run the assembler suite and the proof-enabled build, then the actual smoke suite.
5. Attach the upstream Rattle commit and complete checker result to the PR.

Never use skipped proofs, unproved builds, added axioms, weakened contracts, or fake benchmark data to make a verification PR appear green. An open proof obligation is useful information: provide its diagnostic and a minimal reproducer.

The ISA is intentionally small. New opcodes need a precise stack effect, resource cost, failure behavior and proof impact.
