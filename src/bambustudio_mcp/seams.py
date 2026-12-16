"""Conservative inspection of outer-wall loop joins, not a surface-finish guarantee."""
from __future__ import annotations

import math

import numpy as np

from .toolpaths import box_interval

CLOSURE_MM = 0.25
SAMPLE_LIMIT = 20


def _box(value):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError("A seam box requires [minimum_xyz, maximum_xyz] in plate G-code millimetres")
    for corner in value:
        if not isinstance(corner, list) or len(corner) != 3 or any(
            type(v) not in (int, float) or abs(v) > 10000 for v in corner
        ):
            raise ValueError("Each seam box corner needs three finite XYZ numbers within ±10000 mm")
        if not all(math.isfinite(v) for v in corner):
            raise ValueError("Seam box coordinates must be finite")
    if any(lo >= hi for lo, hi in zip(*value)):
        raise ValueError("Seam boxes must have positive dimensions")
    return tuple(tuple(corner) for corner in value)


def seam_regions(regions):
    if not isinstance(regions, dict) or set(regions) != {"protected_front_mm", "hidden_target_mm"}:
        raise ValueError("Provide protected_front_mm and hidden_target_mm in absolute plate G-code coordinates")
    front, target = (_box(regions[key]) for key in ("protected_front_mm", "hidden_target_mm"))
    if all(max(a,c) <= min(b,d) for a,b,c,d in zip(*front, *target)):
        raise ValueError("Protected front and hidden target boxes must not touch or overlap")
    return front, target


class SeamInspection:
    def __init__(self, regions):
        self.front, self.target = regions
        self.run = None
        self.points = self.front_hits = self.target_misses = self.unverified = 0
        self.samples = []
        self.reasons = set()

    def unknown(self, reason):
        self.reasons.add(reason)

    def boundary(self):
        if self.run is None:
            return
        a, b, line, moves, distance = self.run
        self.run = None
        if moves < 2 or distance < 2 * CLOSURE_MM or math.dist(a, b) >= CLOSURE_MM:
            self.unverified += 1
            self.unknown("At least one outer-wall run did not close within 0.25 mm (e.g. scarf, split path, or unsupported loop).")
            return
        self.points += 1
        front_hit = box_interval(np.asarray(a), np.asarray(b), self.front) is not None
        target_hit = all(lo <= v <= hi for point in (a, b) for lo, v, hi in zip(self.target[0], point, self.target[1]))
        self.front_hits += front_hit
        self.target_misses += not target_hit
        sample = {"line": line, "start_mm": a, "end_mm": b,
                  "crosses_protected_front": front_hit, "inside_hidden_target": target_hit}
        if len(self.samples) < SAMPLE_LIMIT:
            self.samples.append(sample)
        elif (front_hit or not target_hit) and not any(s["crosses_protected_front"] or not s["inside_hidden_target"] for s in self.samples):
            self.samples[-1] = sample

    def move(self, a, b, feature, line, reliable, arc):
        if feature not in {"Outer wall", "Overhang wall"}:
            self.boundary()
            return
        if not reliable or arc or abs(a[2] - b[2]) > 0.0001:
            self.boundary()
            self.unknown("Some outer/overhang wall moves lack reliable planar linear XYZ coordinates.")
            return
        if self.run is None:
            if feature == "Overhang wall":
                self.unknown("An overhang wall started without an identifiable outer-wall start.")
                return
            self.run = (a, b, line, 1, math.dist(a, b))
            return
        start, previous, first_line, count, distance = self.run
        if math.dist(previous, a) > 0.0001:
            self.boundary()
            self.unknown("The outer-wall path changed coordinates without a modeled travel boundary.")
            self.move(a, b, feature, line, reliable, arc)
            return
        self.run = (start, b, first_line, count + 1, distance + math.dist(a,b))

    def result(self):
        self.boundary()
        if not self.points:
            self.unknown("No closed outer-wall seam could be verified.")
        # Evidence of any violation is conclusive even when other runs are unknown.
        status = "fail" if self.front_hits or self.target_misses else "unknown" if self.reasons else "pass"
        return {"status": status, "observed_joins": self.points,
                "front_hits": self.front_hits, "outside_target": self.target_misses,
                "unclosed_runs": self.unverified, "reasons": sorted(self.reasons),
                "samples": self.samples,
                "basis": "Inferred closed outer-wall joins in absolute plate G-code XYZ; not a physical finish or GUI preview guarantee."}
