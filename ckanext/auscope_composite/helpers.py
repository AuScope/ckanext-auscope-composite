"""Template helpers for Composite form and display snippets."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from ckanext.auscope_composite.validation import is_present, parse_flattened

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z0-9]+$")


def _parsed_value(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, Mapping):
        return [dict(value)]
    if not isinstance(value, str) or not value.strip():
        return []
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return []
    if isinstance(parsed, Mapping):
        return [dict(parsed)]
    return parsed if isinstance(parsed, list) else []


def composite_repeating_get_value_dict_list(
    field_name: str,
    subfields: Sequence[Mapping[str, Any]],
    data: Mapping[str, Any] | None,
    field_blanks: int = 1,
    include_empty: bool = True,
) -> list[dict[str, Any]]:
    """Return form rows from flattened input or legacy JSON/list storage.

    This keeps the public helper name used by Data, Sample and PIDINST templates.
    Malformed values are left to the validator and render as no rows here.
    """

    data = data or {}
    multiple_fields = {
        item.get("field_name", "")
        for item in subfields
        if item.get("preset") == "multiple_checkbox" or item.get("multiple")
    }
    flattened, consumed, _issues = parse_flattened(
        field_name, data, multiple_fields=multiple_fields
    )
    if consumed:
        rows = [dict(row) for _index, row in flattened]
    else:
        rows = [
            dict(row)
            for row in _parsed_value(data.get(field_name))
            if isinstance(row, Mapping)
        ]

    if not include_empty:
        names = [item.get("field_name", "") for item in subfields]
        return [
            row
            for row in rows
            if any(is_present(row.get(name)) for name in names)
        ]

    if not rows:
        try:
            blank_count = max(0, int(field_blanks))
        except (TypeError, ValueError):
            blank_count = 1
        rows = [
            {item.get("field_name", ""): "" for item in subfields}
            for _unused in range(blank_count)
        ]
    return rows


def composite_get_label_dict(fields: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        item.get("field_name", ""): item.get("label", item.get("field_name", ""))
        for item in fields
        if item.get("field_name")
    }


def composite_get_choices_dict(
    fields: Sequence[Mapping[str, Any]],
) -> dict[str, list[Mapping[str, Any]]]:
    return {
        item.get("field_name", ""): item.get("choices", [])
        for item in fields
        if item.get("field_name")
    }


def composite_get_name_list(fields: Sequence[Mapping[str, Any]]) -> list[str]:
    return [item.get("field_name", "") for item in fields if item.get("field_name")]


def composite_is_list(value: Any) -> bool:
    return isinstance(value, list)


def composite_is_mail(value: Any) -> bool:
    return isinstance(value, str) and bool(EMAIL_PATTERN.fullmatch(value))


def composite_value_is_present(value: Any) -> bool:
    return is_present(value)


def composite_is_safe_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlsplit(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def composite_error_list(errors: Mapping[str, Any] | None, key: str) -> list[str]:
    """Return a predictable list for CKAN's string/list error variants."""

    if not errors:
        return []
    value = errors.get(key, [])
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def composite_subfield_data(field_name: str, value: Any) -> dict[str, Any]:
    """Build the standard Scheming data mapping for a custom display snippet."""

    return {field_name: value}
