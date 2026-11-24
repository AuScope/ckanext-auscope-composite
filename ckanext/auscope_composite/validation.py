"""Pure validation engine for JSON-backed structured repeating fields."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


class _Omitted:
    pass


OMITTED = _Omitted()
INVALID_INPUT = "Invalid composite value"
ROW_REFERENCE = "auscope-composite-row-reference"


class CompositeValidationError(ValueError):
    """An expected, user-correctable validation failure."""


class StopValidation(Exception):
    """End the validator chain without adding an error."""

    def __init__(self, value: Any):
        self.value = value


@dataclass(frozen=True)
class ValidationIssue:
    """A row-aware validation failure."""

    message: str
    row: int | None = None
    subfield: str | None = None


@dataclass
class CompositeResult:
    """Result returned by :func:`process_composite`."""

    value: str | _Omitted
    rows: list[dict[str, Any]] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)
    consumed_flattened_keys: list[str] = field(default_factory=list)

    @property
    def omitted(self) -> bool:
        return self.value is OMITTED


Validator = Callable[[Any, Mapping[str, Any]], Any]
ValidatorResolver = Callable[[str], Validator]
RowMetadataResolver = Callable[[str], Mapping[str, Any]]


def is_present(value: Any) -> bool:
    """Return whether a value counts as present for Composite rules."""

    if value is None or value is OMITTED:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (Mapping, list, tuple)):
        return bool(value)
    return True


def first_non_empty(value: Any) -> Any:
    """Normalise duplicate POST values to the first non-empty value."""

    if not isinstance(value, (list, tuple)):
        return value
    return next((item for item in value if is_present(item)), value[0] if value else "")


def multiple_values(value: Any) -> list[Any]:
    """Return all non-empty values submitted by a multi-value subfield."""

    values = value if isinstance(value, (list, tuple)) else [value]
    return [item for item in values if is_present(item)]


def parse_json_or_list(value: Any) -> tuple[list[Any] | None, list[ValidationIssue]]:
    """Parse a legacy JSON string or Python list without mutating it."""

    if isinstance(value, str):
        if not value.strip():
            return [], []
        try:
            value = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            return None, [ValidationIssue(INVALID_INPUT)]
    if value is None:
        return [], []
    if not isinstance(value, list):
        return None, [ValidationIssue(INVALID_INPUT)]
    return value, []


def parse_flattened(
    field_name: str,
    values: Mapping[str, Any],
    *,
    multiple_fields: set[str] | frozenset[str] = frozenset(),
) -> tuple[list[tuple[int, dict[str, Any]]], list[str], list[ValidationIssue]]:
    """Reconstruct ordered rows from ``field-index-subfield`` form values."""

    prefix = f"{field_name}-"
    rows: dict[int, dict[str, Any]] = {}
    consumed: list[str] = []
    issues: list[ValidationIssue] = []
    for name, raw_value in values.items():
        if not isinstance(name, str) or not name.startswith(prefix):
            continue
        consumed.append(name)
        remainder = name[len(prefix) :]
        if remainder.startswith("-"):
            unsigned_index, separator, subfield = remainder[1:].partition("-")
            index_text = f"-{unsigned_index}"
        else:
            index_text, separator, subfield = remainder.partition("-")
        if not separator or not subfield:
            issues.append(ValidationIssue(f"Malformed composite form key: {name}"))
            continue
        try:
            index = int(index_text)
        except ValueError:
            issues.append(ValidationIssue(f"Invalid composite row index: {index_text}"))
            continue
        if index < 0:
            issues.append(ValidationIssue(f"Invalid composite row index: {index_text}"))
            continue
        normalised = (
            multiple_values(raw_value)
            if subfield in multiple_fields
            else first_non_empty(raw_value)
        )
        rows.setdefault(index, {})[subfield] = normalised
    return sorted(rows.items()), consumed, issues


def row_is_empty(
    row: Mapping[str, Any], subfields: Sequence[Mapping[str, Any]]
) -> bool:
    """Return whether every configured subfield is empty."""

    return all(
        not is_present(row.get(item.get("field_name", ""))) for item in subfields
    )


def subfield_label(subfield: Mapping[str, Any], row_number: int) -> str:
    label = subfield.get("label")
    if isinstance(label, Mapping) or not label:
        label = subfield.get("field_name", "")
    return f"{label} {row_number}"


def _required_issues(
    row: Mapping[str, Any], subfields: Sequence[Mapping[str, Any]], row_number: int
) -> list[ValidationIssue]:
    issues = []
    for definition in subfields:
        name = definition.get("field_name", "")
        if definition.get("required") and not is_present(row.get(name)):
            issues.append(
                ValidationIssue(
                    f"{subfield_label(definition, row_number)}: Required",
                    row_number,
                    name,
                )
            )
    return issues


def _conditional_issues(
    row: Mapping[str, Any],
    subfields: Sequence[Mapping[str, Any]],
    rules: Sequence[Mapping[str, Any]],
    row_number: int,
) -> list[ValidationIssue]:
    definitions = {item.get("field_name"): item for item in subfields}
    issues = []
    for rule in rules:
        applies = False
        if "when_present" in rule:
            applies = is_present(row.get(rule.get("when_present")))
        elif "when_equals" in rule:
            condition = rule.get("when_equals") or {}
            actual = row.get(condition.get("field"))
            applies = is_present(actual) and str(actual) == str(condition.get("value"))
        if not applies:
            continue
        required = rule.get("require") or []
        if isinstance(required, str):
            required = [required]
        for name in required:
            if is_present(row.get(name)):
                continue
            definition = definitions.get(name, {"field_name": name})
            issues.append(
                ValidationIssue(
                    f"{subfield_label(definition, row_number)}: Required",
                    row_number,
                    name,
                )
            )
    return issues


def _apply_validators(
    row: dict[str, Any],
    subfields: Sequence[Mapping[str, Any]],
    row_number: int,
    resolver: ValidatorResolver | None,
    context: Mapping[str, Any],
) -> list[ValidationIssue]:
    issues = []
    if resolver is None:
        return issues
    for definition in subfields:
        name = definition.get("field_name", "")
        configured = definition.get("validators") or ""
        names = configured.split() if isinstance(configured, str) else list(configured)
        if not names:
            continue
        value = row.get(name, "")
        for validator_name in names:
            try:
                value = resolver(validator_name)(value, context)
            except StopValidation as stop:
                value = stop.value
                break
            except CompositeValidationError as exc:
                issues.append(
                    ValidationIssue(
                        f"{subfield_label(definition, row_number)}: {exc}",
                        row_number,
                        name,
                    )
                )
                break
        row[name] = value
    return issues


def validate_rows(
    indexed_rows: Sequence[tuple[int, Any]],
    *,
    subfields: Sequence[Mapping[str, Any]],
    rules: Sequence[Mapping[str, Any]] = (),
    validator_resolver: ValidatorResolver | None = None,
    context: Mapping[str, Any] | None = None,
    restore_metadata: RowMetadataResolver | None = None,
) -> tuple[list[dict[str, Any]], list[ValidationIssue]]:
    """Validate rows, retain transformations, prune empty rows and keep order."""

    clean_rows = []
    issues = []
    for fallback_number, (source_index, original) in enumerate(indexed_rows, start=1):
        row_number = source_index if source_index >= 1 else fallback_number
        if not isinstance(original, Mapping):
            issues.append(ValidationIssue(INVALID_INPUT, row_number))
            continue
        row = dict(original)
        preserved = {}
        if restore_metadata is not None and ROW_REFERENCE in row:
            reference = row.pop(ROW_REFERENCE)
            try:
                preserved = restore_metadata(reference)
            except CompositeValidationError as exc:
                issues.append(ValidationIssue(str(exc), row_number))
        if not preserved and row_is_empty(row, subfields):
            continue
        required_before = _required_issues(row, subfields, row_number)
        validator_issues = _apply_validators(
            row, subfields, row_number, validator_resolver, context or {}
        )
        issues.extend(required_before)
        issues.extend(validator_issues)
        reported = {issue.subfield for issue in (*required_before, *validator_issues)}
        issues.extend(
            issue for issue in _required_issues(row, subfields, row_number)
            if issue.subfield not in reported
        )
        issues.extend(_conditional_issues(row, subfields, rules, row_number))
        row.update(preserved)
        clean_rows.append(row)
    return clean_rows, issues


def process_composite(
    *,
    field_name: str,
    value: Any = OMITTED,
    flattened: Mapping[str, Any] | None = None,
    subfields: Sequence[Mapping[str, Any]],
    rules: Sequence[Mapping[str, Any]] = (),
    required: bool = False,
    operation: str = "update",
    validator_resolver: ValidatorResolver | None = None,
    context: Mapping[str, Any] | None = None,
    restore_metadata: RowMetadataResolver | None = None,
) -> CompositeResult:
    """Parse, validate and serialise one Composite field.

    ``operation='patch'`` preserves an omitted value. Create and full update treat
    omission as empty. Flattened form values take precedence when present.
    """

    if operation not in {"create", "update", "patch"}:
        raise ValueError(f"Unsupported operation: {operation}")

    form_rows: list[tuple[int, dict[str, Any]]] = []
    consumed: list[str] = []
    parse_issues: list[ValidationIssue] = []
    if flattened is not None:
        multiple_fields = {
            item.get("field_name", "")
            for item in subfields
            if item.get("preset") == "multiple_checkbox" or item.get("multiple")
        }
        form_rows, consumed, parse_issues = parse_flattened(
            field_name, flattened, multiple_fields=multiple_fields
        )

    if form_rows or consumed:
        indexed_rows: Sequence[tuple[int, Any]] = form_rows
    elif value is OMITTED:
        if operation == "patch":
            return CompositeResult(OMITTED, consumed_flattened_keys=consumed)
        indexed_rows = []
    else:
        rows, json_issues = parse_json_or_list(value)
        parse_issues.extend(json_issues)
        if rows is None:
            return CompositeResult("", issues=parse_issues)
        indexed_rows = list(enumerate(rows, start=1))

    rows, validation_issues = validate_rows(
        indexed_rows,
        subfields=subfields,
        rules=rules,
        validator_resolver=validator_resolver,
        context=context,
        restore_metadata=restore_metadata if consumed else None,
    )
    issues = parse_issues + validation_issues
    if required and not rows:
        issues.append(ValidationIssue("Required"))
    serialised = json.dumps(rows, ensure_ascii=False) if rows else ""
    return CompositeResult(serialised, rows, issues, consumed)
