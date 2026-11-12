"""Narrow CKAN/NAVL adapter for the pure Composite validation engine."""

from __future__ import annotations

from typing import Any

import ckan.plugins.toolkit as tk

from ckanext.auscope_composite.validation import OMITTED, process_composite

try:
    from ckanext.scheming.validation import scheming_validator
except ImportError:  # Allows installation before the optional Scheming plugin.
    def scheming_validator(function):
        return function


def _operation(context: dict[str, Any]) -> str:
    action = context.get("action") or context.get("ckan.action")
    if action == "package_patch":
        return "patch"
    if action == "package_create":
        return "create"
    return "update"


def _required(field: dict[str, Any]) -> bool:
    return bool(field.get("required"))


def _resolver(name: str):
    navl_validator = tk.get_validator(name)

    def invoke(value, context):
        key = ("__composite_value__",)
        data = {key: value}
        errors: dict[tuple[str, ...], list[str]] = {key: []}
        try:
            navl_validator(key, data, errors, context)
        except TypeError:
            try:
                transformed = navl_validator(value, context)
            except TypeError:
                transformed = navl_validator(value)
            return value if transformed is None else transformed
        if errors.get(key):
            raise ValueError("; ".join(str(item) for item in errors[key]))
        return data.get(key, value)

    return invoke


@scheming_validator
def composite_repeating_validator(field, schema):
    """Build the Scheming parent-field validator used by consumer schemas."""

    del schema

    def validator(key, data, errors, context):
        extras_key = key[:-1] + ("__extras",)
        extras = data.get(extras_key)
        raw = data[key] if key in data else OMITTED
        if raw is tk.missing:
            raw = OMITTED
        result = process_composite(
            field_name=key[-1],
            value=raw,
            flattened=extras,
            subfields=field.get("subfields", []),
            rules=field.get("composite_rules", []),
            required=_required(field),
            operation=_operation(context),
            validator_resolver=_resolver,
            context=context,
        )
        if not result.omitted:
            data[key] = result.value
        for name in result.consumed_flattened_keys:
            if extras is not None:
                extras.pop(name, None)
        for issue in result.issues:
            errors.setdefault(key, []).append(issue.message)

    return validator
