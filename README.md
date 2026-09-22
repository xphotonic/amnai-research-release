# AMNAI Research Release Artifacts

This repository accompanies the public landing page at
[`https://amnai.org/research-release/`](https://amnai.org/research-release/).

## Scope

AMNAI separates candidate generation by role-scoped model workers from formal
acceptance. A candidate becomes certified only when the fixed, versioned Lean
statement is accepted by the isolated verification environment and its source
fingerprint, environment identity, and axiom report are retained.

The included Lean example is a reproducibility artifact for one bounded,
fixed-statement verification record. It does **not** establish a general proof,
solve an open problem, verify external data, or establish a general language
model.

## Contents

- `AMNAIRelease.lean` — source for the fixed theorem in the public record.
- `verification-record.json` — checked source and certificate hashes,
  Lean/mathlib environment identities, and explicit verification scope.
- `lakefile.toml` and `lean-toolchain` — dependency declarations for the
  recorded Lean environment.
- `CITATION.cff` — citation metadata for this artifact release.

## Recorded verification boundary

The public record concerns only the statement `a + b = b + a` for natural
numbers. The certificate was generated with Lean `4.19.0` and mathlib revision
`c44e0c8ee63ca166450922a373c7409c5d26b00b`, then checked with no reported
axiom dependencies for this theorem. The original worker image and exact lock
state are identified in `metadata/verification-record.json`.

The pinned dependency declarations make the intended environment inspectable.
Reproduction should treat a successful local build as a check of this bounded
artifact only; it is not a promotion of any wider mathematical claim.

## License

Copyright 2026 AMN Artificial Intelligence. All rights reserved.
