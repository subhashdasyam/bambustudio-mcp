# Hybrid magnet pockets

Use this workflow when the project calls for a magnet pocket. Do not change ordinary screw holes or other cylindrical features. Confirm the actual magnet diameter, height and tolerances; the mating side and polarity; material, nozzle and layer height; and whether insertion is after printing or before an enclosed roof.

## CAD: vent the pocket and retain the magnet

- Model 6–8 rounded perimeter flutes extending beyond the fitted bore. Keep the flutes connected to the insertion opening so they vent in practice. Size them to leave the required surrounding wall and catch glue away from the cosmetic face. Start with a dry fit.
- Model a U-slotted cantilever with a free flex gap, a filleted root and a chamfered inward tongue. Use the proposed 0.3–0.5 mm lip as a coupon starting point, not a universal tolerance. Include relief behind the spring so it can move without wedging. Avoid a plain smooth cylindrical cavity on projects using this workflow.
- Z-up makes insertion and previewing the roof bridge easier, but it does not put a vertical cantilever's length in XY. For flex durability, check the beam's length, root and tensile direction relative to the actual layers. Use an in-plane clip or a separate retainer if required. Print a small same-material pocket coupon before committing to the full part.
- This MCP does not create arbitrary CAD cavities or perform solid booleans. Supply the designed part as a revised STL/3MF; do not substitute a cylindrical negative or claim a clip was modeled.

## Slice with the flex slot and flutes open

Use Arachne when the selected printer/process supports it. Review sliced layers through the clip and slots for unintended bead overlap, closed flutes, sparse walls and seam buildup. Keep seams off the flex root and slot, and block supports on the pocket and slot using the saved project support-paint workflow where feasible. Verify in Preview that support and interface material did not invade them. Do not disable all supports if another part of the model needs them or if the pocket roof needs a redesigned bridge.

## Enclosed pocket: verify the pause on the actual closing layer

1. Slice the prepared project. In Studio Preview, find the **first roof/bridge layer over this pocket**, not the first bridge somewhere else on the plate. Record its actual Z, not an estimate from layer count; adaptive layers can change it.
2. Inspect the exact project/revision/job/plate with `magnet_pause` and the confirmed `closing_z_mm`. Confirm the real magnet/polarity, dry-fit seat and toolhead clearance, then stage with `stage: true` and `confirmed_fit: true`. This writes a native 3MF pause to a new revision for a supported single-filament, single-plate profile. It does not inject into machine start G-code or talk to a printer.
3. Re-slice that revision and run the same check with `stage: false`. Require `before_model_extrusion` and a single pause on that closing layer. Cross-check the exact plate in Studio Preview. If the roof moves or the result is unknown, don't treat it as a verified pause.
4. At the pause, only resume after the physical magnet is flush below the roof/nozzle path, held by the pocket, and cannot be drawn toward the toolhead. Stop if it sits proud or can move. Check the magnet's temperature rating and the printer's user instructions. A toolpath check alone does not prove seating, retention, clearance or firmware behavior.

For a normal open-top pocket, omit the pause. For unsupported/multi-plate setups use Studio to stage and verify a pause manually.
