"""Narrow CKAN registration for Composite validation and UI components."""

import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit

from ckanext.auscope_composite import helpers
from ckanext.auscope_composite.navl import composite_repeating_validator
from ckanext.auscope_composite.row_metadata import composite_form_rows


class AuscopeCompositePlugin(plugins.SingletonPlugin):
    """Expose Composite validators, helpers, templates and Webassets."""

    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITemplateHelpers)

    def update_config(self, config_):
        toolkit.add_template_directory(config_, "templates")
        toolkit.add_resource("assets", "auscope_composite")

    def get_validators(self):
        return {"composite_repeating_validator": composite_repeating_validator}

    def get_helpers(self):
        return {
            "composite_repeating_get_value_dict_list": (
                helpers.composite_repeating_get_value_dict_list
            ),
            "composite_get_label_dict": helpers.composite_get_label_dict,
            "composite_get_choices_dict": helpers.composite_get_choices_dict,
            "composite_get_name_list": helpers.composite_get_name_list,
            "composite_is_list": helpers.composite_is_list,
            "composite_is_mail": helpers.composite_is_mail,
            "auscope_composite_value_is_present": (
                helpers.composite_value_is_present
            ),
            "auscope_composite_is_safe_url": helpers.composite_is_safe_url,
            "auscope_composite_error_list": helpers.composite_error_list,
            "auscope_composite_form_rows": composite_form_rows,
            "auscope_composite_subfield_data": helpers.composite_subfield_data,
        }
