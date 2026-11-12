# Decisions

## ADR-001: Separate pure engine from CKAN/NAVL integration

- Date: 2026-11-12. Status: Accepted.
- Context: Data, Sample and PIDINST share Composite mechanics but not metadata
  policy. PIDINST has the most defensive generic implementation, while its
  lifecycle exceptions and specialised validators are instrument policy.
- Decision: implement parsing, validation and serialisation as pure Python. Keep
  CKAN validator discovery, NAVL invocation, error attachment and action semantics
  in one adapter. Do not register global action or authorisation overrides.
- Consequences: most compatibility contracts run without CKAN. Consumers can
  supply their validators and rules without coupling this package to their schema.

## ADR-002: Preserve JSON strings and explicit patch omission

- Date: 2026-11-12. Status: Accepted.
- Context: Data stores `author` in a CKAN core text column and all three consumers
  expose JSON strings. Native Scheming list output is not compatible. PIDINST also
  established that omitted fields during `package_patch` must remain unchanged.
- Decision: serialise non-empty results with `json.dumps(..., ensure_ascii=False)`,
  retain the legacy empty string, and expose an `OMITTED` sentinel for patch-safe
  adapters. Explicit patch empties still clear a value.
- Consequences: no record migration or API representation change is required.

## ADR-003: Keep business policy in consumers

- Date: 2026-11-12. Status: Accepted.
- Decision: the engine supports required subfields, configured validators and
  generic `when_present`/`when_equals`/`require` rules. Data author/funder/project
  policy, Sample relationship mutation, PIDINST lifecycle/DOI exceptions,
  specialised pickers and all index projections stay outside this extension.
- Consequences: the shared engine has no repository schema knowledge. The PIDINST
  `IsIdenticalTo` bypass is intentionally not extracted.

## Verification record: Phase 1 (2026-11-12)

Environment: disposable `ckan-dev` container with CKAN 2.12.1 on Python 3.14.10,
Scheming commit `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`, and the Core guarded test
environment pointing at `ckan_test`, `solr-test` and test Redis.

| Check | Result |
|---|---|
| Pure and CKAN/NAVL contracts | 36 passed in 0.20s |
| Ruff 0.17.3 | All checks passed |
| Clean wheel | 7,956 bytes; SHA-256 `990a04e4ce4a11d6910e85bbdf7b4e00a1c5df52c559ccbc653e0a32ceb7740f` |
| Wheel manifest | Four `ckanext.auscope_composite` modules plus package metadata only |
| CKAN plugin loading | `auscope_composite` loaded and exposed only `IValidators` |
| Reference repositories | Inspected read-only; not modified |

The test run emitted 72 existing `pytest-freezegun` deprecation warnings. CKAN
2.11.4, CKAN 2.10.1 and end-to-end consumer migrations remain unverified.
