"""Full CKAN action/storage contracts for representative AuScope schemas."""

import json
import re

import pytest

pytest.importorskip("ckanext.scheming")

from ckan import model  # noqa: E402
from ckan.plugins.toolkit import ValidationError  # noqa: E402
from ckan.tests import factories  # noqa: E402
from ckan.tests.helpers import call_action  # noqa: E402

from ckanext.auscope_composite.validation import ROW_REFERENCE  # noqa: E402


SCHEMAS = " ".join(
    [
        "file:///srv/app/src_extensions/ckanext-auscope-composite/"
        "tests/functional/schemas/data.yaml",
        "file:///srv/app/src_extensions/ckanext-auscope-composite/"
        "tests/functional/schemas/sample.yaml",
        "file:///srv/app/src_extensions/ckanext-auscope-composite/"
        "tests/functional/schemas/pidinst.yaml",
    ]
)
PRESETS = " ".join(
    [
        "ckanext.scheming:presets.json",
        "ckanext.auscope_composite:presets.json",
    ]
)

pytestmark = [
    pytest.mark.usefixtures("with_plugins"),
    pytest.mark.ckan_config(
        "ckan.plugins", "auscope_composite scheming_datasets"
    ),
    pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMAS),
    pytest.mark.ckan_config("scheming.presets", PRESETS),
]


AUTHOR = {
    "author_name": "Ada Lovelace",
    "author_name_type": "Personal",
    "author_affiliation": "Analytical Engine Institute",
    "author_affiliation_identifier": "https://ror.org/012345678",
    "author_affiliation_identifier_type": "ROR",
    "author_identifier_type": "ORCID",
    "author_identifier": "https://orcid.org/0000-0000-0000-0001",
    "author_email": "ada@example.test",
}

RELATED = {
    "related_resource_type": "Dataset",
    "related_resource_url": "https://example.test/dataset/one",
    "related_resource_title": "Related dataset",
    "relation_type": "IsPartOf",
}

MODEL = {
    "model_name": "Broadband Seismometer",
    "model_identifier": "urn:example:model:one",
    "model_identifier_type": "URN",
}

ALTERNATE = {
    "alternate_identifier_type": "SerialNumber",
    "alternate_identifier_name": "",
    "alternate_identifier": "SN-001",
}


def create(dataset_type, name, **values):
    return call_action(
        "package_create",
        type=dataset_type,
        name=name,
        title=name.replace("-", " ").title(),
        **values,
    )


@pytest.mark.usefixtures("clean_db", "clean_index")
class TestDataAuthors:
    def test_json_input_output_and_core_column_storage(self):
        created = create(
            "auscope-data-composite-test",
            "functional-data-json",
            author=json.dumps([AUTHOR]),
        )
        assert isinstance(created["author"], str)
        assert json.loads(created["author"]) == [AUTHOR]

        shown = call_action("package_show", id=created["id"])
        assert shown["author"] == created["author"]
        package = model.Package.get(created["id"])
        assert package.author == created["author"]
        assert "author" not in package.extras

    def test_python_list_input_unicode_and_empty_row_cleanup(self):
        unicode_author = dict(AUTHOR, author_name="Zoë – 地質 & Co.")
        empty = {key: "" for key in AUTHOR}
        created = create(
            "auscope-data-composite-test",
            "functional-data-list",
            author=[unicode_author, empty],
        )
        assert json.loads(created["author"]) == [unicode_author]
        assert "Zoë – 地質 & Co." in created["author"]

    def test_native_column_edit_retains_api_only_keys(self, app):
        author = {**AUTHOR, "external_metadata": {"source": "author-import"}}
        created = create(
            "auscope-data-composite-test", "native-author", author=[author]
        )
        user = factories.SysadminWithToken()
        edit_url = "/auscope-data-composite-test/edit/native-author"
        page = app.get(edit_url, headers={"Authorization": user["token"]})
        assert page.status_code == 200
        assert "author-import" not in page.text
        name = f"author-1-{ROW_REFERENCE}"
        match = re.search(rf'name="{name}"\s+value="([0-9a-f]{{64}})"', page.text)
        assert match

        modified = {**AUTHOR, "author_name": "Edited Author"}
        flattened = {f"author-2-{key}": value for key, value in modified.items()}
        flattened[f"author-2-{ROW_REFERENCE}"] = match[1]
        with app.flask_app.test_request_context(edit_url):
            call_action(
                "package_update", id=created["id"], name=created["name"],
                title=created["title"], **flattened,
            )
        stored = model.Package.get(created["id"]).author
        assert json.loads(stored) == [{**author, "author_name": "Edited Author"}]

    def test_required_and_conditional_errors_keep_field_references(self):
        invalid = dict(AUTHOR, author_name="", author_identifier_type="")
        with pytest.raises(ValidationError) as exc_info:
            create(
                "auscope-data-composite-test",
                "functional-data-invalid",
                author=[invalid],
            )
        messages = exc_info.value.error_dict["author"]
        assert any("Author Name 1: Required" in message for message in messages)
        assert any(
            "Author Identifier Type 1: Required" in message for message in messages
        )


@pytest.mark.usefixtures("clean_db", "clean_index")
class TestSampleRelatedResources:
    def test_storage_order_full_update_and_partial_patch(self):
        created = create(
            "auscope-sample-composite-test",
            "functional-sample-update",
            related_resource=json.dumps([RELATED]),
        )
        package = model.Package.get(created["id"])
        assert json.loads(package.extras["related_resource"]) == [RELATED]

        second = dict(
            RELATED,
            related_resource_url="https://example.test/dataset/two",
            related_resource_title="Second",
        )
        updated = call_action(
            "package_update",
            **dict(created, title="Full update", related_resource=[second, RELATED]),
        )
        assert json.loads(updated["related_resource"]) == [second, RELATED]

        patched = call_action(
            "package_patch", id=created["id"], title="Unrelated patch"
        )
        assert json.loads(patched["related_resource"]) == [second, RELATED]

    def test_flattened_form_input_and_transformed_values(self):
        flattened = {
            f"related_resource-2-{key}": value for key, value in RELATED.items()
        }
        flattened.update(
            {
                f"related_resource-1-{key}": value
                for key, value in dict(
                    RELATED, related_resource_title="  First  "
                ).items()
            }
        )
        created = create(
            "auscope-sample-composite-test",
            "functional-sample-form",
            **flattened,
        )
        rows = json.loads(created["related_resource"])
        assert [row["related_resource_title"] for row in rows] == [
            "  First  ",
            "Related dataset",
        ]

    def test_invalid_url_reports_row_and_subfield(self):
        with pytest.raises(ValidationError) as exc_info:
            create(
                "auscope-sample-composite-test",
                "functional-sample-invalid",
                related_resource=[
                    dict(RELATED, related_resource_url="not-a-url")
                ],
            )
        messages = exc_info.value.error_dict["related_resource"]
        assert any("Related Resource URL 1" in message for message in messages)


@pytest.mark.usefixtures("clean_db", "clean_index")
class TestPidinstCompositeContracts:
    def test_when_present_and_when_equals_rules(self):
        with pytest.raises(ValidationError) as model_error:
            create(
                "auscope-pidinst-composite-test",
                "functional-pidinst-model-invalid",
                model=[dict(MODEL, model_identifier_type="")],
                alternate_identifier_obj=[ALTERNATE],
            )
        assert any(
            "Model Identifier Type 1: Required" in message
            for message in model_error.value.error_dict["model"]
        )

        with pytest.raises(ValidationError) as alternate_error:
            create(
                "auscope-pidinst-composite-test",
                "functional-pidinst-alternate-invalid",
                model=[MODEL],
                alternate_identifier_obj=[
                    dict(
                        ALTERNATE,
                        alternate_identifier_type="Other",
                        alternate_identifier_name="",
                    )
                ],
            )
        assert any(
            "Alternate Identifier Name 1: Required" in message
            for message in alternate_error.value.error_dict["alternate_identifier_obj"]
        )

    def test_multiple_checkbox_dropdown_and_textarea_values_persist(self):
        controls = {
            "control_kind": "Detailed",
            "capabilities": ["Remote", "Automated"],
            "notes": "Line one\nLine two",
            "detail": "Unicode Ω",
        }
        created = create(
            "auscope-pidinst-composite-test",
            "functional-pidinst-controls",
            model=[MODEL],
            alternate_identifier_obj=[ALTERNATE],
            interaction_controls=[controls],
        )
        assert json.loads(created["interaction_controls"]) == [controls]

    def test_explicit_empty_patch_clears_optional_composite(self):
        created = create(
            "auscope-pidinst-composite-test",
            "functional-pidinst-clear",
            model=[MODEL],
            alternate_identifier_obj=[ALTERNATE],
            instrument_type=[
                {
                    "instrument_type_name": "Seismometer",
                    "instrument_type_identifier": "https://example.test/type/one",
                    "instrument_type_identifier_type": "URI",
                }
            ],
        )
        patched = call_action(
            "package_patch", id=created["id"], instrument_type=""
        )
        assert patched["instrument_type"] == ""
