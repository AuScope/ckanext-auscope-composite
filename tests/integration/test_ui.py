import importlib.metadata
import json
import os
import re

import pytest

scheming = pytest.importorskip("ckanext.scheming")

import ckan.plugins as plugins  # noqa: E402
import ckan.plugins.toolkit as tk  # noqa: E402
from ckan.tests import factories  # noqa: E402
from ckan.tests.helpers import call_action  # noqa: E402

import ckanext.auscope_composite  # noqa: E402
from ckanext.auscope_composite.plugin import AuscopeCompositePlugin  # noqa: E402


PACKAGE_DIR = os.path.dirname(ckanext.auscope_composite.__file__)
SCHEMA = "ckanext.auscope_composite:examples/composite_schema.yaml"
PRESETS = "ckanext.scheming:presets.json ckanext.auscope_composite:presets.json"

pytestmark = [
    pytest.mark.usefixtures("with_plugins"),
    pytest.mark.ckan_config(
        "ckan.plugins", "auscope_composite scheming_datasets"
    ),
    pytest.mark.ckan_config("scheming.dataset_schemas", SCHEMA),
    pytest.mark.ckan_config("scheming.presets", PRESETS),
]


@pytest.fixture
def sysadmin_headers():
    user = factories.SysadminWithToken()
    return {"Authorization": user["token"]}


def test_entry_point_and_plugin_resources_are_registered():
    entry_points = list(
        importlib.metadata.entry_points(
            group="ckan.plugins", name="auscope_composite"
        )
    )
    assert len(entry_points) == 1
    assert entry_points[0].load() is AuscopeCompositePlugin
    assert plugins.plugin_loaded("auscope_composite")

    template_paths = [
        os.path.realpath(path) for path in tk.config["computed_template_paths"]
    ]
    assert os.path.realpath(os.path.join(PACKAGE_DIR, "templates")) in template_paths


@pytest.mark.usefixtures("clean_db")
def test_create_form_renders_multiple_independent_composites(app, sysadmin_headers):
    response = app.get("/auscope-composite-example/new", headers=sysadmin_headers)
    body = response.text
    assert response.status_code == 200
    assert body.count('data-module="auscope-composite"') == 2
    assert 'data-module-field-name="author"' in body
    assert 'name="author-1-author_name"' in body
    assert 'data-module-field-name="related_resource"' in body
    assert 'name="related_resource-__index__-relation_type"' in body
    assert 'data-composite-add' in body
    assert 'data-composite-remove' in body
    assert 'aria-expanded="true"' in body
    assert 'data-show-if-field="relation_type"' in body


@pytest.mark.usefixtures("clean_db")
def test_edit_form_preserves_existing_json_values(app, sysadmin_headers):
    author = {
        "author_name": "Ada Lovelace",
        "author_identifier": "https://orcid.org/0000-0001",
        "author_identifier_type": "ORCID",
        "author_email": "ada@example.test",
    }
    created = call_action(
        "package_create",
        type="auscope-composite-example",
        name="composite-edit-values",
        title="Composite edit values",
        author=json.dumps([author]),
    )
    response = app.get(
        f'/auscope-composite-example/edit/{created["name"]}',
        headers=sysadmin_headers,
    )
    assert response.status_code == 200
    assert 'value="Ada Lovelace"' in response.text
    assert 'value="https://orcid.org/0000-0001"' in response.text
    assert re.search(
        r'<option value="ORCID"\s+selected(?:="selected")?\s*>', response.text
    )


@pytest.mark.usefixtures("clean_db")
def test_display_renders_links_email_choices_and_omits_empty_values(app):
    author = {
        "author_name": "Ada Lovelace",
        "author_identifier": "https://orcid.org/0000-0001",
        "author_identifier_type": "ORCID",
        "author_email": "ada@example.test",
    }
    created = call_action(
        "package_create",
        type="auscope-composite-example",
        name="composite-display-values",
        title="Composite display values",
        author=json.dumps([author]),
        related_resource="",
    )
    response = app.get(f'/auscope-composite-example/{created["name"]}')
    body = response.text
    assert response.status_code == 200
    assert "Ada Lovelace" in body
    assert 'href="https://orcid.org/0000-0001"' in body
    assert 'href=mailto:ada@example.test' in body
    assert "ORCID" in body
    assert body.count('class="auscope-composite-display"') == 1


def test_form_template_renders_parent_validation_feedback(app):
    field = {
        "field_name": "people",
        "label": "People",
        "row_label": "Person",
        "required": True,
        "subfields": [{"field_name": "name", "label": "Name"}],
    }
    with app.flask_app.test_request_context("/dataset/new"):
        rendered = tk.render(
            "scheming/form_snippets/auscope_composite/composite_repeating.html",
            extra_vars={
                "field": field,
                "data": {"people": '[{"name": ""}]'},
                "errors": {"people": ["Name 1: Required"]},
            },
        )
    assert 'role="alert"' in rendered
    assert "Name 1: Required" in rendered


def test_display_delegates_custom_snippets_and_hides_configured_fields(app):
    field = {
        "field_name": "details",
        "label": "Details",
        "subfields": [
            {
                "field_name": "custom",
                "label": "Custom",
                "display_snippet": "text.html",
            },
            {
                "field_name": "secret",
                "label": "Secret",
                "display_snippet": None,
            },
            {"field_name": "empty", "label": "Empty"},
        ],
    }
    with app.flask_app.test_request_context("/dataset/example"):
        rendered = tk.render(
            "scheming/display_snippets/auscope_composite/composite_repeating.html",
            extra_vars={
                "field": field,
                "data": {
                    "details": json.dumps(
                        [{"custom": "Delegated", "secret": "Hidden", "empty": ""}]
                    )
                },
            },
        )
    assert "Delegated" in rendered
    assert "Hidden" not in rendered
    assert "Empty" not in rendered
