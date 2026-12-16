"""Compare complete field outcomes without interpreting any technical text."""

import json
from decimal import Decimal

from .tables import Row

BANDS = ("excitation_nm", "excitation_ranges_nm", "sted_depletion_nm")
OBJECTIVE = ("magnification", "numerical_aperture", "immersion_medium")


class Duplicate(ValueError):
    """Repeated members are errors even when the underlying sets agree."""


def number(value: object) -> Decimal:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("expected a JSON number")
    return value


def label(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("expected a component or immersion label")
    return value


def member(kind: str, item: object) -> tuple:
    if kind == "objectives":
        if not isinstance(item, dict) or set(item) != set(OBJECTIVE):
            raise ValueError("incomplete objective")
        return (
            number(item[OBJECTIVE[0]]),
            number(item[OBJECTIVE[1]]),
            label(item[OBJECTIVE[2]]),
        )
    if kind == "excitation_ranges_nm":
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError("incomplete interval")
        return (number(item[0]), number(item[1]))
    if kind in BANDS:
        return (number(item),)
    return (label(item),)


def members(kind: str, items: object) -> frozenset[tuple]:
    if not isinstance(items, list):
        raise TypeError("expected array")
    result = frozenset(member(kind, item) for item in items)
    if len(result) != len(items):
        raise Duplicate(kind)
    return result


def normalized(field: str, status: str, value: str) -> tuple:
    if status != "Reported":
        if value:
            raise ValueError("unexpected value for non-Reported status")
        return ()
    obj = json.loads(value, parse_int=Decimal, parse_float=Decimal)
    if field == "wavelengths":
        if not isinstance(obj, dict) or set(obj) != set(BANDS):
            raise ValueError("expected three separate wavelength bands")
        result = tuple(members(key, obj[key]) for key in BANDS)
    else:
        result = (members(field, obj),)
    if not any(result):
        raise ValueError("empty reported value")
    return result


def compare(gold: Row, actual: Row | None, disposition: str) -> str:
    """Return one primary error, or an empty string on exact agreement."""
    field = gold["field"]
    expected = normalized(field, gold["status"], gold["value_json"])
    if actual is None:
        return {"rejected": "rejected_case", "error": "parser_error"}.get(
            disposition, "missing_prediction"
        )
    if actual["status"] != gold["status"]:
        return (
            "unsupported_positive" if actual["status"] == "Reported" else "wrong_status"
        )
    try:
        value = normalized(field, actual["status"], actual["value_json"])
    except Duplicate:
        return "duplicate_member"
    except (ValueError, TypeError):
        return "invalid_value"
    return "" if expected == value else "wrong_value"


def score_case(
    case: Row, gold: list[Row], predictions: list[Row]
) -> tuple[Row, list[Row]]:
    """Score only expected slots. Surplus rows cannot increase any numerator."""
    first = predictions[0] if predictions else {}
    disposition = first.get("disposition", "missing")
    identity = {k: case[k] for k in ("case_id", "cohort", "target_field")}
    info = identity | {
        "disposition": disposition,
        "error_class": first.get("error_class", ""),
        "diagnostic": first.get("diagnostic", ""),
    }
    if case["cohort"] == "invalid":
        outcome = disposition in {"rejected", "review"}
        failure = {"accepted": "accepted_invalid", "error": "parser_error"}.get(
            disposition, "missing_disposition"
        )
        return info | {
            "covered": "",
            "exact": "",
            "disposition_match": str(int(outcome)),
            "error_category": "" if outcome else failure,
        }, []

    pending = {row["field"]: row for row in gold}
    scores = []

    def record(expected: Row | None, actual: Row | None, error: str) -> None:
        reference, prediction = expected or {}, actual or {}
        scores.append(
            identity
            | {
                "field": reference.get("field") or prediction["field"],
                "gold_status": reference.get("status", ""),
                "gold_value_json": reference.get("value_json", ""),
                "actual_status": prediction.get("status", ""),
                "actual_value_json": prediction.get("value_json", ""),
                "returned": str(int(actual is not None)),
                "status_match": str(
                    int(reference.get("status") == prediction.get("status"))
                ),
                "joint_match": str(int(not error)),
                "error_category": error,
            }
        )

    for row in predictions:
        if not row["field"]:
            continue
        expected = pending.pop(row["field"], None)
        error = compare(expected, row, disposition) if expected else "extra_prediction"
        record(expected, row, error)
    for expected in pending.values():
        record(expected, None, compare(expected, None, disposition))

    covered = disposition == "accepted" and not pending
    exact = covered and all(not row["error_category"] for row in scores)
    failure = {"rejected": "rejected_case", "error": "parser_error"}.get(
        disposition, "field_error"
    )
    return info | {
        "covered": str(int(covered)),
        "exact": str(int(exact)),
        "disposition_match": "",
        "error_category": "" if exact else failure,
    }, scores
