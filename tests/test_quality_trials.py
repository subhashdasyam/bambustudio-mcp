import copy

from bambustudio_mcp.catalog import Catalog
from bambustudio_mcp.quality_trials import candidate

SETTINGS = {
    "printer_model": "P1S", "curr_bed_type": "Textured PEI Plate", "nozzle_diameter": ["0.4"],
    "filament_type": ["PLA"], "outer_wall_speed": "120", "override_process_overhang_speed": ["0"],
    "enable_overhang_speed": ["0"], "overhang_2_4_speed": "0", "overhang_3_4_speed": "25",
    "overhang_4_4_speed": "20", "overhang_totally_speed": "10", "textured_plate_temp_initial_layer": ["55"],
    "filament_flow_ratio": ["0.98"], "filament_retraction_length": ["nil"], "override_filament_scarf_seam_setting": "0",
}
CONTEXT = {"printer_model": "P1S", "build_plate": "Textured PEI Plate", "nozzles": [{"diameter_mm": .4}],
           "filaments": [{"material": "PLA", "brand": "Example", "product": "PLA A", "color": "blue"}]}


def plan(scenario, evidence=None, settings=None, context=None):
    return candidate(Catalog(), settings or SETTINGS, context or CONTEXT, scenario, evidence or {}, True)


def test_overhang_candidates_use_correct_bambu_bands_and_never_raise_slower_values():
    r = plan("overhang_preventive", {"overhang_confirmed": True})
    assert r["changes"] == {"enable_overhang_speed": [True],
                            "overhang_2_4_speed": [50], "overhang_4_4_speed": [10]}
    r = plan("overhang_droop_or_curl", {"overhang_confirmed": True, "affected_bands": [50, 75]})
    assert r["changes"] == {"enable_overhang_speed": [True],
                            "overhang_3_4_speed": [20], "overhang_4_4_speed": [16]}
    assert plan("overhang_preventive", {"overhang_confirmed": True},
                dict(SETTINGS, override_process_overhang_speed=["1"]))["changes"] == {}


def test_bed_and_flow_apply_only_when_evidence_exists():
    assert plan("corner_lift", {"adhesion_basics_checked": True, "bed_ceiling_c": 59})["changes"] == {}
    assert plan("corner_lift", {"adhesion_basics_checked": True, "bed_ceiling_c": 60})["changes"] == {
        "textured_plate_temp_initial_layer": [60]}
    assert plan("top_pinholes")["changes"] == {}
    assert plan("top_pinholes", {"underextrusion_confirmed": True})["changes"] == {"filament_flow_ratio": .99}


def test_no_blind_retraction_or_scarf_near_critical_features():
    assert plan("stringing", {"dry_and_temperature_checked": True})["changes"] == {}
    evidence = {"dry_and_temperature_checked": True, "retraction_mm": .8}
    r = plan("stringing", evidence)
    assert (r["scope"], r["target"], r["changes"]) == ("filament", {"filament_index": 0},
                                                       {"filament_retraction_length": .8})
    assert plan("scarf_contour", {"curved_outer_wall_confirmed": True, "critical_fit_or_clip": True})["changes"] == {}
    scarf = {"curved_outer_wall_confirmed": True, "critical_fit_or_clip": False}
    assert plan("scarf_contour", scarf)["changes"]["filament_scarf_seam_type"] == "external"
    assert plan("scarf_contour", scarf, dict(SETTINGS, override_filament_scarf_seam_setting="1"))["changes"]["seam_slope_type"] == "external"


def test_mismatched_context_leaves_settings_untouched():
    baseline = copy.deepcopy(SETTINGS)
    r = plan("top_pinholes", {"underextrusion_confirmed": True}, baseline, dict(CONTEXT, build_plate="Cool Plate"))
    assert r["status"] == "needs_evidence" and not r["changes"] and baseline == SETTINGS
