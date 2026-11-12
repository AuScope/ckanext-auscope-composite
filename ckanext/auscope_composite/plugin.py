"""CKAN plugin registration for the Composite validator."""

import ckan.plugins as plugins

from ckanext.auscope_composite.navl import composite_repeating_validator


class AuscopeCompositePlugin(plugins.SingletonPlugin):
    """Expose the validator without overriding CKAN actions or authorisation."""

    plugins.implements(plugins.IValidators)

    def get_validators(self):
        return {"composite_repeating_validator": composite_repeating_validator}
