"""Artificial response examples for schema tests only. No challenge answers."""

import json
import unittest
from typing import Any

from ai_benchmark.evaluation import normalize
from ai_benchmark.predict import Reply, assess
from ai_benchmark.validation import FIELDS, Outcome, validate
from benchmark.scoring import score_case

TEXT = "Test rig. White LED. Tuning 410.5 to 527 nm. CMOS. PMT. 17x air NA 0.6."
BANDS = {
    "excitation_nm": [],
    "excitation_ranges_nm": [[410.5, 527]],
    "sted_depletion_nm": [],
}
OBJECTIVE = {"magnification": 17, "numerical_aperture": 0.6, "immersion_medium": "air"}
REVIEW = '{"disposition":"review","reason":"test ambiguity","fields":[]}'


def example() -> dict[str, Any]:
    values = [
        ("illumination", ["White LED"], "White LED"),
        ("wavelengths", BANDS, "410.5 to 527 nm"),
        ("camera", ["CMOS"], "CMOS"),
        ("other_detector", ["PMT"], "PMT"),
        ("objectives", [OBJECTIVE], "17x air NA 0.6"),
    ]
    return {
        "disposition": "accepted",
        "reason": "",
        "fields": [
            {"field": name, "status": "Reported", "value": value, "evidence": evidence}
            for name, value, evidence in values
        ],
    }


def change(index: int, **updates: object) -> Outcome:
    obj = example()
    obj["fields"][index].update(updates)
    return validate(json.dumps(obj), TEXT)


class Contract(unittest.TestCase):
    def test_complete_and_lossless(self) -> None:
        raw = json.dumps(example()).replace("0.6,", "0.60000000000000001,")
        result = validate(raw, TEXT)
        self.assertEqual((result.model, result.validator), ("accepted", "accepted"))
        self.assertEqual({r["field"] for r in result.fields}, FIELDS)
        self.assertIn("0.60000000000000001", result.fields[4]["value_json"])
        self.assertEqual(result.fields[1]["evidence_text"], "410.5 to 527 nm")
        # A traceable but semantically wrong value belongs to the scorer.
        self.assertEqual(change(2, value=["sCMOS"]).validator, "accepted")

    def test_strict_json(self) -> None:
        raw = json.dumps(example())
        for bad in (
            "",
            "broken",
            "~~~" + raw,
            raw + raw,
            raw.replace("0.6,", "NaN,"),
            raw.replace('"reason":', '"reason":"","reason":'),
            raw.replace('"magnification":', '"magnification":3,"magnification":'),
        ):
            with self.subTest(bad=bad):
                self.assertEqual(validate(bad, TEXT).validator, "invalid_json")

    def test_incomplete_or_duplicate(self) -> None:
        obj = example()
        fields = obj["fields"]
        for invalid in [
            [],
            obj | {"extra": 1},
            obj | {"reason": "nonempty"},
            obj | {"fields": fields[:-1]},
            obj | {"fields": fields[:-1] + fields[:1]},
            obj | {"fields": fields + [{}]},
            obj | {"fields": [{}] + fields[1:]},
        ]:
            result = validate(json.dumps(invalid), TEXT)
            self.assertEqual((result.validator, result.fields), ("schema_error", ()))
        for updates in (
            {"units": "nm"},
            {"status": "Absent"},
            {"field": "detector"},
            {"evidence": ""},
            {"evidence": "cmos"},
            {"evidence": " "},
        ):
            self.assertEqual(change(2, **updates).validator, "schema_error")

    def test_non_reported(self) -> None:
        for status in ("Not reported", "Not applicable", "Explicitly no"):
            evidence = "" if status == "Not reported" else "Test rig"
            valid = change(2, status=status, value=None, evidence=evidence)
            self.assertEqual(valid.fields[2]["value_json"], "")
            self.assertEqual(valid.fields[2]["status"], status)
            for bad in ("", [], 0, False, ["CMOS"]):
                self.assertEqual(
                    change(2, status=status, value=bad, evidence=evidence).validator,
                    "schema_error",
                )
            self.assertEqual(
                change(
                    2, status=status, value=None, evidence="" if evidence else "CMOS"
                ).validator,
                "schema_error",
            )

    def test_units_ranges_and_arrays(self) -> None:
        for bad in (
            [],
            {},
            {"excitation_um": [0.499]},
            BANDS | {"unit": "mW"},
            BANDS | {"excitation_ranges_nm": []},
            BANDS | {"excitation_nm": "499 nm"},
        ):
            self.assertEqual(change(1, value=bad).validator, "schema_error")
        for bad in (True, 0, -1, 0.499, "499 mW", "499 nm", None):
            self.assertEqual(
                change(1, value=BANDS | {"excitation_nm": [bad]}).validator,
                "schema_error",
            )
        for bad in (
            [[4, 3]],
            [[4, 4]],
            [[0, 4]],
            [[1, True]],
            [[2]],
            [[1, 2], [1, 2.0]],
        ):
            self.assertEqual(
                change(1, value=BANDS | {"excitation_ranges_nm": bad}).validator,
                "schema_error",
            )
        for i in (0, 2, 3):
            for value in ([], ["unknown"], "CMOS", example()["fields"][i]["value"] * 2):
                self.assertEqual(change(i, value=value).validator, "schema_error")

    def test_objectives(self) -> None:
        for bad in (
            [],
            [{}],
            [OBJECTIVE, OBJECTIVE],
            [{"magnification": 1}],
            [OBJECTIVE | {"magnification": 1.5}],
            [OBJECTIVE | {"numerical_aperture": False}],
            [OBJECTIVE | {"numerical_aperture": 0}],
            [OBJECTIVE | {"immersion_medium": "dry"}],
            [OBJECTIVE | {"extra": 1}],
        ):
            self.assertEqual(change(4, value=bad).validator, "schema_error")

    def test_repeated_labels(self) -> None:
        raw = json.dumps(example())
        text = TEXT + " Optical camera: CMOS. Optical camera — CMOS."
        result = validate(raw, text)
        self.assertEqual(
            (result.model, result.validator, result.fields),
            ("accepted", "ambiguous", ()),
        )
        self.assertEqual(validate(REVIEW, text).validator, "review")
        plain = TEXT + " Other detectors PMT Other detectors PMT"
        self.assertEqual(validate(raw, plain).validator, "ambiguous")

    def test_invalid_dispositions_and_missing_slots(self) -> None:
        case = {"case_id": "test", "cohort": "invalid", "target_field": "camera"}
        gold = [
            {"field": f, "status": "Not reported", "value_json": ""} for f in FIELDS
        ]
        for result, expected in [
            (validate(REVIEW, TEXT), "1"),
            (validate(json.dumps(example()), TEXT), "0"),
            (validate(REVIEW.replace("review", "rejected"), TEXT), "0"),
            (validate(REVIEW.replace("test ambiguity", " "), TEXT), "0"),
            (validate("?", TEXT), "0"),
            (assess(Reply("", refusal="test"), TEXT, ""), "0"),
            (assess(Reply(REVIEW, finish="length"), TEXT, ""), "0"),
            (assess(Reply(""), TEXT, "TimeoutError"), "0"),
        ]:
            rows = normalize(case, result)
            invalid, scores = score_case(case, [], rows)
            self.assertEqual((invalid["disposition_match"], scores), (expected, []))
            if not result.fields:
                _, scores = score_case(case | {"cohort": "control"}, gold, rows)
                self.assertEqual([r["returned"] for r in scores], ["0"] * 5)
