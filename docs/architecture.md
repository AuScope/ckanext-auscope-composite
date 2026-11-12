# Architecture

## Component boundaries

`validation.py` is pure Python and has no CKAN dependency. It owns bounded input
normalisation, ordered row reconstruction, empty-row pruning, required and
conditional validation, configured validator sequencing, and deterministic JSON
serialisation.

`navl.py` is the only CKAN/NAVL adapter. `helpers.py` normalises values for
templates without changing storage. `plugin.py` registers only the validator,
helpers, templates and Webassets. Consumers provide Scheming field definitions,
installed validators, specialised widgets and policy.

Canonical templates live below namespaced `auscope_composite/` form and display
directories. Top-level legacy filenames are compatibility delegates, not duplicate
implementations. The JavaScript module scopes all queries and events to one root,
so multiple fields can coexist without shared IDs or document handlers.

## Input and output contracts

| Input | Result |
|---|---|
| JSON list string | Validated JSON string |
| Python list | Validated JSON string |
| Flattened form mapping | Numerically ordered validated JSON string |
| Null or explicit empty | Empty string |
| Omitted patch | No data mutation (`OMITTED`) |
| Malformed JSON/non-list | Stable validation issue |

Duplicate form values use the first non-empty submitted value. Row indexes must be
non-negative integers. Malformed keys and indexes become validation issues rather
than exceptions. Fully empty rows are removed before storage. Unknown keys on a
non-empty row are retained for forward compatibility.

## Consumer integration

Adoption must be performed one consumer at a time with frozen API, storage, form
and error fixtures. Data must keep `author` in the core text column and must not
rename it. Consumers remove their copied generic validator only after their full
suite passes. Search reindexing uses their existing projections; raw composite
objects are not a search contract.

## UI contract

The form renders existing values as one fieldset per row and keeps an inert HTML
template for new rows. Input names always follow
`<parent>-<one-based-index>-<subfield>`, which is the same contract consumed by
`parse_flattened`. Dynamic deletion reindexes names, IDs, labels and ARIA
relationships. Native buttons provide keyboard behaviour and focus is moved after
row changes.

Consumer widgets receive the parent, index, flattened name, current row and value.
New-row modules are initialised through CKAN, then lifecycle events are emitted.
Conditional visibility is row-local and presentation-only.

The display template delegates `.html` snippets to consumers, handles choices,
email and safe HTTP(S) links, and omits empty or explicitly hidden subfields.

## Future work

Comprehensive browser and consumer-stack acceptance testing is the next phase.
Consumer migrations, specialised policy, DOI/lifecycle behaviour, drag reordering
and index projections remain separate tasks.
