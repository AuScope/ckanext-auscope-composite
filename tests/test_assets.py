import json
from pathlib import Path

import ckanext.auscope_composite


PACKAGE_DIR = Path(ckanext.auscope_composite.__file__).parent


def test_preset_uses_namespaced_templates_and_phase_one_validator():
    preset_file = PACKAGE_DIR / "presets.json"
    preset = json.loads(preset_file.read_text(encoding="utf-8"))["presets"][0]
    assert preset["preset_name"] == "composite_repeating"
    assert preset["values"] == {
        "form_snippet": (
            "scheming/form_snippets/auscope_composite/composite_repeating.html"
        ),
        "display_snippet": (
            "scheming/display_snippets/auscope_composite/composite_repeating.html"
        ),
        "validators": "composite_repeating_validator",
    }


def test_javascript_is_instance_scoped_and_exposes_widget_hooks():
    script = (PACKAGE_DIR / "assets/js/auscope-composite.js").read_text(
        encoding="utf-8"
    )
    assert "ckan.module('auscope-composite'" in script
    assert "$(document)" not in script
    assert ".auscopeComposite" in script
    assert "initializeModules" in script
    assert "initializeElement" in script
    assert "auscope-composite:row-added" not in script
    assert "'auscope-composite:' + name" in script
    assert "trigger('focus')" in script


def test_css_is_namespaced_and_contains_no_external_assets_or_important_rules():
    stylesheet = (PACKAGE_DIR / "assets/css/auscope-composite.css").read_text(
        encoding="utf-8"
    )
    assert ".auscope-composite" in stylesheet
    assert "@media (max-width:" in stylesheet
    assert "url(" not in stylesheet
    assert "!important" not in stylesheet


def test_legacy_template_names_are_thin_compatibility_aliases():
    form_alias = (
        PACKAGE_DIR
        / "templates/scheming/form_snippets/composite_repeating_field.html"
    )
    display_alias = (
        PACKAGE_DIR
        / "templates/scheming/display_snippets/composite_repeating.html"
    )
    assert "auscope_composite/composite_repeating.html" in form_alias.read_text(
        encoding="utf-8"
    )
    assert "auscope_composite/composite_repeating.html" in display_alias.read_text(
        encoding="utf-8"
    )
