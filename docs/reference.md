# Tool and project reference

[README](../README.md) · [Print preparation](usage.md)

The server exposes 32 tools over MCP stdio. Tool discovery supplies the current input schemas.

## Tools

| Tool | Purpose |
| --- | --- |
| `get_environment` | Report the runtime, compatibility, profiles path, and catalog coverage |
| `list_profiles` | Find machine, process, and filament profiles |
| `open_project` | Copy a saved 3MF or import a model with explicit profiles |
| `inspect_project` | Inspect objects, volumes, instances, plates, bounds, and revision history in edit order |
| `list_options` | Search option types, units, ranges, defaults, enums, and scopes |
| `get_settings` | Read values and their origin at a selected scope |
| `record_print_context` | Record declared printer, active nozzles, assigned spools, calibration and physical observations |
| `get_print_guidance` | Report missing inputs, setup mismatches, stale calibration and sourced rules for selected concerns; optional [quality trials](../src/bambustudio_mcp/data/quality-trials.md) |
| `diagnose_warning` | Explain native/GUI slice warnings with versioned rules, scoped settings and exact-revision job evidence |
| `magnet_pause` | Stage or verify one native Bambu pause at a confirmed closing-layer Z |
| `verify_seams` | Check closed outer-wall joins against confirmed protected and hidden regions on one exact slice plate |
| `inspect_slice` | Inspect embedded G-code targets, nominal object layers and feature feed commands without execution |
| `apply_settings` | Validate a batch and create a new revision |
| `restore_revision` | Copy a historical revision into a new head |
| `analyze_geometry` | Measure geometry and create SVG previews |
| `edit_regions` | Apply orientation, paint, modifiers, height ranges, or layer profiles |
| `start_slice` | Start a detached BambuStudio slice job |
| `get_job` | Read persistent job status, native warning explanations, log excerpts, estimates, and output paths |
| `cancel_job` | Cancel a job and terminate its Studio subprocesses |
| `compare_candidates` | Compare the baseline with one to seven alternatives |
| `export_project` | Export a revision, or an individual slice job's sliced project, to a new destination |
| `open_in_studio` | Open a saved revision in the BambuStudio GUI |
| `list_preset_targets` | List configured reusable-preset libraries without exposing private paths or SSH aliases |
| `list_presets` | Page process or filament presets by internal name |
| `read_preset` | Read identity, ancestry fingerprint and selected resolved keys |
| `derive_preset` | Preview a new reusable preset with typed changes |
| `validate_preset` | Check stored ancestry and report catalog issues |
| `create_preset` | Preview or create a new preset without replacing an existing name |
| `update_preset` | Preview or update a user preset with a revision guard and backup |
| `list_preset_backups` | Page checksummed prior versions |
| `restore_preset` | Preview or restore exact prior bytes with revision protection |
| `apply_preset` | Preview selected settings against a project, or create a new project revision |

Read the [reusable-preset guide](reusable-presets.md) for target configuration, storage layouts, SSH and activation limits.
Storage writes and project application default to dry-run. Preset storage does not require a Studio executable.
Read [warning diagnosis](warning-diagnosis.md) for native warning collection, GUI version checks and evidence limits.

## Resources and prompt

| URI | Contents |
| --- | --- |
| `bambustudio://guide` | Preparation procedure and reference sources |
| `bambustudio://spatial-edits` | Exact edit shapes, units, and examples |
| `bambustudio://quality-guide` | Sourced quality rules, candidate keys, scope limits and physical acceptance checks |
| `bambustudio://quality-trials` | Evidence and settings for one preventive or defect-driven trial |
| `bambustudio://magnet-pockets` | Hybrid cavity design guidance, pause staging and clearance checks |
| `bambustudio://print-context` | Exact context input shape and an incomplete example |
| `bambustudio://coverage` | Catalog provenance, restrictions, and verification status |
| `bambustudio://catalog` | Full versioned catalog |
| `bambustudio://project/{project_id}` | Project inspection report |

The `prepare_print` prompt accepts `project_id` and an optional `intended_use`.
It guides inspection, reversible alternatives, comparison, and export.
It also requests missing filament details and directs manufacturer research through the client's web search.
If exact specifications cannot be verified or web search is unavailable, it directs the assistant to a compatible Generic profile.

`open_project` and `inspect_project` return `configuration_key_count`; use `get_settings` for saved values or `list_options` for the catalog.

## Structured preparation and slice inspection

Call `get_print_guidance` after import. Record confirmed details with `record_print_context` and the current head revision.
The workflow asks about `moving_parts`, `hinges`, `fit_requirements`, `load_direction` and `cosmetic_faces`.
Record `none` for absent text requirements and an empty cosmetic list when no regions matter.
Each cosmetic region has `name`, world `bounds_mm`, and optional `avoid_seams` and `ironing` booleans.

Optional `elephant_foot_expansion_mm` records measured expansion per side. It is separate from compensation.

Use `nozzles` in active project order and `filaments` in assignment order. Read `bambustudio://print-context` for the shape.
Record firmware, the actual build plate, enclosure and ambient conditions, intended use, and each spool's feeding path.
An AMS feeder and an AMS used only for dry storage are different paths.

Partial context produces missing fields. Unknown brand or product values permit an explicit Generic fallback.
The context records user declarations. A source URL does not independently verify a specification or a calibration.

Each record replaces the project's previous context. It does not change the 3MF or create a print revision.
Physical observations apply only to the recorded revision. A supplied observation job must match that exact succeeded project revision.

After a setting change, guidance compares declared calibration values with the selected revision and reports differences.
Filament, extruder and nozzle-variant indexes are different. Ambiguous vector mappings return unknown candidates.
These reports guide preparation. Existing slice tools do not require a context record.

Run `analyze_geometry` for the exact revision and show the highlighted SVG before slicing.
Issues include stable IDs, category, severity, bbox/Z range, measurement/threshold, rationale, design fix and slicer controls.
Layer scans identify clearance, roof, contact, island and thin-feature risks. Surface checks identify facet and layer-step candidates.
All classifications are heuristics. Read `analysis_status`, scan coverage and limitations before a conclusion.
The compact response includes all issue IDs and preview paths. Append `#<issue id>` to a highlighted preview path.
Issues refer to shared `issue_guidance` and `slicer_fixes` tables. Detailed clearance probes, ceiling arrays,
overhang face indices and thickness samples stay in the full JSON at `report_path`; the response gives counts and minima.
Client summaries round floating values to six decimals. Full reports retain the computed precision.
Runs encode adjacent scan lines and planes; slice correlation expands the original probes without filling between samples.
The 4,096-run cap reports partial coverage when reached. Slice jobs use the full saved report for correlation.
Bridge candidates are grouped per part, retaining local `ceiling_regions` for path matching.
Thin section candidates include `minimum_section` endpoints and surface normals; nonparallel wedge samples remain advisory.
Print-in-place bounds cover the intersecting component boxes. Analysis from an older algorithm version requires a new run.

The analysis uses project-level process values. Adaptive schedules and local overrides can differ from its nominal grid.
`start_slice` and `export_project` return `unresolved_geometry_issues` for missing/stale analysis or open high-severity issues.
`export_project` rejects a comparison job_id; use an individual slice job. A rejected or failed export leaves no file at the destination, so you can retry with the same path.
These are warnings. They do not block slicing or export. A new revision requires a new analysis.

Concerns include `fine_detail` and `flexible_feed` alongside the original seven categories.
The guide covers upright curves, fine layers/nozzles, adaptive domes, flexible feed paths and separate support materials.
Guidance checks the current layer height against positive profile limits. It does not change hardware or generate a GUI Adaptive profile.

For support concerns, `support_paths` distinguishes same-material, single-nozzle material changes and separate-nozzle candidates.
Unknown or mismatched nozzle declarations require hardware confirmation. A candidate does not prove material or feeder compatibility.

New slice jobs save `inspection.json` and return a compact summary through `get_job`.
Jobs snapshot matching geometry as `geometry.json`. Each plate's `geometry_comparison` links evidence to geometry issue IDs.
Evidence includes paths in sampled nominal clearances, bridge/overhang segments, cosmetic seam candidates and travel over emitted top paths.
Intended ironing regions report sampled coverage, not a continuous-surface guarantee.
`inspect_slice` also saves a full report and returns `report_path`. Raw moves and observation examples stay in that file;
the response retains counts, lengths, issue results and margins. Compact text and structured content remain available over MCP.

Clearance margins use emitted `LINE_WIDTH`, saved feature widths and the first-layer width, with current layer height for Z gaps.
They estimate round-ended bead envelopes. Values below 0.1 mm warrant review; overlap or interior obstruction is a candidate failure.
Missing boundary paths remain unknown. Positive margins do not resolve geometry warnings: actual spread and roof sag remain unverified.
Bridge matching compares bead footprints with local ceiling candidates through the emitted layer height, including rounding tolerance.
Travel lengths cover only exposed top footprints at the current print Z with no Z-hop, after removing later higher-layer bead footprints.
Only `top_surfaces` and declared cosmetic regions receive those travel observations.
Per-issue path totals can overlap. Read `shared_path_count`, `shared_with_geometry_issue_ids` and `unique_path_totals` before adding them.

The inspector applies a common archived extruder offset. Different offsets or multiple plate origins require mapping and remain unknown.
Use `inspect_slice` for an existing sliced import or an exact succeeded job.

Inspection reports commanded targets and nominal slicer comments. It does not measure temperature, attained speed or physical quality.
Unsupported firmware branches and tool mappings remain unknown. Wall order still requires preview review. For outer-wall joins use the separate [seam verifier](seam-placement.md); verify unknowns in Studio Preview.

Profile resolution includes inherited and included templates when importing with explicit profiles.
Existing saved projects retain their embedded startup commands. Re-import with corrected profiles and slice again to replace old commands.
An inspection warning or unknown result is separate from the Studio job's success status.

## Values and scopes

Use JSON numbers, booleans, enum strings, and arrays.
Single-nozzle vector options still require arrays. Nullable vectors accept `null` elements.
Percent options accept numbers or percentage strings.
Float-or-percent options preserve the difference between `10` and `"10%"`.
Use the serialized enum value from `list_options`.

| Scope | Target fields |
| --- | --- |
| `project` | No target |
| `object` | `object_id` |
| `volume` | `object_id`, `volume_id` |
| `height_range` | `object_id`, `min_z`, `max_z` |
| `plate` | `plate_index`, starting at 1 |
| `filament` | `filament_index`, starting at 0 |

Only Studio's persisted plate fields accept plate overrides.
The server rejects unsupported scopes and protected fields. The catalog does not imply unrestricted write access to all 603 options.

For `start_slice`, `plate_index: 0` selects all plates. Positive indexes start at 1.
This selection differs from the target required for a plate override.

## Spatial edits

Read `bambustudio://spatial-edits` before an edit.
The same examples exist in [spatial-edits.json](../src/bambustudio_mcp/data/spatial-edits.json).

| Action | Behavior |
| --- | --- |
| `rotate` | Apply relative XYZ angles, keep the instance's XY bounding-box centre where it was, then place it on the bed |
| `paint` | Enforce, block, or clear support paint or seam paint on selected faces |
| `modifier_box` | Add a box modifier with local configuration values |
| `remove_modifier` | Remove a selected modifier volume |
| `height_range` | Apply configuration values within a height range |
| `layer_heights` | Replace an object's variable layer profile |

Paint selects original face indexes or a box in world millimeters.
Modifier boxes use object coordinates in millimeters.
Paint affects every instance of the shared mesh resource. It replaces earlier subface paint on selected faces.
Unselected faces retain their paint.

Rotation does not move other instances. Before 0.8.1, rotation turned the instance about the world origin and could move it off the plate.
A layer profile replaces the complete previous profile. Its Z values must increase from zero or a positive value.
Layer heights must obey the nozzle limits.

## Geometry and archive limits

Geometry reports cover dimensions, components, face orientation, watertightness, conditional volume, sampled thickness, overhangs, and bed contact.
SVG files provide static geometry previews. These reports do not calculate stress or strength.

The server accepts millimeter projects only. Archive limits are 1 GiB total and 512 MiB per entry.
The server rejects cyclic components, malformed references, and unknown runtime versions.
It preserves unknown project entries. After edits, it removes known stale slice artifacts and previews.
Studio regenerates artifacts where the runtime supports them.

Read the [verification limits](verification.md) before you interpret coverage or slice results.
