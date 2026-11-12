import json

from ckanext.auscope_composite.helpers import (
    composite_error_list,
    composite_is_mail,
    composite_is_safe_url,
    composite_repeating_get_value_dict_list,
)


FIELDS = [
    {"field_name": "name"},
    {"field_name": "roles", "preset": "multiple_checkbox"},
]


def rows(data, blanks=1, include_empty=True):
    return composite_repeating_get_value_dict_list(
        "people", FIELDS, data, blanks, include_empty
    )


def test_helper_reads_json_list_and_legacy_single_dictionary():
    assert rows({"people": '[{"name": "Ada"}]'}) == [{"name": "Ada"}]
    assert rows({"people": '{"name": "Grace"}'}) == [{"name": "Grace"}]


def test_helper_reads_python_list_without_mutating_it():
    supplied = [{"name": "Ada"}]
    assert rows({"people": supplied}) == supplied
    assert supplied == [{"name": "Ada"}]


def test_flattened_validation_error_values_take_precedence_over_stored_json():
    data = {
        "people": json.dumps([{"name": "Stored"}]),
        "people-2-name": "Second",
        "people-1-name": "First",
    }
    assert rows(data) == [{"name": "First"}, {"name": "Second"}]


def test_helper_preserves_multiple_checkbox_values():
    data = {"people-1-roles": ["Creator", "Contact"]}
    assert rows(data) == [{"roles": ["Creator", "Contact"]}]


def test_blank_rows_are_configurable_and_excluded_from_display():
    assert rows({}, blanks=0) == []
    assert rows({}, blanks=2) == [
        {"name": "", "roles": ""},
        {"name": "", "roles": ""},
    ]
    assert rows({"people": '[{"name": ""}]'}, include_empty=False) == []


def test_malformed_json_renders_no_rows_instead_of_raising():
    assert rows({"people": "not-json"}, blanks=0) == []


def test_error_and_email_helpers_normalise_template_inputs():
    assert composite_error_list({"people": "Required"}, "people") == ["Required"]
    assert composite_error_list({"people": ["One", "Two"]}, "people") == [
        "One",
        "Two",
    ]
    assert composite_is_mail("ada@example.test")
    assert not composite_is_mail("not-an-email")
    assert composite_is_safe_url("https://example.test/path")
    assert not composite_is_safe_url("javascript:alert(1)")
