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

## ADR-004: Instance-scoped, namespaced UI with inert row templates

- Date: 2026-11-12. Status: Accepted.
- Context: the legacy module cloned live rows, used repeated IDs and document-wide
  handlers, and mixed Data-specific Select2 behaviour with generic row mechanics.
  PIDINST improved cloning and CKAN-module reinitialisation but still carried
  product enhancements beside the generic module.
- Decision: render a namespaced component with an inert HTML row template. Scope
  delegated handlers to the component root, use native buttons and ARIA state,
  deterministically reindex names/IDs/labels, initialise CKAN modules in new rows,
  and emit documented lifecycle events. Keep specialised widgets in consumers.
- Consequences: multiple Composite instances are independent, keyboard behaviour
  does not depend on hidden checkboxes, and consumers have stable extension hooks.

## ADR-005: Ship canonical presets plus thin legacy template aliases

- Date: 2026-11-12. Status: Accepted.
- Context: unchanged Data, Sample and PIDINST schemas explicitly name
  `composite_repeating_field.html` or inherit the original Composite preset, while
  new shared assets require collision-resistant names.
- Decision: the packaged preset references fully qualified namespaced snippets.
  Retain the two established top-level form names and display name as one-line
  delegates. Reimplement the legacy value helpers in this extension so consumers
  do not need EnviDat's floating `ckanext-composite` dependency.
- Consequences: staged adoption can preserve schemas and JSON data while new
  integrations use canonical names. There is one maintained implementation.

## Verification record: Phase 2 (2026-11-12)

Environment: disposable `ckan-dev` container with CKAN 2.12.1 on Python 3.14.10,
Scheming commit `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`, and the guarded Core test
environment pointing at `ckan_test`, `solr-test` and test Redis.

| Check | Result |
|---|---|
| Pure, NAVL, plugin and rendering contracts | 55 passed in 11.36s |
| Ruff 0.17.3 | All checks passed |
| Clean wheel | 21,084 bytes; SHA-256 `c26602a7e76b353701bffe7f83d1618dd043f5d30e5ecf871753a3674d992396` |
| Wheel manifest | Python modules, preset, example schema, Webassets and six templates; no tests/build files |
| Focused HTTP rendering | Create/edit/display returned 200 with two independent fields, existing values, links, email, choices and empty-row suppression |

The suite emitted 127 dependency deprecation warnings. Final browser interaction,
keyboard/screen-reader acceptance, specialised consumer widgets, consumer
migrations, CKAN 2.11.4 and CKAN 2.10.1 remain unverified.

## ADR-006: Guard functional tests with independently verified service targets

- Date: 2026-11-13. Status: Accepted.
- Context: real CKAN actions and browser submissions mutate database and search
  state, while a development stack is also available on the host.
- Decision: build a disposable Composite image and run every CKAN command through
  Core's `test-env.sh`. Before database initialisation, independently assert the
  effective database name (`ckan_test`), Solr host (`solr-test`) and Redis database
  (`2`) and verify connectivity to each service.
- Consequences: functional tests cannot accidentally fall back to the development
  database, Solr core or Redis namespace. The harness depends on the isolated Core
  service network but the installed extension itself remains Core-independent.

## Verification record: comprehensive functional testing (2026-11-13)

Environment: disposable CKAN 2.12.1 image on Python 3.14.10, Scheming commit
`de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`, PostgreSQL database `ckan_test`,
`solr-test`, Redis database 2, and Playwright 1.64.1 driving Microsoft Edge.

| Check | Result |
|---|---|
| Isolation probe | Database, Solr and Redis connectivity passed with exact guarded targets |
| Pure, NAVL, plugin, rendering and real action/storage contracts | 64 passed in 14.34s |
| Playwright end-to-end and legacy-alias browser checks | 2 passed in 9.47s |
| Plugin/startup | CKAN 2.12.1 reported only `auscope_composite` and `scheming_datasets` |
| Defects fixed | Collapse visibility state and add-row focus target |

See `docs/functional-testing.md` for the detailed matrix, evidence and remaining
consumer-specific checks.
