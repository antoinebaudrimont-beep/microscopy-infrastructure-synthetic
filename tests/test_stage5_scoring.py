"""Small scorer examples independent of the challenge answers."""

import json
import unittest

from benchmark.evaluate import field_counts, metrics
from benchmark.scoring import compare, score_case
from benchmark.tables import Row

CASE = {"case_id": "sample", "cohort": "control", "target_field": "camera"}
FIELDS = ("illumination", "wavelengths", "camera", "other_detector", "objectives")
GOLD = [{"field": f, "status": "Not reported", "value_json": ""} for f in FIELDS]
RETURNED = [r | {"disposition": "accepted"} for r in GOLD]


def reported(field: str, expected: object, actual: object) -> str:
    row = {"field": field, "status": "Reported", "value_json": json.dumps(expected)}
    return compare(row, row | {"value_json": json.dumps(actual)}, "accepted")


class Cases(unittest.TestCase):
    def score(self, predictions: list[Row]) -> Row:
        case, scores = score_case(CASE, GOLD, predictions)
        return metrics("control", [case], scores)

    def test_rejection(self) -> None:
        case, scores = score_case(
            CASE,
            GOLD,
            [{"field": "", "disposition": "rejected", "error_class": "ValueError"}],
        )
        self.assertEqual(len(scores), 5)
        for row in scores:
            self.assertEqual(
                (
                    row["returned"],
                    row["status_match"],
                    row["joint_match"],
                    row["actual_status"],
                ),
                ("0", "0", "0", ""),
            )
        result = metrics("control", [case], scores)
        self.assertEqual(
            (result["failed_cases"], result["missing"], result["target_fields"]),
            ("1", "5", "1"),
        )
        self.assertEqual(result["conditional_joint_accuracy"], "")

    def test_missing_extra_and_duplicate_rows(self) -> None:
        result = self.score(RETURNED[:-1] + [RETURNED[0] | {"field": "surplus"}])
        self.assertEqual(
            (result["missing"], result["extra"], result["covered_cases"]),
            ("1", "1", "0"),
        )
        self.assertEqual(
            (result["joint_accuracy"], result["conditional_joint_accuracy"]),
            ("0.8", "1.0"),
        )
        result = self.score(RETURNED + [RETURNED[0]])
        self.assertEqual(
            (result["extra"], result["joint_matches"], result["exact_cases"]),
            ("1", "5", "0"),
        )

    def test_status_and_unsupported_positive(self) -> None:
        changed = list(RETURNED)
        changed[0] = changed[0] | {"status": "Explicitly no"}
        changed[2] = changed[2] | {"status": "Reported", "value_json": '["CMOS"]'}
        changed[3] = changed[3] | {"value_json": "[]"}
        case, scores = score_case(CASE, GOLD, changed)
        self.assertEqual(
            [r["error_category"] for r in scores],
            ["wrong_status", "", "unsupported_positive", "invalid_value", ""],
        )
        result = field_counts(scores)
        self.assertEqual(
            (
                result["status_matches"],
                result["wrong"],
                result["unsupported_positive"],
                result["wrong_reported_value"],
            ),
            ("3", "3", "1", "0"),
        )
        self.assertEqual((case["covered"], case["exact"]), ("1", "0"))

    def test_invalid_is_disposition_only(self) -> None:
        for disposition, match in (
            ("accepted", "0"),
            ("rejected", "1"),
            ("review", "1"),
            ("error", "0"),
        ):
            case, scores = score_case(
                CASE | {"cohort": "invalid"}, [], [{"disposition": disposition}]
            )
            self.assertEqual(
                (case["disposition_match"], case["exact"], scores), (match, "", [])
            )


class Values(unittest.TestCase):
    def test_components_and_wrong_value(self) -> None:
        items = ["A", "B"]
        self.assertEqual(reported("camera", items, items[::-1]), "")
        self.assertEqual(reported("camera", items, ["A"]), "wrong_value")
        self.assertEqual(reported("camera", items, items + ["B"]), "duplicate_member")
        expected = GOLD[2] | {"status": "Reported", "value_json": '["A"]'}
        _, rows = score_case(
            CASE,
            [expected],
            [expected | {"disposition": "accepted", "value_json": '["B"]'}],
        )
        self.assertEqual(field_counts(rows)["wrong_reported_value"], "1")
        self.assertEqual(rows[0]["status_match"], "1")

    def test_wavelengths(self) -> None:
        gold = {
            "excitation_nm": [401, 506],
            "excitation_ranges_nm": [[650, 760], [710, 970]],
            "sted_depletion_nm": [780],
        }
        for change, error in (
            (
                {
                    "excitation_nm": [506.0, 401],
                    "excitation_ranges_nm": [[710, 970], [650, 760]],
                },
                "",
            ),
            ({"excitation_ranges_nm": [[650, 970], [710, 760]]}, "wrong_value"),
            ({"excitation_nm": [780], "sted_depletion_nm": [401, 506]}, "wrong_value"),
            ({"excitation_nm": [401, 506, 506]}, "duplicate_member"),
            ({"excitation_nm": ["401", 506]}, "invalid_value"),
            ({"excitation_ranges_nm": [[650]]}, "invalid_value"),
        ):
            self.assertEqual(reported("wavelengths", gold, gold | change), error)

    def test_objective_tuples(self) -> None:
        a = {"magnification": 10, "numerical_aperture": 0.4, "immersion_medium": "air"}
        b = {
            "magnification": 40,
            "numerical_aperture": 1.2,
            "immersion_medium": "water",
        }
        self.assertEqual(reported("objectives", [a, b], [b, a]), "")
        crossed = [a | {"numerical_aperture": 1.2}, b | {"numerical_aperture": 0.4}]
        self.assertEqual(reported("objectives", [a, b], crossed), "wrong_value")
