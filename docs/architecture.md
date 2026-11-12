# Architecture

## Phase 1 boundary

`validation.py` is pure Python and has no CKAN dependency. It owns bounded input
normalisation, ordered row reconstruction, empty-row pruning, required and
conditional validation, configured validator sequencing, and deterministic JSON
serialisation.

`navl.py` is the only CKAN/NAVL adapter. `plugin.py` only registers the validator.
Consumers provide Scheming field definitions, installed validators and policy.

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

## Future work

Phase 2 can add namespaced, accessible form/display components and instance-scoped
add/remove/collapse JavaScript. It must retain extension points for PIDINST party,
vocabulary and related-instrument pickers. Consumer migrations, specialised
policies and index projections remain separate tasks.
