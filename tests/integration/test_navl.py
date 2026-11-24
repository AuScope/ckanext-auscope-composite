import json
from types import SimpleNamespace

import pytest

ckan = pytest.importorskip("ckan")

import ckan.plugins.toolkit as tk  # noqa: E402
from ckan.lib.navl.dictization_functions import StopOnError  # noqa: E402
from ckanext.auscope_composite.navl import (  # noqa: E402
    composite_repeating_validator,
)
from ckanext.auscope_composite.plugin import AuscopeCompositePlugin  # noqa: E402
from ckanext.auscope_composite.row_metadata import composite_form_rows  # noqa: E402
from ckanext.auscope_composite.validation import ROW_REFERENCE  # noqa: E402
from flask import Flask  # noqa: E402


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


def test_navl_validator_signatures_and_stop(monkeypatch):
    def scalar(value):
        return value.strip()

    def with_context(value, context):
        return value + context["suffix"]

    def with_data(key, data, _errors, _context):
        data[key] = data[key].upper()
        raise StopOnError()

    def unreachable(_value):
        raise AssertionError("Validator chain did not stop")

    validators = dict(
        scalar=scalar, with_context=with_context, with_data=with_data,
        unreachable=unreachable,
    )
    monkeypatch.setattr(tk, "get_validator", validators.__getitem__)
    field = {"field_name": "people", "subfields": [
        {"field_name": "name",
         "validators": "scalar with_context with_data unreachable"}
    ]}
    data, errors = invoke({("people",): [{"name": " Ada "}]}, {"suffix": " B"}, field)
    assert json.loads(data[("people",)]) == [{"name": "ADA B"}]
    assert not errors


@pytest.mark.parametrize("failure", [TypeError, ValueError])
def test_unexpected_validator_error_is_raised_once(monkeypatch, failure):
    calls = []

    def broken(value):
        calls.append(value)
        raise failure("internal failure")

    monkeypatch.setattr(tk, "get_validator", lambda _name: broken)
    field = {"field_name": "people", "subfields": [
        {"field_name": "name", "validators": "broken"}
    ]}
    with pytest.raises(failure, match="internal failure"):
        invoke({("people",): [{"name": "Ada"}]}, field=field)
    assert calls == ["Ada"]


def test_only_current_record_metadata_can_be_restored():
    app = Flask(__name__)
    app.secret_key = b"composite-tests"
    people = [{"name": "Ada", "imported": {"owner": "source"}}]
    fields = FIELD["subfields"]
    with app.app_context():
        [row] = composite_form_rows(
            "people", fields, {"id": "id-1", "people": people}, 0
        )
        token = row[ROW_REFERENCE]
        native = SimpleNamespace(id="id-1", extras={}, people=json.dumps(people))
        wrong_record = SimpleNamespace(id="id-2", extras={"people": people})
        current = SimpleNamespace(id="id-1", extras={"people": people})
        changed = SimpleNamespace(
            id="id-1", extras={"people": [{**people[0], "name": "New"}]}
        )
        for package, reference, expect_error in (
            (native, token, False),
            (wrong_record, token, True),
            (current, "modified", True),
            (changed, token, True),
        ):
            data, errors = invoke({("__extras",): {
                "people-2-name": "Edited",
                f"people-2-{ROW_REFERENCE}": reference,
            }}, {"package": package})
            assert bool(errors) is expect_error
            restored = json.loads(data[("people",)])[0]
            expected = {"name": "Edited"}
            if not expect_error:
                expected["imported"] = people[0]["imported"]
            assert restored == expected

        _, errors = invoke({("__extras",): {
            "people-1-name": "First", f"people-1-{ROW_REFERENCE}": token,
            "people-2-name": "Second", f"people-2-{ROW_REFERENCE}": token,
        }}, {"package": current})
        assert len(errors) == 1
