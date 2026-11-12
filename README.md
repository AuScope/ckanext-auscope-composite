# ckanext-auscope-composite

`ckanext-auscope-composite` provides the shared validation engine for AuScope
structured repeating fields. Phase 1 deliberately contains no templates,
JavaScript, CSS, search projections or repository business rules.

The extension targets CKAN 2.12.1. Compatibility is claimed only after the CKAN
integration suite has passed against that exact version.

## Public validation API

The framework-independent API is
`ckanext.auscope_composite.validation.process_composite`. It accepts:

- a legacy JSON string containing a list of objects;
- a Python list of dictionaries; or
- flattened form values named `<field>-<index>-<subfield>`.

It returns `CompositeResult`, containing the JSON-string storage value, cleaned
rows, row/subfield-aware issues and consumed flattened keys. JSON uses
`ensure_ascii=False`, retains input order and preserves unknown keys on non-empty
rows. An empty list uses the established empty-string representation.

`operation` is `create`, `update` or `patch`. An omitted patch returns the public
`OMITTED` sentinel and must not change stored data. An explicit empty patch clears
the field. Omission on create or full update is treated as empty.

Configured validators are resolved by a caller-provided function. Each validator
receives `(value, context)` and returns the value to pass to the next validator.
Transformations are stored in the resulting row. Conditional `composite_rules`
support:

```yaml
composite_rules:
  - when_present: author_identifier
    require: [author_identifier_type]
  - when_equals:
      field: relation_type
      value: IsPartOf
    require: [related_resource_url]
```

## CKAN and Scheming integration

Enable `auscope_composite` and place the Scheming-style validator on the parent
field:

```yaml
- field_name: author
  preset: composite_repeating
  validators: composite_repeating_validator
  subfields:
    - field_name: author_name
      label: Name
      required: true
    - field_name: author_identifier
      label: Identifier
    - field_name: author_identifier_type
      label: Identifier type
  composite_rules:
    - when_present: author_identifier
      require: [author_identifier_type]
```

The adapter is intentionally narrow: it obtains configured CKAN validators,
converts NAVL validation failures, removes consumed `__extras`, and maps
`package_create`, `package_update` and `package_patch` semantics. It registers no
action or authorisation overrides. Consumer extensions continue to own their
schemas and must provide `ckanext-scheming` when using Scheming YAML.

## Development

```text
python -m pytest -q
ruff check .
python -m pip wheel --no-deps -w dist .
```

CKAN integration tests must use a disposable CKAN 2.12.1 environment with the
dedicated `ckan_test` database, `solr-test`, and test Redis. Never point fixtures
at development or production services.

## Compatibility and limitations

- Data's `author` stays a JSON string in CKAN's core text column.
- Sample and PIDINST composite extras stay JSON strings.
- Named author, funder, project and related-resource policies are not built in;
  consumers express generic requirements declaratively or supply validators.
- Sample parent-derived relationship mutation remains in Sample.
- PIDINST lifecycle/DOI rules, including its `IsIdenticalTo` exception, remain in
  PIDINST.
- Search index projections remain consumer-specific.
- Phase 1 has no form/display snippets, add/remove controls, styling, specialised
  pickers or consumer migrations.
- Validator exceptions are reported against the parent key with row/subfield text;
  this preserves the established aggregated error contract rather than Scheming's
  native nested error structure.

See [architecture](docs/architecture.md) and [decisions](docs/decisions.md).
