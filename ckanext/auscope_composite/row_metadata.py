"""Keep API-only data attached to its stored row during a dataset form edit."""

import hmac
import json
from collections import defaultdict, deque

from flask import current_app

from ckanext.auscope_composite.helpers import composite_repeating_get_value_dict_list
from ckanext.auscope_composite.validation import ROW_REFERENCE, CompositeValidationError


def _reference(dataset_id, field_name, row):
    payload = json.dumps([dataset_id, field_name, row], sort_keys=True).encode()
    secret = current_app.secret_key
    if isinstance(secret, str):
        secret = secret.encode()
    return hmac.digest(secret, payload, "sha256").hex()


def _unknown(row, subfields):
    known = {field["field_name"] for field in subfields}
    return {name: value for name, value in row.items() if name not in known}


def composite_form_rows(field_name, subfields, data, blank_count):
    rows = composite_repeating_get_value_dict_list(
        field_name, subfields, data, blank_count
    )
    prefix = f"{field_name}-"
    if any(isinstance(name, str) and name.startswith(prefix) for name in data):
        # Redisplay the submitted references after any form validation failure.
        return rows
    dataset_id = data.get("id")
    for row in rows:
        reference = ""
        if dataset_id and _unknown(row, subfields):
            reference = _reference(dataset_id, field_name, row)
        row[ROW_REFERENCE] = reference
    return rows


def metadata_restorer(package, field_name, subfields):
    """Resolve each reference once using the record CKAN authorized for update."""
    available = None

    def restore(reference):
        nonlocal available
        if available is None:
            available = defaultdict(deque)
            if package is not None:
                # Custom dataset fields live in extras. Some fields are native.
                value = package.extras.get(field_name)
                if field_name not in package.extras:
                    value = getattr(package, field_name, None)
                rows = composite_repeating_get_value_dict_list(
                    field_name, subfields, {field_name: value}, 0
                )
                for row in rows:
                    metadata = _unknown(row, subfields)
                    if metadata:
                        token = _reference(package.id, field_name, row)
                        available[token].append(metadata)
        if isinstance(reference, str) and available.get(reference):
            return available[reference].popleft()
        raise CompositeValidationError(
            "A repeating row has changed since this form was opened. "
            "Reload the record and try again."
        )

    return restore
