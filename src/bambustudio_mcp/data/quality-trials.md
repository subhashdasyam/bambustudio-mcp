# Preventive and defect-driven quality trials

Record the exact printer, nozzle, plate and spool on the current revision. Confirm drying/calibration and look up the spool and plate limits before choosing numbers. Review geometry first. A steep unsupported surface is a reason to inspect the overhang speed bands, not to equate an angle with a percent band. The overhang detector uses underside tilt from horizontal; ask which convention is meant when given a 25° threshold.

Call `get_print_guidance` with `quality_scenario` and `quality_evidence`. The optional `quality_trial` result contains suggested `scope`, `target` for filament edits, and `changes` compatible with `apply_settings`; it does not change anything. Keep the baseline. Apply one trial to a fresh revision and slice both or use `compare_candidates`. Compare the paths and a matched coupon, not just print time. Reconfirm the active settings after changes.

| Scenario | User-confirmed evidence keys and default trial |
| --- | --- |
| `overhang_preventive` | `overhang_confirmed: true`. Enable Bambu's `enable_overhang_speed` and cap the 25/50/75/100% Process bands at 50/30/10/10 mm/s without raising slower known values. Preserve cooling unless it is the next isolated trial. |
| `overhang_droop_or_curl` | Same confirmation plus `affected_bands` (e.g. `[50,75]`). Start 20% slower on those measured settings. Consider a separate 30% comparison only after reviewing the result. Inspect cooling, unsupported spans and orientation; changing speeds cannot make an unsupported roof printable by itself. |
| `scarf_contour` | `curved_outer_wall_confirmed: true` and `critical_fit_or_clip: false`. Use the controlling Process or Filament setting; UI Contour serializes as `external`. Start at 10% height, 0% gap and 10 mm length. This is separate from seam placement: the closed-loop verifier cannot certify scarf extents. Preview the taper and avoid fit/flex faces. |
| `travel_preventive` / `stringing` | `dry_and_temperature_checked: true`, confirmed `retraction_mm`, and for prevention `multi_island_confirmed: true`. The override is slot-scoped. 0.8 mm is a common starting point only for a confirmed compatible setup. Inspect relevant travels and dry filament first. |
| `corner_lift` | `adhesion_basics_checked: true` and confirmed `bed_ceiling_c`. Suggest +5 °C only for the selected plate's initial-layer vector within the verified limit; use no change if limits are missing. Clean the plate and check first-layer contact, drafts and brim first. |
| `top_pinholes` | `underextrusion_confirmed: true` after checking moisture, nozzle, top shell and underlying support. Suggest +0.01 in the selected filament slot within the conservative 0.95–1.05 range. A second +0.01 needs a separate tested comparison. |

For ambiguous filament overrides, multi-plate/multi-nozzle setups, unset inherited settings or incomplete evidence, resolve them in Studio before altering profiles. Do not apply a default based only on a visual defect name.
