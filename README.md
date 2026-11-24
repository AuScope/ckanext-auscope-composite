# ckanext-auscope-composite

`ckanext-auscope-composite` provides JSON-backed structured repeating fields for
AuScope CKAN repositories. It combines a pure validation engine with namespaced
Scheming form/display snippets, an instance-scoped CKAN JavaScript module and
responsive CSS. It has no dependency on `ckanext-auscope-core`.

The primary target is CKAN 2.12.1. Compatibility with another CKAN version is not
claimed until the integration suite passes against that exact version.

## Installation

Install this package and a reviewed CKAN-compatible version of
`ckanext-scheming`, then add the plugins and preset resources to the CKAN config:

```ini
ckan.plugins = ... auscope_composite scheming_datasets
scheming.presets =
    ckanext.scheming:presets.json
    ckanext.auscope_composite:presets.json
```

Keep consumer schemas in their consumer extensions. A complete standalone example
is packaged at
`ckanext.auscope_composite:examples/composite_schema.yaml`; configure it only for
development or adapt its field definition into a consumer schema.

The plugin registers only `IConfigurer`, `IValidators` and `ITemplateHelpers`. It
does not override CKAN actions, authorisation, indexing or routes. Form and display
snippets load the `auscope_composite` Webassets bundles only when used.

## Composite field definition

```yaml
- field_name: author
  label: Authors
  row_label: Author
  preset: composite_repeating
  required: true
  form_blanks: 1
  collapsible: true
  subfields:
    - field_name: author_name
      label: Name
      required: true
      validators: strip_value
    - field_name: author_identifier
      label: Identifier
      form_input_type: url
      display_snippet: URL
      validators: ignore_missing url_validator
    - field_name: author_identifier_type
      label: Identifier type
      choices:
        - value: ORCID
          label: ORCID
        - value: ROR
          label: ROR
    - field_name: author_email
      label: Email
      form_input_type: email
  composite_rules:
    - when_present: author_identifier
      require: [author_identifier_type]
```

The preset supplies the canonical namespaced form/display snippets and
`composite_repeating_validator`. Existing Data, Sample and PIDINST definitions that
explicitly use `composite_repeating_field.html` remain supported by a thin
compatibility alias. The original top-level `composite_repeating.html` form and
display names are also aliases.

Supported presentation keys include:

- `row_label`: singular label used in row headings and buttons;
- `form_blanks`: initial row count (`0` is valid for optional fields);
- `collapsible`: set `false` for permanently expanded rows;
- `collapsed`: set `true` for initially collapsed row content;
- `form_input_type`: an HTML input type such as `url` or `email`;
- `choices`, `form_include_blank_choice` and `multiple`;
- `preset: multiple_checkbox` for list-valued checkbox subfields;
- `show_if: {field: relation_type, value: IsPartOf}` for row-local visibility;
- `display_snippet: URL`, `email`, `None`, or a consumer display snippet; and
- `help_text`, `help_allow_html`, `form_placeholder` and `form_attrs`.

Conditional visibility disables hidden controls for browser validation and submits
their existing values through hidden inputs. Showing a field again restores its
original control. Server validation remains authoritative. Use `composite_rules`
for requirements that apply only when a condition is met.

## Validation and data contract

The public pure-Python API is
`ckanext.auscope_composite.validation.process_composite`. It accepts:

- a legacy JSON string containing a list of objects;
- a Python list of dictionaries; or
- flattened form values named `<field>-<index>-<subfield>`.

The stored/API representation remains a JSON string. Non-empty values use
`json.dumps(..., ensure_ascii=False)` and empty values use the established empty
string. Input order and unknown keys on non-empty rows are retained. Data's core
`author` column therefore remains compatible without a migration.

During a dataset browser edit, Composite uses an opaque, record- and field-bound
reference to recover unknown keys from the current stored row. The browser carries
the reference when the row moves and never receives the unknown values as form
fields. Row deletion also deletes its metadata. Invalid, stale and overused
references fail validation. Known subfields are validated normally. API clients
can continue to use JSON or flattened inputs, and an explicit API replacement
controls the rows and keys that it supplies.

`operation` is `create`, `update` or `patch`. An omitted patch returns the public
`OMITTED` sentinel and does not mutate stored data; an explicit empty patch clears
the field. The NAVL adapter also handles CKAN's own `missing` sentinel.

Configured subfield validators run in declared order and their transformed values
are stored. Composite checks required values before and after normalization. The
CKAN adapter uses NAVL's one-, two- and four-argument validator signatures and
honours `StopOnError`. Pure Python validator resolvers can raise
`CompositeValidationError` for user input failures. Unexpected exceptions propagate.
Required subfields and these conditional rules are supported:

```yaml
composite_rules:
  - when_present: author_identifier
    require: [author_identifier_type]
  - when_equals:
      field: relation_type
      value: IsPartOf
    require: [related_resource_url]
```

Ordinary duplicate POST values use the first non-empty value. A subfield declared
with `preset: multiple_checkbox` or `multiple: true` deliberately retains all
non-empty submitted values as a list.

## Custom subfield widgets

Set a subfield's `form_snippet` to a consumer-owned snippet below
`scheming/form_snippets/`. The snippet receives:

- `field`: the subfield definition;
- `composite_field`: the parent definition;
- `parent`: the parent field name;
- `subfield_index`: the current row index as a string;
- `field_dict`: all current row values;
- `data`: the same row mapping for Scheming-style snippets;
- `name` and `value`: the canonical flattened input name and current value; and
- `errors`: CKAN's form error mapping.

The widget must submit names using `<parent>-<subfield_index>-<field_name>`. It may
register its own CKAN module with `data-module`; modules inside a newly added row
are initialised automatically.

For a custom read-only renderer, set `display_snippet` to a filename below
`scheming/display_snippets/`. It receives `field`, `data`, `value`,
`composite_row`, and `parent_field`. `data` is a standard one-field Scheming
mapping.

The root emits scoped jQuery events after dynamic changes:

- `auscope-composite:row-added`;
- `auscope-composite:row-removed`;
- `auscope-composite:row-cleared`; and
- `auscope-composite:rows-reindexed`.

The second event argument contains `fieldName`, `row`, and the module `instance`.
Consumers can use these hooks for party, vocabulary or relationship widgets
without adding repository logic to this extension.

## Development and verification

```text
python -m pytest -q
ruff check .
python -m pip wheel --no-deps -w dist .
```

CKAN integration tests must run in CKAN 2.12.1 through a guarded environment that
uses the dedicated `ckan_test` database, `solr-test`, and test Redis. Never point
fixtures at development or production services.

The reproducible CKAN harness, representative schemas and Playwright checks are
under `tests/functional/` and `tests/browser/`. The latest end-to-end results and
evidence are recorded in [functional testing](docs/functional-testing.md).

## Differences and limitations

- Data author/funder/project policies are not built in.
- Sample parent-derived relationship mutation remains in Sample.
- PIDINST DOI/lifecycle policy, the `IsIdenticalTo` exception, specialised party,
  vocabulary and related-instrument pickers remain in PIDINST.
- Search index projections remain consumer-specific.
- Legacy display values marked `URL` become links only for absolute HTTP(S) URLs;
  unsafe or malformed values render as text.
- Validation errors retain the established parent-field aggregation with row and
  subfield text rather than Scheming's native nested error structure.
- The JavaScript supports add/remove, reindexing, collapse, conditional visibility,
  focus management and widget hooks. Drag-to-reorder is not implemented.
- Automated browser, keyboard and responsive checks have passed on CKAN 2.12.1.
  Screen-reader testing and consumer-specific widget/integration acceptance remain
  part of each controlled consumer trial.

See [architecture](docs/architecture.md) and [decisions](docs/decisions.md).
