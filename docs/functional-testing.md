# Functional testing

Date: 2026-11-13

## Outcome

`ckanext-auscope-composite` is functionally complete on CKAN 2.12.1 and ready for
a controlled consumer integration trial. No consumer repository, schema, Core
source, production data or development data was modified.

This result verifies the shared extension and representative Data, Sample and
PIDINST contracts. It is not a claim that an unchanged consumer deployment has
passed acceptance testing.

## Environment and isolation

- CKAN 2.12.1 on Python 3.14.10.
- `ckanext-scheming` pinned to commit
  `de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`.
- Plugins: `auscope_composite scheming_datasets`; no legacy Composite plugin.
- Guarded PostgreSQL database: `ckan_test`.
- Guarded Solr service: `solr-test`.
- Guarded Redis database: `2`.
- Playwright 1.64.1 with installed Microsoft Edge in headless mode.

Before initialisation, `tests/functional/verify_isolation.py` checked the effective
environment values, queried `current_database()`, pinged the configured Solr core
and pinged Redis. All exact-target and connectivity checks passed. Every subsequent
CKAN command ran through Core's `docker/ckan/test-env.sh` guard.

The disposable schemas in `tests/functional/schemas/` represent Data Authors in
the CKAN core `author` column, Sample Related Resources and Projects, and PIDINST
model, alternate identifier, instrument type and interaction-control fields. They
exercise canonical presets, legacy snippet aliases, conditional rules and multiple
Composite instances without changing consumer repositories.

## Verification matrix

| Area | Result | Evidence |
|---|---|---|
| Plugin registration and CKAN startup | Pass | `status_show` returned CKAN 2.12.1 and exactly `auscope_composite`, `scheming_datasets` |
| Templates and Webassets | Pass | Real forms loaded namespaced JS/CSS; browser recorded no missing Composite assets |
| Add/remove/reindex rows | Pass | Added three rows, removed the middle row and verified names, IDs, labels and retained values |
| Multiple fields and instances | Pass | PIDINST four-field form plus independent Sample fields; no cross-instance changes |
| Collapse/expand | Pass after fix | Keyboard activation updates `aria-expanded` and actual hidden state |
| Conditional visibility | Pass | PIDINST `Other` name and `Detailed` detail controls shown/hidden row-locally |
| Required/conditional errors | Pass | Real invalid form POST returned row/subfield-specific parent-field alert and preserved entered values |
| Checkbox, dropdown and textarea values | Pass | Two checkbox values, select value and multiline text survived validation, create and edit |
| Keyboard focus | Pass after fix | Add by Enter focuses first editable field; removal focuses a stable adjacent row control |
| Desktop and mobile rendering | Pass | 1280x900 and 375x800 captures; every Composite root/row remained within the mobile viewport |
| Browser console and requests | Pass | No JavaScript exceptions, console errors or failed requests |
| Create, display and edit forms | Pass | Real typed CKAN routes; read-only values and edit values verified |
| JSON-string and Python-list inputs | Pass | Real `package_create` action and stored/API JSON-string assertions |
| Full update and partial patch | Pass | Ordering preserved; unrelated patch retained Composite values; explicit empty patch cleared optional value |
| Data core author column | Pass | JSON stored in `Package.author`, not extras |
| Empty rows, Unicode and special characters | Pass | Empty row removed; Unicode and escaped markup round-tripped and rendered as text |
| Error reporting | Pass | Required, conditional and URL errors include field label and one-based row number |
| Legacy aliases and field naming | Pass | Data and Sample alias forms rendered and generated canonical flattened names |
| Display links/hidden/empty/custom snippets | Pass | Existing rendering suite verifies safe links, email, hidden/empty omission and snippet delegation |
| Wheel assets | Pass | Final wheel manifest verified templates, preset, example schema, JS, CSS and Webassets metadata |

## Defects fixed

Two generic JavaScript defects were found and covered by the Playwright regression
suite:

1. Collapsing a row changed `aria-expanded` but applied the inverse `hidden` state.
2. Adding a row focused its collapse button instead of its first editable control.

No storage, validator or compatibility contract change was required.

## Automated results

- CKAN/pure/integration suite: **64 passed** in 14.34 seconds. It emitted 165
  dependency deprecation warnings, principally from `pytest-freezegun`, CKAN and
  SQLAlchemy; no test warnings originated from a failed Composite assertion.
- Playwright browser suite: **2 passed** in 9.47 seconds.
- Focused real action/storage suite: **9 passed** in 10.28 seconds.
- Ruff 0.17.3: **all checks passed**.
- Wheel: **21,226 bytes**, SHA-256
  `8c27109cd5a9f8fd6cc840d6ce650b0cc82bd8fb4dc1e7232ed7354c7dfaa69e`.
  Its manifest contains the Python modules, plugin entry point, preset, example
  schema, Webassets metadata, JavaScript, CSS and six templates, with no tests or
  functional-test credentials.

Browser evidence:

- [Desktop edit form](functional-testing-evidence/desktop-edit-form.png)
- [Mobile edit form](functional-testing-evidence/mobile-edit-form.png)

## Compatibility findings

The verified contracts match the reference implementations where shared behaviour
is intended: JSON strings, flattened `<field>-<index>-<subfield>` names, one-based
row order, patch omission, legacy form/display aliases, conditional validation and
consumer snippet hooks. Data's core-column storage is preserved.

Intentional differences remain those documented in the README: consumer business
rules, PIDINST DOI/lifecycle exceptions, Sample relationship mutation, search
projections and specialised pickers stay in consumers. No difference found in this
test cycle prevents a controlled integration trial.

## Remaining checks

- Run each consumer's real unchanged schema and specialised party, vocabulary,
  relationship or related-instrument widgets during its integration trial. The
  generic hook contract and dynamic CKAN-module reinitialisation are verified, but
  consumer-owned widget code was deliberately not copied into this extension.
- Perform assistive-technology testing with a screen reader; automated keyboard,
  focus and ARIA-state checks passed, but that is not a screen-reader claim.
- Evaluate CKAN 2.11.4 and 2.10.1 separately before claiming compatibility.
- CKAN core's unthemed test layout has a six-pixel Bootstrap row overflow at 375px;
  DOM diagnostics confirmed that no Composite root or row causes or exceeds it.

Consumer migration, release, push, merge, tag and publication remain out of scope.
