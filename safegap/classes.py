"""Map raw detector class names onto SafeGap road-user groups.

UVH-26 ships 14 classes: 13 India-specific vehicle types and "Others" (mapped to `other`, never a conflict party); COCO adds `person`.
We map by keyword so the code keeps working if class names change slightly.
Print `model.names` once (scripts/download_models.py does) and adjust here if needed.
"""
import re

PEDESTRIAN = "pedestrian"
TWO_WHEELER = "two_wheeler"
AUTO = "auto"
CAR = "car"
HEAVY = "heavy"
OTHER = "other"

MOTOR_VEHICLES = {TWO_WHEELER, AUTO, CAR, HEAVY}
VULNERABLE = {PEDESTRIAN, TWO_WHEELER}

_RULES = [  # order matters: the first group with a matching key wins
    (PEDESTRIAN, ("person", "pedestrian")),
    (AUTO, ("auto", "three", "3w", "rickshaw", "tricycle")),  # before two-wheelers: "cycle-rickshaw"
    (TWO_WHEELER, ("two", "2w", "motor", "scooter", "scooty", "bike", "bicycle", "cycle", "moped")),
    (HEAVY, ("bus", "truck", "lcv", "tempo", "tractor", "trailer", "heavy", "lorry")),
    (CAR, ("car", "sedan", "suv", "muv", "hatch", "van", "jeep", "taxi")),
]
# Short keys must be a whole word, or "carrot" would be a car and "caravan" a van.
_WHOLE_WORD = {"car", "van", "suv", "muv", "lcv", "2w", "3w"}


def to_group(raw_name: str) -> str:
    low = str(raw_name).lower()
    words = set(re.split(r"[^a-z0-9]+", low))
    name = re.sub(r"[^a-z0-9]", "", low)
    for group, keys in _RULES:
        if any((k in words) if k in _WHOLE_WORD else (k in name) for k in keys):
            return group
    return OTHER


def is_conflict_pair(group_a: str, group_b: str) -> bool:
    """Pairs SafeGap reports: pedestrian vs any motor vehicle,
    two-wheeler vs a larger motor vehicle (auto, car, heavy)."""
    pair = {group_a, group_b}
    if PEDESTRIAN in pair:
        other = (pair - {PEDESTRIAN}) or {PEDESTRIAN}
        return next(iter(other)) in MOTOR_VEHICLES
    if TWO_WHEELER in pair and len(pair) == 2:
        other = next(iter(pair - {TWO_WHEELER}))
        return other in {AUTO, CAR, HEAVY}
    return False
