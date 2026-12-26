# 🧩 BambuStudio MCP

### Less menu diving. More informed slices.

![Platform: Linux x86-64](https://img.shields.io/badge/platform-Linux_x86--64-222222)
![Transport: MCP stdio](https://img.shields.io/badge/MCP-stdio-7c3aed)
![Clients: Claude Code and Codex](https://img.shields.io/badge/clients-Claude_Code_%2B_Codex-0d9488)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
[![subhashdasyam/bambustudio-mcp MCP server](https://glama.ai/mcp/servers/subhashdasyam/bambustudio-mcp/badges/score.svg)](https://glama.ai/mcp/servers/subhashdasyam/bambustudio-mcp)

![Demo: STL input, Claude Code tool calls, slice comparisons, and 3MF export](assets/images/bambustudio-mcp-demo-preview.gif)

Give Claude Code or Codex the tools to inspect a part, change its print configuration, and compare actual BambuStudio slices.

**STL or 3MF in. Configured 3MF out.**
Latest release: [**BambuStudio MCP 0.8.1**](https://github.com/subhashdasyam/bambustudio-mcp/releases/tag/0.8.1) · [Release notes](docs/release-0.8.1.md)

### Compatibility update (0.9.0)

This branch targets Bambu Studio 2.9.2.65 with a regenerated configuration catalog and exact-version guard. See [compatibility notes](docs/release-0.9.0.md).

### What’s new in 0.8.1

Bug fixes. [Release notes](docs/release-0.8.1.md)

- **Rotation stays on the plate.** `edit_regions` rotate now keeps the part's XY position instead of turning it about the world origin.
- **History in edit order.** `inspect_project` lists revisions oldest first, in the order they were made.
- **Clean failed exports.** `export_project` rejects comparison jobs and never leaves an empty file that blocks a retry.

### What’s new in 0.8.0

- **Hide visible seams.** Confirm the display face and hidden strip, apply seam paint or a supported preset, then use `verify_seams` on the exact slice. [Seam workflow](docs/seam-placement.md)
- **Pause for enclosed magnets.** Confirm the closing layer in Studio Preview, stage a native pause, then re-slice and verify it. The hybrid cavity itself is designed in CAD. [Magnet-pocket workflow](docs/magnet-pockets.md)
- **Tune one variable at a time.** Get profile-aware trials for overhang speed, Contour scarf, retraction, first-layer bed temperature and flow without overwriting the baseline. [Quality trials](src/bambustudio_mcp/data/quality-trials.md)

Slice warnings now have a built-in diagnosis workflow. `get_job` explains recognized native warnings;
`diagnose_warning` compares GUI messages with saved settings, geometry candidates and exact-revision job evidence.
See [warning diagnosis](docs/warning-diagnosis.md) before searching upstream source.

Reusable process and filament libraries now support configured local or SSH targets, previews, revision guards and backup/restore.
Apply selected preset settings to a project as a new revision after checking printer/nozzle and material-slot compatibility.
See [preset setup and examples](docs/reusable-presets.md).
Start with an STL model or a saved 3MF project. Export the configured result as a new 3MF project for BambuStudio.

> **This MCP server is for BambuStudio, the desktop slicer. It is NOT for Bambu Lab printer control.**
> It runs outside BambuStudio and does not change BambuStudio source code.
> It works with saved projects, not unsaved changes in the GUI.

[Quick start](#-quick-start) · [Example requests](#-give-your-assistant-a-print-brief) · [Documentation](#-go-deeper) · [Evidence](docs/verification.md)

## ✨ What it does for your print

Ask for a stronger bracket, fewer supports, or a cleaner visible face. Give the assistant your material, load directions, and priorities.

The assistant proposes changes. The server applies supported edits to project copies and runs BambuStudio for time and filament estimates.
The source project stays unchanged.

| Your goal | Tools that help |
| --- | --- |
| Understand the part | Dimensions, overhangs, bed contact, sampled thickness, and SVG previews |
| Plan reinforcement | Orientation, walls, infill, object overrides, and local box modifiers |
| Refine the finish | Layer heights, seam paint, support paint, and process options |
| Compare the cost | The unchanged baseline plus up to seven alternatives, with time and filament estimates |
| Keep useful experiments | Project revisions, history restore, and export to a new file |
| Search the controls | A versioned catalog of 653 source-derived FFF options, with types, units, ranges, and scope rules |
| Understand a slice warning | Native messages, versioned explanations, scoped settings and related geometry candidates |

**Strength and surface quality need physical checks.** Geometry and slice estimates do not prove either result.
The catalog has explicit restrictions. It does not mean that every GUI control or option combination has complete verification.

The assistant supplies advice through Claude Code or Codex. The server supplies local tools and slice results.
It needs no separate model service. Your chosen client still determines how it sends data to its model provider.

Before print recommendations or slices, the assistant asks for missing filament details, including brand and exact product/variant.
It uses the client's web search for official manufacturer specifications and cites source URLs.
If exact specifications cannot be verified or web search is unavailable, it uses a compatible Generic material profile.
Generic values remain starting points for calibration and a small physical sample.

Structured preparation tools record the actual printer, active nozzles, filaments, calibration, and physical observations.
They also ask for firmware, build plate, environment, intended use and each spool's feeding path.
`get_print_guidance` reports missing inputs and setup mismatches, then selects sourced checks for the stated concern.
Slice jobs also inspect embedded G-code targets, object layers and feature feeds. Unknown firmware behavior remains unknown.
Before slicing, `analyze_geometry` reports heuristic risks for clearances, horizontal holes, bed contact, islands, bridges and thin or stepped features.
Show its highlighted SVG previews, then use `inspect_slice` to connect commanded paths with the geometry issue IDs.
Missing analysis and unresolved high-ranked issues return warnings during slicing and export.
Guidance covers upright curves, finer layers/nozzles, adaptive domes, flexible feed and support removal for P1S and other Bambu printers.
Hardware limits apply. A P1S has one nozzle. Separate-nozzle support requires compatible multi-nozzle hardware and materials.

## 🚀 Quick start

### 1. Prepare the server

Use Linux x86-64, Python 3.11 or later, and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Install Claude Code or Codex before its registration step.

Open a terminal in this repository. Run these commands in the same shell:

```bash
export BAMBUSTUDIO_MCP_DIR="$(pwd -P)"
uv sync --frozen
mkdir -p "$BAMBUSTUDIO_MCP_DIR/runtime"
```

### 2. Get BambuStudio from GitHub Releases

The supported runtime is **BambuStudio `02.09.02.65` (2.9.2.65 Public Release)**.
The commands use the Ubuntu 24.04 AppImage from the [official release](https://github.com/bambulab/BambuStudio/releases/tag/v02.09.02.65).
Other Studio versions fail the exact version check. Existing 2.8.4 installations should use MCP [0.8.1](https://github.com/subhashdasyam/bambustudio-mcp/releases/tag/0.8.1); see the [upstream download-retirement notice](https://github.com/bambulab/BambuStudio/issues/13814).

Download the AppImage:

```bash
export BAMBUSTUDIO_APPIMAGE="BambuStudio_ubuntu24.04-v02.09.02.65-20261208142859.AppImage"
curl --fail --location \
  "https://github.com/bambulab/BambuStudio/releases/download/v02.09.02.65/$BAMBUSTUDIO_APPIMAGE" \
  --output "$BAMBUSTUDIO_MCP_DIR/runtime/$BAMBUSTUDIO_APPIMAGE"
(
  cd "$BAMBUSTUDIO_MCP_DIR/runtime" &&
  printf '%s  %s\n' '7a94fed5e851157dd6ec18877a7657dd6d6407284c592736d3144555ed5bc04c' "$BAMBUSTUDIO_APPIMAGE" | sha256sum --check
)
```

Extract the AppImage into `runtime/squashfs-root`:

```bash
chmod +x "$BAMBUSTUDIO_MCP_DIR/runtime/$BAMBUSTUDIO_APPIMAGE"
(
  cd "$BAMBUSTUDIO_MCP_DIR/runtime" &&
  "./$BAMBUSTUDIO_APPIMAGE" --appimage-extract > extraction.log
)
```

The AppImage contains the executable, resources, and profiles. No separate profile download is necessary.
The repository ignores `/runtime/` through [.gitignore](.gitignore).

Already have the AppImage? Use the [instructions for a local download](docs/installation.md#use-an-existing-download).
For asset checksums and runtime problems, read the [installation guide](docs/installation.md).

### 3. Set the runtime and workspace paths

```bash
export BAMBUSTUDIO_EXECUTABLE="$BAMBUSTUDIO_MCP_DIR/runtime/squashfs-root/AppRun"
export BAMBUSTUDIO_PROFILES="$BAMBUSTUDIO_MCP_DIR/runtime/squashfs-root/resources/profiles"
export BAMBUSTUDIO_WORKSPACE="$HOME/.local/share/bambustudio-mcp/workspace"
```

Use **`AppRun`**, which sets the path to the bundled libraries.
The workspace holds project copies, revisions, logs, and slice results. The server creates it automatically.
Keep the workspace separate from the extracted runtime. See [paths and workspace](docs/installation.md#paths-and-workspace).

### 4. Connect your assistant

Run the command for your client in the same shell.
The command stores the current paths in the client configuration.

<details open>
<summary><strong>Claude Code</strong></summary>

```bash
claude mcp add bambustudio --scope user --transport stdio \
  --env "BAMBUSTUDIO_EXECUTABLE=$BAMBUSTUDIO_EXECUTABLE" \
  --env "BAMBUSTUDIO_PROFILES=$BAMBUSTUDIO_PROFILES" \
  --env "BAMBUSTUDIO_WORKSPACE=$BAMBUSTUDIO_WORKSPACE" \
  -- "$(command -v uv)" --directory "$BAMBUSTUDIO_MCP_DIR" \
  run --frozen bambustudio-mcp

claude mcp get bambustudio
claude mcp list
```

Keep `bambustudio` before `--env`. Claude accepts multiple values after each `--env` option.
The `--scope user` option makes the server available across your projects.

</details>

<details open>
<summary><strong>Codex</strong></summary>

```bash
codex mcp add bambustudio \
  --env "BAMBUSTUDIO_EXECUTABLE=$BAMBUSTUDIO_EXECUTABLE" \
  --env "BAMBUSTUDIO_PROFILES=$BAMBUSTUDIO_PROFILES" \
  --env "BAMBUSTUDIO_WORKSPACE=$BAMBUSTUDIO_WORKSPACE" \
  -- "$(command -v uv)" --directory "$BAMBUSTUDIO_MCP_DIR" \
  run --frozen bambustudio-mcp

codex mcp get bambustudio
codex mcp list
```

</details>

Start a new client session. Ask the assistant:

> Call the BambuStudio `get_environment` tool. Show the runtime version, compatibility result, and profiles path.

The expected version is `02.09.02.65`. The compatibility result must be `true`.
Ask for `list_profiles` to check access to the bundled profiles.
The client starts the server automatically. You do not need a separate server terminal.

For a previous registration or a connection error, read the [client guide](docs/clients.md).

## 🎯 Give your assistant a print brief

### From STL to a configured 3MF

> Open `/absolute/path/bracket.stl`. Use `list_profiles` to find compatible machine, process, and filament profiles.
> Use profiles for my machine, material, and nozzle. Inspect the part and compare two print configurations against the baseline.
> Export my selected revision as `/absolute/path/bracket-configured.3mf` for review in BambuStudio.

### A bracket with a job to do

> Open `/absolute/path/bracket.3mf`. Use PETG and the current 0.4 mm nozzle profile.
> The screws hold the back face. A downward load acts on the front arm.
> Preserve the holes. Compare the current project with two alternatives.
> Consider orientation, walls, local reinforcement, infill, and supports.
> Show time and filament estimates. Explain strength assumptions. Export my selected revision to a new filename.

### A visible surface that matters

> Inspect `/absolute/path/enclosure.3mf`. The front face is visible.
> Compare seam placement, layer heights, and support choices for that face.
> Show the time cost of each alternative. List the surface checks I must do on a physical print.

### A time budget with a baseline

> Open `/absolute/path/fixture.3mf`. Keep the mounting surfaces and holes unchanged.
> Compare the baseline with three alternatives under 7,200 seconds of estimated print time.
> Explain each compromise. Keep the baseline if no candidate meets the limit.

The workflow is **inspect → revise → slice → compare → export → review in BambuStudio**.
For raw STL imports, select explicit machine, process, and filament profiles with `list_profiles`.
Saved 3MF projects retain their configuration.

## 📚 Go deeper

| Guide | Contents |
| --- | --- |
| [Installation](docs/installation.md) | Official AppImage, extraction, checksums, profiles, workspace, and runtime problems |
| [Claude Code and Codex](docs/clients.md) | CLI setup, saved paths, connection checks, and the `--env` error |
| [Print preparation](docs/usage.md) | Useful input, candidate comparisons, revisions, and physical checks |
| [Tool reference](docs/reference.md) | All 32 tools, resources, scopes, value types, and spatial edits |
| [Warning diagnosis](docs/warning-diagnosis.md) | Native warning explanations, saved settings, reproduction and GUI limits |
| [Reusable presets](docs/reusable-presets.md) | Process and filament libraries, local/SSH targets, backups, and project application |
| [Verification and limits](docs/verification.md) | Recorded evidence, repeatable checks, coverage gaps, and development checks |

## 🔎 Evidence, without the magic claims

Version 0.8.0 passed **193 automated tests** (7 skipped in the default run). Version 0.8.1 adds regression tests for its three fixes; see [verification](docs/verification.md#version-081-checks). Separate BambuStudio CLI checks verified seam placement, pause timing and an overhang configuration round trip.
Earlier records also cover Claude Code and Codex workflows.
See the [evidence and its limits](docs/verification.md) before you interpret these results.

The complete-coverage release gate remains open. A compiled metadata comparison still needs a complete Studio development build.
No physical strength or finish measurements support the current results.

## License

[AGPL-3.0-or-later](LICENSE). Read the [third-party notices](NOTICE.md) for catalog provenance and dependency notices.
BambuStudio comes from its upstream release. This repository does not distribute the Studio executable.
