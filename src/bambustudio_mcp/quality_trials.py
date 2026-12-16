"""Versioned, non-mutating quality trials based on a confirmed print setup."""
from __future__ import annotations

import math

SPEED_KEYS = {10: "overhang_1_4_speed", 25: "overhang_2_4_speed",
              50: "overhang_3_4_speed", 75: "overhang_4_4_speed", 100: "overhang_totally_speed"}
CAPS = {25: 50, 50: 30, 75: 10, 100: 10}
BED_KEYS = {"Cool Plate": "cool_plate_temp_initial_layer", "Engineering Plate": "eng_plate_temp_initial_layer",
            "High Temp Plate": "hot_plate_temp_initial_layer", "Textured PEI Plate": "textured_plate_temp_initial_layer",
            "Supertack Plate": "supertack_plate_temp_initial_layer"}
SCENARIOS = {"overhang_preventive", "overhang_droop_or_curl", "corner_lift",
             "top_pinholes", "travel_preventive", "stringing", "scarf_contour"}
FIELDS = {"overhang_confirmed", "affected_bands", "adhesion_basics_checked", "bed_ceiling_c",
          "underextrusion_confirmed", "dry_and_temperature_checked", "retraction_mm",
          "multi_island_confirmed", "curved_outer_wall_confirmed", "critical_fit_or_clip"}


def candidate(catalog, settings, context, scenario, evidence, single_plate):
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown quality scenario; choose from {', '.join(sorted(SCENARIOS))}")
    if not isinstance(evidence, dict) or set(evidence) - FIELDS:
        raise ValueError("Provide only documented quality evidence fields")
    setup = {"scenario": scenario, "status": "needs_evidence", "changes": {},
             "basis": "One project-revision trial; not written, not a universal profile, and not a print result."}

    def need(reason):
        return dict(setup, reason=reason)

    def read(key):
        value = catalog.decode(key, settings.get(key))
        return value[0] if isinstance(value, list) and len(value) == 1 else value

    def numeric(value):
        return type(value) in (int, float) and abs(value) < 1e6 and math.isfinite(value)

    def yes(key):
        return evidence.get(key) is True

    def known(value):
        return isinstance(value, str) and value.strip().lower() not in {"", "unknown", "unspecified"}

    def result(changes, verify, scope="project"):
        changes = {key: value for key, value in changes.items()
                   if value != (read(key) if scope == "filament" else catalog.decode(key, settings.get(key)))}
        if not changes:
            return dict(setup, status="no_change", verification=verify)
        for key, value in changes.items():
            catalog.validate(key, [value] if scope == "filament" else value, scope)
        return dict(setup, status="candidate", scope=scope, changes=changes, verification=verify,
                    **({"target": {"filament_index": 0}} if scope == "filament" else {}))

    filaments, nozzles = context.get("filaments", []), context.get("nozzles", [])
    if (not single_plate or len(filaments) != 1 or len(nozzles) != 1 or
        not all(known(filaments[0].get(key)) for key in ("material", "brand", "product", "color")) or
        not known(context.get("printer_model")) or context.get("printer_model") != settings.get("printer_model") or
        context.get("build_plate") not in BED_KEYS or context.get("build_plate") != settings.get("curr_bed_type") or
        nozzles[0].get("diameter_mm") != read("nozzle_diameter") or not numeric(read("nozzle_diameter")) or
        str(filaments[0]["material"]).upper() != str(read("filament_type")).upper()):
        return need("Confirm a matching single plate, printer, nozzle and exact filament assignment before a numeric trial.")

    if scenario.startswith("overhang_"):
        if not yes("overhang_confirmed"):
            return need("Confirm the affected unsupported region and bands in geometry or Preview; degrees are not percent bands.")
        override = catalog.decode("override_process_overhang_speed", settings.get("override_process_overhang_speed"))
        enabled = catalog.decode("enable_overhang_speed", settings.get("enable_overhang_speed"))
        if not isinstance(override, list) or not override or any(v is not False for v in override):
            return need("Filament override control is active or unresolved; inspect effective speeds before editing Process.")
        if not isinstance(enabled, list) or not enabled or any(type(v) is not bool for v in enabled):
            return need("Resolve the Process overhang slowdown flags before comparing speeds.")
        changes = {"enable_overhang_speed": [True] * len(enabled)}

        def speed_row(key):
            row = catalog.decode(key, settings.get(key))
            return row if isinstance(row, list) and len(row) == len(enabled) and all(numeric(v) for v in row) else None
        if scenario == "overhang_preventive":
            base = speed_row("outer_wall_speed")
            if not base or any(v <= 0 for v in base):
                return need("Resolve the baseline outer-wall speed.")
            for percent, cap in CAPS.items():
                key = SPEED_KEYS[percent]
                before = speed_row(key)
                if not before or any(v < 0 for v in before):
                    return need(f"Resolve the saved {percent}% overhang speed and variant mapping.")
                base = [min(cap, prior, value if value else prior) for prior, value in zip(base, before)]
                changes[key] = base
        else:
            bands = evidence.get("affected_bands")
            if not isinstance(bands, list) or not bands or any(type(b) is not int or b not in SPEED_KEYS for b in bands):
                return need("Select the specific Preview overhang bands that drooped or curled.")
            for percent in set(bands):
                key = SPEED_KEYS[percent]
                before = speed_row(key)
                if not before or any(v <= 0 for v in before):
                    return need(f"{percent}% uses an unresolved or inherited speed or variant; inspect it in Preview first.")
                changes[key] = [round(v * .8, 2) for v in before]
        return result(changes, "Compare emitted overhang speeds and the same physical coupon; keep cooling and flow unchanged for this test.")

    if scenario == "corner_lift":
        key = BED_KEYS[context["build_plate"]]
        before, ceiling = read(key), evidence.get("bed_ceiling_c")
        if not yes("adhesion_basics_checked") or not numeric(ceiling) or not numeric(before) or before <= 0 or before + 5 > min(ceiling, 120):
            return need("Check cleanliness, first-layer contact and drafts. Confirm +5 °C is within the actual filament/plate limit.")
        return result({key: [int(before + 5)]}, "Verify first-layer bed target; keep normal-layer bed temperature unchanged.")

    if scenario == "top_pinholes":
        before = read("filament_flow_ratio")
        if not yes("underextrusion_confirmed") or not numeric(before) or not .95 <= before <= 1.04:
            return need("Rule out wet filament, blockage, thin top shells and support gaps; confirm underextrusion before changing global flow.")
        return result({"filament_flow_ratio": round(before + .01, 2)},
                      "Compare a matched top-surface coupon and check other faces for over-extrusion.", "filament")

    if scenario in {"stringing", "travel_preventive"}:
        length = evidence.get("retraction_mm")
        override = catalog.decode("filament_retraction_length", settings.get("filament_retraction_length"))
        if not isinstance(override, list) or len(override) != 1:
            return need("Resolve which retraction override row maps to the active nozzle variant in Studio.")
        if not yes("dry_and_temperature_checked") or (scenario == "travel_preventive" and not yes("multi_island_confirmed")):
            return need("Confirm the travel/stringing symptom, drying and temperature before changing retraction.")
        if not numeric(length) or not 0 < length <= 3:
            return need("Confirm a calibrated or manufacturer-supported retraction length; 0.8 mm is only a common starting point.")
        return result({"filament_retraction_length": length},
                      "Confirm the override is active and check observed retract/unretract moves and a stringing coupon.", "filament")

    if not yes("curved_outer_wall_confirmed") or evidence.get("critical_fit_or_clip") is not False:
        return need("Confirm an exterior curved surface with no critical mating or flex region in the test.")
    if read("override_filament_scarf_seam_setting") is True:
        return result({"seam_slope_type": "external", "seam_slope_start_height": "10%",
                       "seam_slope_gap": "0%", "seam_slope_min_length": 10, "seam_slope_entire_loop": False,
                       "seam_slope_inner_walls": False},
                      "Inspect the actual tapered outer-wall transition in Studio Preview; closed-join seam verification cannot validate scarf extents.")
    if read("override_filament_scarf_seam_setting") is False:
        return result({"filament_scarf_seam_type": "external", "filament_scarf_height": "10%",
                       "filament_scarf_gap": "0%", "filament_scarf_length": 10},
                      "Inspect the actual tapered outer-wall transition in Studio Preview; closed-join seam verification cannot validate scarf extents.", "filament")
    return need("Resolve which scarf setting, Process or Filament, controls the current revision.")
