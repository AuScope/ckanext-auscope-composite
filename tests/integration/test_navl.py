import json

import pytest

ckan = pytest.importorskip("ckan")

import ckan.plugins.toolkit as tk  # noqa: E402
from ckanext.auscope_composite.navl import (  # noqa: E402
    composite_repeating_validator,
)
from ckanext.auscope_composite.plugin import AuscopeCompositePlugin  # noqa: E402


FIELD = {
    "field_name": "people",
    "subfields": [
        {"field_name": "name", "label": "Name", "required": True},
        {"field_name": "identifier", "label": "Identifier"},
    ],
    "composite_rules": [
        {"when_present": "identifier", "require": ["name"]}
    ],
}


def invoke(data, context=None, field=None):
    key = ("people",)
    errors = {key: []}
    composite_repeating_validator(field or FIELD, {})(
        key, data, errors, context or {}
    )
    return data, errors[key]


def test_plugin_exposes_only_the_composite_validator():
    assert AuscopeCompositePlugin().get_validators() == {
        "composite_repeating_validator": composite_repeating_validator
    }


def test_navl_adapter_serialises_form_extras_and_removes_consumed_values():
    extras = {
        "people-2-name": "Second",
        "people-1-name": "First",
        "unrelated": "kept",
    }
    data, errors = invoke({("people",): "", ("__extras",): extras})
    assert json.loads(data[("people",)]) == [
        {"name": "First"},
        {"name": "Second"},
    ]
    assert extras == {"unrelated": "kept"}
    assert errors == []


def test_navl_adapter_preserves_an_omitted_patch():
    data, errors = invoke({}, {"action": "package_patch"})
    assert ("people",) not in data
    assert errors == []


def test_navl_adapter_treats_ckan_missing_as_omitted_on_create():
    data, errors = invoke({("people",): tk.missing}, {"action": "package_create"})
    assert data[("people",)] == ""
    assert errors == []


def test_navl_adapter_attaches_row_scoped_errors_to_parent_key():
    field = {
        "field_name": "people",
        "subfields": [
            {"field_name": "name", "label": "Name", "validators": "not_empty"},
            {"field_name": "identifier"},
        ],
    }
    data, errors = invoke(
        {("people",): [{"name": "", "identifier": "id"}]}, field=field
    )
    assert json.loads(data[("people",)]) == [{"name": "", "identifier": "id"}]
    assert len(errors) == 1
    assert errors[0].startswith("Name 1:")
