# Verification and known limits

[README](../README.md) · [Tool reference](reference.md)

## Recorded results

The [evidence directory](../evidence/) contains sanitized results from the implementation session.
These records describe that run. They do not describe a fresh run on your computer.
Later release runs, with more tests, are listed under the version checks below.

| Check | Recorded result | Evidence |
| --- | --- | --- |
| Automated suite (initial implementation run) | 33 passes, no failures, no skips | [verification.json](../evidence/verification.json) |
| Real Studio round trip | Successful | [live-check.json](../evidence/live-check.json) |
| Claude Code workflow | Change, slice, and export completed | [claude.json](../evidence/claude.json) |
| Codex workflow | Change, slice, and export completed | [codex.json](../evidence/codex.json) |
| MCP tool discovery | Inspector report | [inspector.json](../evidence/inspector.json) |
| BambuStudio source | No source changes | [verification.json](../evidence/verification.json) |

The baseline round trip preserved 574 values. Studio normalized one value, `filament_prime_volume`.
These results establish representative integration behavior. They do not establish every option combination or a global optimum.

## Coverage is not complete

The 0.9.0 catalog contains 653 source-derived FFF options from source revision `7aff212e8ab491fb29065973e65de5e5fe0918b8`. Historical evidence below is retained with its original runtime attribution.
Read-only fields and printer communication fields have explicit restrictions.
The catalog records metadata provenance separately from runtime evidence.

The complete-coverage release gate remains open.
A compiled exporter exists, but its local build stopped at missing Boost development libraries, version 1.83 or later.
The installed Studio runtime and the external server do not need that development build.

The metadata checks do not reproduce every rule in the Studio GUI.
A saved value can differ from the effective value after Studio normalization.
Completed jobs report normalized values from Studio's export. Review those values and slice warnings.

## Repeat the automated checks

From the repository root, install the test dependencies:

```bash
uv sync --frozen --extra test
uv run --frozen pytest -q
```

For the real Studio checks, set the runtime variables from the [installation guide](installation.md).
Set the bundled model path:

```bash
export BAMBUSTUDIO_TEST_MODEL="$BAMBUSTUDIO_MCP_DIR/runtime/squashfs-root/resources/model/Bambu_Cube.stl"
uv run --frozen pytest -q tests/test_live.py
```

Generate a separate report with a new workspace path:

```bash
uv run --frozen python tools/live_check.py "$BAMBUSTUDIO_TEST_MODEL" \
  --workspace /tmp/bambu-mcp-check --output /tmp/bambu-mcp-check.json
```

The live test compares direct CLI and MCP time estimates within 1%.
It compares filament estimates within 0.1%. Independent Studio runs can produce small differences.
Candidate comparisons mark time differences within the larger of one second or 1% of baseline time as inconclusive.

## Inspect the MCP interface

With Node.js and npm available, run:

```bash
npx @modelcontextprotocol/inspector --cli \
  uv --directory "$BAMBUSTUDIO_MCP_DIR" run --frozen bambustudio-mcp \
  --method tools/list
```

The command can download the Inspector package. It checks tool discovery, not print quality.

## Version 0.3.0 checks

On 2026-11-05, the automated suite reported 93 passes and one skipped live test.
The separate live invocation passed against the pinned BambuStudio runtime.
It covered slicing and spatial edits without a printer connection.

Regression cases cover single-nozzle P1S, A1, X1 Carbon and P2S declarations, plus multi-nozzle H2D, X2D and H2C declarations.
These cases check advice paths. They do not establish physical behavior on those printers.
The MCP handshake reports the installed package version. The lockfile and local distribution build also passed.

## Version 0.6.0 checks

The 0.6.0 release suite on 2026-11-23 reported **183 passes and three skipped live tests**.
The separate live run passed all three integration tests: the original Studio round trip,
reusable-process application followed by slicing, and native-warning diagnosis.
The warning test builds a floating component in code, reproduces Studio's native floating-regions
message with supports disabled, and verifies that the supported revision does not emit that warning class.
It also checks geometry links and successful G-code inspection. These are software checks, not physical prints.

Warning tests cover pinned-source rules and catalog keys, multiline log records, multiple plates,
deduplication, warnings before the log tail, failed jobs, incomplete jobs, malformed native results,
wrong-revision rejection, GUI version mismatch, unknown messages and compact client responses.
The 20,456-triangle stand regression checks the complete MCP diagnosis result stays below 60 KB,
alongside the existing geometry and slice-inspection bounds. Full native messages stay on disk.
MCP discovery exposes 30 tools and initialization reports package version 0.6.0.

The GUI itself was not driven by these tests. Unsaved GUI state, GUI preset reload behavior on the
user's current case, exact native feature coordinates and physical print quality remain unverified.

## Version 0.5.0 checks

The 0.5.0 release suite on 2026-11-15 reported 165 passes and two skipped live tests.
Separate live runs passed the original Studio round trip and reusable-process application followed by slicing.
Preset tests use pinned upstream resources, cover both layouts and inheritance, content and ancestry revisions,
exact backup/restore, typed settings, unsafe paths/files, concurrent creation, and bounded helper requests.
MCP tests discover 29 tools, execute preset operations, and confirm that invalid optional target configuration leaves core tools usable.
SSH tests run the real helper through a simulated SSH executable; they do not establish connectivity to a workstation.

## Version 0.4.2 checks

The 0.4.2 release checks on 2026-11-07 reported 131 automated passes and one skipped live test.
The separate real Studio slicing test passed. The real stand's geometry and slice tools each returned
less than 60,000 bytes for the complete MCP result, including compact text and structured content.
The test preserves every issue ID, checks saved raw evidence, and calls another tool on the same connection.

Bead-envelope controls cover emitted and first-layer widths, vertical layer thickness, positive and negative margins,
and an interior obstruction with no centerline crossing. Travel controls exclude Z-hop, later-covered tops and faceting links.
Bridge controls cover the emitted layer above a CAD ceiling. Shared observations have deduplicated path totals.
On the stand, both hinge-roof bridge groups match Bridge moves. The remaining flat-ceiling group overlaps wall-labelled moves;
it is not relabelled as a confirmed bridge. Positive nominal margins do not establish physical clearance or explain roof sag.

## Version 0.4.1 checks

The 0.4.1 release checks on 2026-11-07 reported 121 automated passes and one skipped live test.
The separate real Studio slicing test passed.
The stand archive also passed an MCP stdio round trip: geometry analysis returned below 1 MiB,
all issue IDs and preview links remained available, and subsequent slice inspection and tool calls succeeded.
An additional 53,000-probe regression checks that the full saved report reaches the slice job.
The 130 mm hinge test checks a tool summary below 200 KB. Probe-run controls check the original samples,
including negative controls between samples, and partial-coverage reporting when the cap is reached.
The stand's bridge candidates group into three issues. Its minimum 0.054 mm section at Z=1.46 mm
lies between nonparallel vertical and sloping faces; it is a wedge candidate, not established wall thickness.
These tests cover the oversized response that exceeded Claude Code's 10 MiB transport buffer in 0.4.0.

## Version 0.4.0 checks

The 0.4.0 release checks on 2026-11-07 reported 114 automated passes and one skipped live test.
The separate real Studio round-trip test passed. The supplied `tiiny_stand_wide.stl` regression also passed.
The adjacent archived P1S/PLA project and a fresh CLI slice supplied stand-specific path evidence.
These checks did not run a printer or establish physical fit, finish or strength.

The local STL regression skips when its source file is unavailable. The repository does not bundle that external design.

## Glama metadata and build

[glama.json](../glama.json) identifies `subhashdasyam` as the maintainer.
The [Dockerfile](../Dockerfile) starts the MCP server for Glama introspection.
The image contains no BambuStudio runtime or profiles. It cannot slice a model without those external requirements.

Use the Dockerfile contents as the build spec in Glama Admin.
Start a build after the repository update.
Check the public Schema page after Glama completes introspection.
For 0.8.1, as for 0.8.0, expect 32 tools, eight fixed resources, one resource template, and one prompt.
The MCP initialization reports the installed `bambustudio-mcp` package version, not the SDK version.
Version 0.3.0 adds conditional guidance for curves, detail, domes, flexible feed and support removal.
Version 0.4.0 adds geometry preflight, highlighted issue locations and G-code comparisons.
The maintainer-only configuration has no version field. Check Glama’s public Schema after a build; publishing a GitHub release does not verify that Glama has refreshed.

For a local build, run:

```bash
podman build -t localhost/bambustudio-mcp-glama-check:latest .
```

The [.dockerignore](../.dockerignore) excludes the local runtime, virtual environment, and generated files from the build context.
The image runs as a non-root user with a writable workspace in `/tmp`.
Successful introspection establishes MCP discovery. It does not establish runtime compatibility or print quality.

## Compare compiled metadata

This developer check requires a complete Studio development build of the same version.
The exporter uses an external CMake include. It does not edit Studio source files.

1. Configure the Studio build with `-DCMAKE_PROJECT_INCLUDE=/absolute/path/to/bambustudio-mcp/tools/exporter.cmake`.
2. Build the `bambustudio-mcp-exporter` target.
3. Compare its JSON output with [catalog.json](../src/bambustudio_mcp/data/catalog.json).
4. Resolve differences before a complete-coverage release.

## Results that still need independent checks

- Every supported option combination and every Studio dependency rule.
- Visual review of exports in the Studio GUI.
- Physical strength, layer adhesion, fatigue life, dimensions, and surface quality.
- Platforms and release assets outside the documented Linux runtime.

Use repeated baseline and candidate prints for physical claims.
See the [physical result procedure](usage.md#check-the-physical-result).

## Version 0.7.0 seam controls

The original seam-specific live test used BambuStudio `02.08.04.57` CLI and a synthetic 20 × 20 × 5 mm box. With `seam_position: back`, it expects 25 closed outer-wall joins in the rear box and zero in the protected front. It then paints the front as a negative control and checks that the new slice flags the 25 front joins even though the process still specifies `back`. Tests also verify wrong-revision and wrong-plate rejection and that incomplete toolpath evidence cannot pass.

The package, lockfile, and MCP initialization report 0.7.0. MCP discovery includes 31 tools. No printer is used.

## Version 0.8.0 checks

The [published release](https://github.com/subhashdasyam/bambustudio-mcp/releases/tag/0.8.0) reports **193 automated passes and seven skips** in the default run. Separate checks on the pinned `02.08.04.57` CLI verified 25 rear joins with none on the protected front, caught a deliberately front-painted slice, verified a single native pause before extrusion at the selected layer, and observed the adjusted 25% and 50% overhang speeds in the re-sliced archive. The older live round-trip test crashed on the synthetic fixture both before and after the seam change and is not counted as a live pass. No physical print was run.

## Version 0.8.1 checks

Version 0.8.1 fixes three bugs and adds regression tests in `tests/test_project.py`:

- `test_rotate_keeps_instance_in_place` (four angle sets) checks that rotation keeps the XY bounding-box centre and places the part on the bed.
- `test_history_is_in_edit_order` forces revision IDs that sort opposite to edit order and checks the history order.
- `test_export_rejects_comparison_job_without_leaving_a_file` and `test_failed_sliced_export_leaves_no_file_and_allows_retry` check that a rejected export leaves no file and a retry to the same path works.

Each new test fails on 0.8.0 and passes on 0.8.1. No full default run with all dependencies installed is recorded for 0.8.1 yet. Run `uv run pytest` and record the count before you publish the release.

## Version 0.9.0 compatibility checks

The Ubuntu 24.04 binary from the official `v02.09.02.65` release was checked against
the 2.8.4 baseline using the same synthetic/bundled fixture. The source revision,
binary and AppImage checksums, inventory comparison, and exact-run results appear in
[studio-2.9.2.65-compatibility.json](../evidence/studio-2.9.2.65-compatibility.json).
The [schema delta](../evidence/studio-2.9.2.65-schema-delta.json) covers all previous
603 definitions plus the 50 newly discovered definitions. Existing option types and
decoded static defaults agree; 19 existing definitions have changed validation
metadata. One representative new-runtime archive preserves all 621 compared
catalog values without normalization; the old baseline preserves 574 with one
normalization. These counts refer to keys actually present in the tested project,
not exhaustive coverage of every option combination.

The original four native checks passed on both runtimes, including native warnings,
spatial round-trip and direct CLI comparison, positive/negative seam verification,
and native layer-pause ordering. The candidate adds a real stdio MCP initialization,
quality edit, slice and byte-identical export workflow; additional A1, P2S and
explicit H2D profile examples; a legacy 3MF read/change/re-slice; and an upgrade
test using a copied old workspace that preserves historic slice bytes, rejects
mixed bundled paths, and verifies the fresh job's new runtime identity.

The bare H2D profile's native nozzle-count failure reproduces on both runtimes.
A confirmed synthetic two-standard-nozzle layout resolves it on the new runtime.
See [installation](installation.md#multi-nozzle-profile-import) for the narrow
example and native T-command diagnostic limitations. No physical printer, GUI
rendering, other OS, or every machine/filament combination has been verified.
The compiled metadata exporter remains separate from these source and native CLI
checks. Do not call the catalog complete.

The full candidate regression run (with real Studio and the legacy 3MF fixture)
reported **214 tests passed, two skipped**, with no failures. The separately
tested profile-origin and old-workspace patch reported **20 passes**, including
the two additional unique tests. The skips are both undistributed design files;
the earlier 15-second timeout on the 53,000-region test was also reproduced on
the old code and resolved by a test-only polling allowance. Neither production
timeouts nor the data/transport assertions were weakened.

An installed wheel smoke run then passed **44 tests**, including the real stdio
quality slice/export and old-workspace upgrade on the packaged 0.9.0 code.
The Glama maintainers-only manifest remains valid; the MCP handshake advertises 0.9.0.


### Nozzle capacity follow-up (27 December 2026)

The exact new Studio AppImage was checked again against the same bundled cube.
On merged commit `bead3b2`, H2D capacity `[1,1]` with slot IDs `[0,9]` was
accepted by MCP and Studio produced a successful slice while retaining those
values in the exported archive. A capacity-only edit from `[1,1]` to `[1,0]`
with installed counts `[1,1]` and slots `[0,1]` also reached Studio and
produced a successful slice. This is a saved-layout consistency gap, not a
demonstrated physical printer failure. A successful slice alone is not proof
that the physical layout is valid.

Studio's pinned [PrintConfig.cpp](https://github.com/bambulab/BambuStudio/blob/v02.09.02.65/src/libslic3r/PrintConfig.cpp)
and [PresetBundle.cpp](https://github.com/bambulab/BambuStudio/blob/v02.09.02.65/src/libslic3r/PresetBundle.cpp)
define slots in global physical order, with gaps for missing nozzles. The bundled
H2D and H2C 0.4 mm profiles have capacities `[1,1]` and `[1,6]` respectively.
The validator checks any explicitly edited capacity against the installed counts,
requires a complete positive-integer capacity declaration, and bounds nonempty
slot lists within their configured extruder segments when capacity is known.
An empty slot array retains Studio's dense fallback; incomplete inherited
capacity is not a physical bound, and unrelated edits do not synthesize metadata.

The new tests reject capacity-only conflicts, missing or malformed capacity
declarations, and invalid slot IDs without creating a project revision.
A native H2C slice with sparse slots `[0,3]` and capacity `[1,6]` passes; the
A1, P2S and H2D profile slice controls also pass. All layouts are synthetic,
configuration-level checks. This does not verify actual installed nozzles,
firmware behavior or a physical print.

The follow-up installed-wheel regression run used the checksum-verified
Ubuntu 24.04 AppImage and bundled cube, and reported **224 passed, four
skipped**, with no failures (223.63 seconds). The skips were two undistributed
external design fixtures and the optional prior-version archive and workspace,
which were not copied into this fresh test environment. The earlier direct
old/new migration evidence remains unchanged.
