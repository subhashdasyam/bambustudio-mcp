# Keep a cosmetic seam off the front

1. **Confirm orientation and intent.** Inspect the saved project's geometry views. Ask which side will face the viewer and where a seam is acceptable. A smooth face is not necessarily the aesthetic front. For a symmetric model there may be no inferable front at all.
2. **Prepare a new project revision.** When the mesh has suitable facets, use `edit_regions` with `action: "paint"`, `kind: "seam"` and `state: "enforce"` on a narrow continuous hidden strip. Optionally block confirmed front facets with a separate edit. Prefer reviewed face indices: rectangular paint selection uses triangle centroids and paints whole facets, not a pixel brush. Shared mesh resources affect all instances. If tessellation is too coarse, paint in Studio, save, and reopen the saved file in MCP. Unsaved GUI changes are not synced.
3. **Or use slicer settings.** If paint is unavailable, rotate the model so the hidden side is toward the plate rear and use `apply_settings` with `{"seam_position":"back"}`. Consider `aligned` or `nearest` for a suitable concave corner, then verify rather than assuming it worked. Avoid `random` for a continuous hidden seam. Recheck orientation, supports and regions after rotation.
4. **Slice and check.** Run `start_slice` for the exact revision and wait for success. Call `verify_seams` with that revision, job and original 1-based plate index. Use absolute XYZ in the selected plate's emitted G-code, not mesh-local bounds or a screenshot's pixels. The protected box must cover the entire selected front region, and the hidden box should be narrow and span the required heights. Don't reuse old boxes after moving or rotating the model.

Example **only for the documented 20 × 20 × 5 mm P1S control** (replace IDs and coordinates for your own slice):

```json
{
  "project_id": "<project id>",
  "revision": "<sliced revision>",
  "job_id": "<succeeded job id>",
  "plate_index": 1,
  "regions": {
    "protected_front_mm": [[116, 115, 0], [140, 119, 6]],
    "hidden_target_mm": [[136, 134, 0], [139, 137, 6]]
  }
}
```

- **Pass:** at least one closed outer-wall join observed, all observed joins inside the hidden box and none touching the protected box, with no unsupported evidence detected.
- **Fail:** an observed join touches the protected box or falls outside the hidden box. The report gives G-code line references and XYZ samples. Adjust paint, orientation or seam setting, then re-slice and check the new job. Do not just widen the box to make the result pass.
- **Unknown:** incomplete evidence, such as no selected plate G-code, no observable closed loops, arc paths, scarf seams, spiral mode or unsupported coordinate context. Check **Preview → Seams** in Studio for the exact sliced model. If a box cannot represent a complex visible surface, use the visual preview instead of claiming a pass.

The verifier infers a join where an outer-wall run ends less than 0.25 mm from its start, using Bambu Studio's preview detector as a reference. It checks the small closure segment, **not** every perimeter move (normal walls must traverse the front). It evaluates the selected plate as a whole, not per object, and is best used on a one-object plate. It does not estimate seam width, promise alignment on arbitrary shapes, reproduce Studio's GUI preview, or guarantee artifact-free printed surfaces.

The Glama listing continues to use the existing Dockerfile and maintainers-only `glama.json`; MCP reports the installed package version at initialization.
