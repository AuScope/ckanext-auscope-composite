import json

import pytest

from ckanext.auscope_composite.validation import (
    INVALID_INPUT,
    OMITTED,
    CompositeValidationError,
    first_non_empty,
    parse_flattened,
    process_composite,
)


AUTHORS = [
    {"field_name": "author_name", "label": "Name", "required": True},
    {"field_name": "author_identifier", "label": "Identifier"},
    {"field_name": "author_identifier_type", "label": "Identifier type"},
]
AUTHOR_RULES = [
    {"when_present": "author_identifier", "require": ["author_identifier_type"]}
]
RELATED = [
    {
        "field_name": "related_resource_url",
        "label": "Related resource URL",
        "validators": "strip url",
    },
    {"field_name": "relation_type", "label": "Relation type", "required": True},
]


def resolver(name):
    validators = {
        "strip": lambda value, context: value.strip(),
        "upper": lambda value, context: value.upper(),
        "url": lambda value, context: (
            value
            if not value or value.startswith(("http://", "https://"))
            else (_ for _ in ()).throw(CompositeValidationError("Invalid URL"))
        ),
    }
    return validators[name]


def result(**kwargs):
    defaults = {
        "field_name": "author",
        "subfields": AUTHORS,
        "operation": "create",
    }
    defaults.update(kwargs)
    return process_composite(**defaults)


def test_data_author_json_string_round_trip_and_unicode():
    value = json.dumps(
        [{"author_name": "Zoë – 地質", "author_identifier": ""}],
        ensure_ascii=False,
    )
    output = result(value=value, rules=AUTHOR_RULES)
    assert json.loads(output.value) == [
        {"author_name": "Zoë – 地質", "author_identifier": ""}
    ]
    assert "Zoë – 地質" in output.value
    assert output.issues == []


def test_python_list_input_is_supported_and_not_mutated():
    supplied = [{"author_name": "  Ada  "}]
    fields = [{"field_name": "author_name", "validators": "strip"}]
    output = result(value=supplied, subfields=fields, validator_resolver=resolver)
    assert output.rows == [{"author_name": "Ada"}]
    assert supplied == [{"author_name": "  Ada  "}]


def test_absent_unvalidated_subfields_are_not_added_to_legacy_json():
    output = result(value=[{"author_name": "Ada"}])
    assert output.rows == [{"author_name": "Ada"}]


def test_flattened_rows_are_sorted_numerically_and_special_characters_survive():
    flattened = {
        "author-10-author_name": "Ten & Co.",
        "author-2-author_name": "Two <Three>",
    }
    output = result(flattened=flattened)
    assert output.rows == [
        {"author_name": "Two <Three>"},
        {"author_name": "Ten & Co."},
    ]
    assert output.consumed_flattened_keys == list(flattened)


@pytest.mark.parametrize(
    ("duplicates", "expected"),
    [(["", "second", "third"], "second"), (["", ""], ""), ([], "")],
)
def test_duplicate_post_values_choose_first_non_empty(duplicates, expected):
    assert first_non_empty(duplicates) == expected


def test_multiple_checkbox_values_are_preserved_as_a_list():
    output = result(
        value="",
        flattened={"author-1-roles": ["", "Creator", "Contact"]},
        subfields=[{"field_name": "roles", "preset": "multiple_checkbox"}],
    )
    assert output.rows == [{"roles": ["Creator", "Contact"]}]


def test_invalid_and_malformed_row_indexes_are_reported_without_crashing():
    rows, consumed, issues = parse_flattened(
        "author",
        {
            "author-nope-author_name": "Bad",
            "author--1-author_name": "Negative",
            "author-1": "Malformed",
        },
    )
    assert rows == []
    assert len(consumed) == 3
    assert [issue.message for issue in issues] == [
        "Invalid composite row index: nope",
        "Invalid composite row index: -1",
        "Malformed composite form key: author-1",
    ]


@pytest.mark.parametrize("value", ["not json", "{}", 42, {"author_name": "Ada"}])
def test_invalid_input_has_stable_error(value):
    output = result(value=value)
    assert output.value == ""
    assert [issue.message for issue in output.issues] == [INVALID_INPUT]


@pytest.mark.parametrize("value", [None, "", "[]", []])
def test_null_and_empty_values_serialise_as_legacy_empty_string(value):
    output = result(value=value)
    assert output.value == ""
    assert output.rows == []


def test_non_mapping_row_is_invalid_but_valid_rows_are_retained():
    output = result(value=["bad", {"author_name": "Ada"}])
    assert output.rows == [{"author_name": "Ada"}]
    assert output.issues[0].message == INVALID_INPUT
    assert output.issues[0].row == 1


def test_required_subfield_error_keeps_row_and_field_reference():
    output = result(value=[{"author_identifier": "0000-0001"}])
    issue = output.issues[0]
    assert issue.message == "Name 1: Required"
    assert (issue.row, issue.subfield) == (1, "author_name")


@pytest.mark.parametrize("empty", ["  ", [], {}])
def test_empty_containers_and_strings_are_not_present(empty):
    assert result(value=[{"author_name": empty}]).rows == []
    assert result(value=[{"author_name": empty, "author_identifier": "123"}]).issues[
        0
    ].message == "Name 1: Required"


def test_required_field_must_stay_present_after_normalization():
    output = result(
        value=[{"name": "discarded by normalizer"}],
        subfields=[{"field_name": "name", "required": True, "validators": "empty"}],
        validator_resolver=lambda _name: lambda _value, _context: [],
    )
    assert [issue.message for issue in output.issues] == ["name 1: Required"]


def test_localised_label_falls_back_to_field_name():
    fields = [
        {"field_name": "name", "label": {"en": "Name"}, "required": True},
        {"field_name": "identifier"},
    ]
    output = result(value=[{"identifier": "present"}], subfields=fields)
    assert output.issues[0].message == "name 1: Required"


def test_when_present_rule_models_data_author_identifier_contract():
    output = result(
        value=[{"author_name": "Ada", "author_identifier": "0000-0001"}],
        rules=AUTHOR_RULES,
    )
    assert output.issues[0].message == "Identifier type 1: Required"
    assert output.issues[0].subfield == "author_identifier_type"


def test_when_equals_and_string_require_are_supported():
    output = result(
        value=[{"author_name": "Ada", "kind": 2}],
        rules=[
            {
                "when_equals": {"field": "kind", "value": "2"},
                "require": "author_identifier",
            }
        ],
    )
    assert output.issues[0].message == "Identifier 1: Required"


def test_configured_validators_run_in_order_and_preserve_transformation():
    fields = [{"field_name": "code", "label": "Code", "validators": "strip upper"}]
    output = result(
        value=[{"code": " ab-1 "}],
        subfields=fields,
        validator_resolver=resolver,
    )
    assert output.rows == [{"code": "AB-1"}]
    assert json.loads(output.value) == output.rows


def test_sample_related_resource_validator_error_is_row_scoped():
    output = result(
        field_name="related_resource",
        value=[{"related_resource_url": "example.org", "relation_type": "IsCitedBy"}],
        subfields=RELATED,
        validator_resolver=resolver,
    )
    assert output.issues[0].message == "Related resource URL 1: Invalid URL"
    assert output.issues[0].subfield == "related_resource_url"


def test_empty_rows_are_removed_but_unknown_metadata_on_nonempty_row_is_preserved():
    output = result(
        value=[
            {"author_name": "", "author_identifier": None},
            {"author_name": "Ada", "consumer_extension": "kept"},
        ]
    )
    assert output.rows == [
        {"author_name": "Ada", "consumer_extension": "kept"}
    ]


def test_omitted_patch_is_unchanged():
    output = result(value=OMITTED, operation="patch")
    assert output.omitted
    assert output.value is OMITTED
    assert output.issues == []


@pytest.mark.parametrize("operation", ["create", "update"])
def test_omitted_create_and_full_update_clear_optional_value(operation):
    output = result(value=OMITTED, operation=operation)
    assert output.value == ""
    assert not output.omitted


def test_explicit_empty_patch_clears_value():
    output = result(value="", operation="patch")
    assert output.value == ""
    assert not output.omitted


def test_required_parent_reports_empty_after_empty_row_cleanup():
    output = result(value=[{"author_name": ""}], required=True)
    assert [issue.message for issue in output.issues] == ["Required"]


def test_flattened_field_takes_precedence_over_existing_raw_value():
    output = result(
        value='[{"author_name": "Old"}]',
        flattened={"author-0-author_name": "New"},
    )
    assert output.rows == [{"author_name": "New"}]


def test_unrelated_flattened_values_do_not_clear_patch():
    output = result(
        value=OMITTED,
        operation="patch",
        flattened={"title": "Changed"},
    )
    assert output.omitted


def test_unknown_operation_fails_fast():
    with pytest.raises(ValueError, match="Unsupported operation"):
        result(value=[], operation="delete")
