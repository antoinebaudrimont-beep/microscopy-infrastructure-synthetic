"""Constrained draws of physical instruments, independent of reporting."""

from random import Random

from .schema import COUNT, CROSS, LIGHT, PAIRS, WEIGHTS, Row


def coverage(facilities: list[Row], rng: Random) -> dict[str, list[str]]:
    """Reserve one primary of each class, scarcest eligible classes first."""
    reserved: dict[str, list[str]] = {f["facility_id"]: [] for f in facilities}
    capacity = {
        f["facility_id"]: f[COUNT] - 2 * f[PAIRS] - f[CROSS] for f in facilities
    }
    categories = sorted(
        facilities[0][WEIGHTS], key=lambda k: sum(f[WEIGHTS][k] > 0 for f in facilities)
    )
    for category in categories:
        eligible = [
            f for f in facilities if f[WEIGHTS][category] and capacity[f["facility_id"]]
        ]
        if not eligible:
            raise ValueError(f"No free slot for global coverage of {category}")
        weights = [
            capacity[f["facility_id"]]
            * (f[WEIGHTS][category] / sum(f[WEIGHTS].values()))
            for f in eligible
        ]
        fid = rng.choices(eligible, weights)[0]["facility_id"]
        reserved[fid].append(category)
        capacity[fid] -= 1
    return reserved


def draw_profile(
    f: Row,
    catalogue: Row,
    rng: Random,
    *,
    category: str | None = None,
    cross: bool = False,
) -> tuple[str, str, str]:
    candidates: dict[str, list[str]] = {}
    profiles = catalogue["profiles"]
    for key, profile in profiles.items():
        primary = profile["primary"]
        if f[WEIGHTS][primary] and (not cross or profile["secondary"]):
            candidates.setdefault(primary, []).append(key)
    if category is None:
        category = rng.choices(list(candidates), [f[WEIGHTS][k] for k in candidates])[0]
    label = rng.choice(candidates[category])
    maker, model = rng.choice(profiles[label]["models"])
    return label, maker, model


def sample_facility(
    f: Row, reserved: list[str], catalogue: Row, rng: Random, offset: int
) -> list[Row]:
    plan = [draw_profile(f, catalogue, rng, category=k) for k in reserved]
    for _ in range(f[PAIRS]):
        plan.extend([draw_profile(f, catalogue, rng)] * 2)
    plan.extend(draw_profile(f, catalogue, rng, cross=True) for _ in range(f[CROSS]))
    plan.extend(draw_profile(f, catalogue, rng) for _ in range(f[COUNT] - len(plan)))
    rng.shuffle(plan)
    result: list[Row] = []
    for i, (label, maker, model) in enumerate(plan, start=1):
        p = catalogue["profiles"][label]
        light = dict.fromkeys(LIGHT)
        objectives = None
        if p["illumination"] is not None:
            light = catalogue["illumination"][rng.choice(p["illumination"])]
            objectives = [
                catalogue["objectives"][k] for k in rng.choice(p["objective_sets"])
            ]
        result.append(
            {
                "equipment_id": f"E{offset + i:04d}",
                "facility_id": f["facility_id"],
                "manufacturer": maker,
                "model": model,
                "configuration_label": label,
                "primary_technology": p["primary"],
                "technology_tags": [p["primary"], *p["secondary"]],
                "technique_tags": p["technique_tags"],
                "workflow_tags": p["workflow_tags"],
                **light,
                "camera_types": p["camera_types"],
                "other_detector_types": p["other_detector_types"],
                "objectives": objectives,
            }
        )
    return result
