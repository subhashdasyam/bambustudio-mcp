from __future__ import annotations

import asyncio
import json
from importlib.resources import files
from importlib.metadata import version
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from .service import Service

FILAMENT_INSTRUCTIONS = (
    "Before print recommendations or slices, confirm the filament material, brand, exact product/variant and color. "
    "Ask about drying history and calibration. "
    "Ask only for missing details. Do not infer the actual spool from a saved profile. "
    "Use the client's web search to find official manufacturer specifications for that exact product. Cite the source URLs. "
    "Never substitute specifications for another product or variant. "
    "If exact specifications cannot be verified or web search is unavailable, use a Generic profile from list_profiles. "
    "Match the confirmed material, printer and nozzle. "
    "If the material is unknown or no compatible Generic profile exists, ask the user before proceeding. "
    "Identify values from manufacturer specifications, profiles and calibration. Label Generic values as unverified starting points. "
    "Check saved filament settings against the confirmed spool before slicing."
)

INSTRUCTIONS = f"""Prepare saved BambuStudio projects; never control a printer. Inspect the project and options first. Confirm the actual printer, every active nozzle and filament. Ask for intended loads, critical surfaces and time constraints when missing. {FILAMENT_INSTRUCTIONS} Read bambustudio://quality-guide and call get_print_guidance before recommendations. Record user declarations with record_print_context. Resolve missing inputs and hardware/material mismatches. Run analyze_geometry for the exact revision before slicing, show its highlighted SVG previews, and explain unresolved issue IDs. Ask about moving parts, hinges, fitting holes, cosmetic faces and load direction. Suggest a small cut-out joint coupon before a long moving-part print. Use explicit revisions for changes. Compare alternatives against an unchanged baseline. Review get_job inspection or call inspect_slice for existing sliced archives. Check commands separately from saved settings. Use matched physical samples for fit and finish decisions. Geometry and slicer estimates do not prove strength or finish. Read bambustudio://guide before recommendations. Studio's unsaved GUI state is not synchronized. For a GUI slicing warning, call diagnose_warning first with its exact text, saved revision, affected object/plate and GUI version when known. Review get_job native_diagnostics and supply its slice job_id for reproduction. Use bundled warning rules, saved settings, geometry and G-code evidence before external research. Unknown warnings stay unknown; source lookup is a last fallback and must match the Studio version, never assume master. No warning in CLI artifacts does not establish resolution in the GUI. For a cosmetic seam, confirm the aesthetic front and hidden strip with the user; geometry alone cannot determine intent. Use revision-scoped seam painting or supported seam_position settings, then verify_seams for the exact completed slice and plate. Fail or unknown is not a clean-seam result: adjust and reslice, or inspect Studio's Seam preview and ask for confirmation. For magnet pockets, read bambustudio://magnet-pockets; get the user's confirmation of the roof layer and physical clearance before staging a pause. For preventive quality settings or print defects, read bambustudio://quality-trials and request one revision-scoped quality candidate. Never apply universal numeric overrides. Poll jobs until terminal status. Preserve the original and export to a new filename."""


def compact_result(report):
    return CallToolResult(content=[TextContent(type="text",text=json.dumps(report,separators=(",",":")))],structuredContent=report)


def create_server(service=None):
    service = service or Service()
    mcp = FastMCP("BambuStudio", instructions=INSTRUCTIONS)
    # FastMCP 1.23.3 otherwise publishes the SDK version instead of this package's version.
    mcp._mcp_server.version = version("bambustudio-mcp")
    read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
    from .preset_tools import register
    register(mcp,service,compact_result)

    @mcp.tool(annotations=read)
    async def get_environment() -> dict:
        """Report the Studio runtime, supported version, profiles location, and honest configuration coverage."""
        return await asyncio.to_thread(service.runtime.environment)

    @mcp.tool(annotations=read)
    def list_profiles(query: str = "", kind: str | None = None) -> dict:
        """Find machine, process, or filament profiles. Use exact names or paths when importing models."""
        return {"profiles": service.runtime.list_profiles(query, kind)}

    @mcp.tool(annotations=write)
    async def open_project(path: str, machine_profile: str | None = None, process_profile: str | None = None,
                           filament_profiles: list[str] | None = None) -> Annotated[CallToolResult, dict]:
        """Copy a saved 3MF into an isolated workspace, or import a model with explicit profiles through Studio."""
        return compact_result(await asyncio.to_thread(service.open_project, path, machine_profile, process_profile, filament_profiles))

    @mcp.tool(annotations=read)
    def inspect_project(project_id: str, revision: str | None = None) -> dict:
        """Inspect objects, volumes, resource IDs, instances, plates, bounds, and revision history."""
        return service.inspect_project(project_id, revision)

    @mcp.tool(annotations=read)
    def list_options(query: str = "", scope: str | None = None, offset: int = 0, limit: int = 50) -> dict:
        """Search the full versioned FFF configuration catalog; inspect types, units, ranges, defaults and scopes."""
        return service.catalog.list(query, scope, offset, limit)

    @mcp.tool(annotations=read)
    def get_settings(project_id: str, revision: str | None = None, scope: str = "project", target: dict | None = None,
                     keys: list[str] | None = None) -> dict:
        """Read settings and their origin. Scopes: project, plate, object, volume, height_range, filament.

        target selects plate_index (1-based), object_id, volume_id, min_z/max_z, or filament_index (0-based).
        Use keys to bound the response. Studio-normalized settings are returned by completed slice jobs.
        """
        return service.get_settings(project_id, revision, scope, target, keys)

    @mcp.tool(annotations=write)
    def record_print_context(project_id: str, revision: str, context: dict) -> dict:
        """Replace user-declared hardware, filament, calibration and physical observations for this project.

        Read bambustudio://print-context for the exact input shape. This records declarations, not verified measurements.
        It does not edit the 3MF. Observations apply only to this revision; optional job_id must match a succeeded slice.
        """
        return service.record_print_context(project_id, revision, context)

    @mcp.tool(annotations=read)
    def get_print_guidance(project_id: str, revision: str | None = None,
                           quality_scenario: str | None = None, quality_evidence: dict | None = None) -> dict:
        """Return deterministic missing-input questions, context/settings mismatches and sourced rules for selected concerns.

        Select concerns from bambustudio://quality-guide. Inputs are user declarations; no physical quality is inferred.
        Optional quality_scenario and quality_evidence produce one read-only preventive or defect-driven candidate,
        using the current Bambu catalog and confirmed matching setup. See bambustudio://quality-trials.
        """
        return service.get_print_guidance(project_id, revision, quality_scenario, quality_evidence)

    @mcp.tool(annotations=read)
    async def diagnose_warning(project_id: str, revision: str | None = None, warning_text: str = "",
                               job_id: str | None = None, target: dict | None = None,
                               studio_version: str | None = None) -> Annotated[CallToolResult, dict]:
        """Diagnose a native Studio warning using bundled sourced rules and exact-revision slice evidence first.

        Paste warning_text (up to 4000 characters), or supply an individual slice job_id, including failed jobs.
        target optionally selects object_id and 1-based plate_index from inspect_project. studio_version is the
        GUI version as reported by the user. Returns missing details, scoped settings, related geometry IDs,
        native log/result warnings and next checks. Geometry links and English message recognition are heuristic;
        unsaved GUI state and native feature locations are unknown. No warning observed does not mean resolved.
        """
        return compact_result(await asyncio.to_thread(service.diagnose_warning, project_id, revision, warning_text,
                                                      job_id, target, studio_version))

    @mcp.tool(annotations=read)
    async def inspect_slice(project_id: str, revision: str | None = None, job_id: str | None = None) -> Annotated[CallToolResult, dict]:
        """Inspect embedded G-code targets, object layers and feature feeds without running it.

        With job_id inspect that exact succeeded revision; otherwise inspect the saved project, including older sliced imports.
        Compact results retain counts, shared path totals and bead-edge margins; raw paths stay at report_path. Geometry comparisons link paths to issue IDs from the exact revision. Unknown firmware, plate origins and extruder mappings remain unknown. Targets do not establish actual temperatures or physical fusion.
        """
        return compact_result(await asyncio.to_thread(service.inspect_slice, project_id, revision, job_id))

    @mcp.tool(annotations=read)
    async def verify_seams(project_id: str, revision: str, job_id: str, plate_index: int,
                           regions: dict) -> Annotated[CallToolResult, dict]:
        """Check inferred outer-wall joins against confirmed seam regions for one completed slice plate.

        Give protected_front_mm and hidden_target_mm as nonoverlapping [min_xyz,max_xyz]
        boxes in absolute plate G-code millimetres. Do not copy mesh-relative bounds.
        Pass requires observed closed joins, none touching the front or outside the
        target, and no unsupported seam evidence. Never implies a mark-free print.
        """
        return compact_result(await asyncio.to_thread(service.verify_seams, project_id, revision,
                                                      job_id, plate_index, regions))

    @mcp.tool(annotations=write)
    async def magnet_pause(project_id: str, revision: str, job_id: str, plate_index: int,
                           closing_z_mm: float, stage: bool = False, confirmed_fit: bool = False) -> dict:
        """Inspect or stage a native pause on a user-confirmed magnet pocket closing layer.

        First confirm the roof's layer Z in Studio Preview and inspect the exact slice.
        stage=true with confirmed_fit=true writes a new 3MF revision for a supported
        single-plate, single-filament profile. After reslicing, call again with
        stage=false to verify M400 U1 before model extrusion on that layer. This
        never selects a roof automatically, operates a printer or guarantees fit.
        """
        return await asyncio.to_thread(service.magnet_pause, project_id, revision, job_id,
                                       plate_index, closing_z_mm, stage, confirmed_fit)

    @mcp.tool(annotations=write)
    async def apply_settings(project_id: str, revision: str, changes: dict, scope: str = "project", target: dict | None = None) -> dict:
        """Validate and apply an atomic batch to a new revision. Uses JSON numbers, booleans, enums and arrays.

        Percentage strings such as '15%' are allowed only on percent types. A filament-scope change selects
        one existing filament_index; project-scope vector values must be complete arrays. Never overwrites the source.
        """
        return await asyncio.to_thread(service.apply_settings, project_id, revision, changes, scope, target)

    @mcp.tool(annotations=write)
    async def restore_revision(project_id: str, revision: str, restore: str) -> dict:
        """Restore a historical or candidate revision as a new head; preserve all previous revisions.

        revision is the current head for concurrency protection; restore is the revision to copy.
        """
        return await asyncio.to_thread(service.restore_revision, project_id, revision, restore)

    @mcp.tool(annotations=read)
    async def analyze_geometry(project_id: str, revision: str | None = None, overhang_angle: float = 45.0) -> Annotated[CallToolResult, dict]:
        """Find geometric print-risk candidates using nominal layer sections, facing clearances, roofs, bed contact and mesh facets; save highlighted SVG previews.

        Coordinates are world millimetres. Thickness is sampled geometry, not mechanical strength.
        Overhang angle is the downward-face threshold from horizontal in degrees (0..90). Results are heuristics. Read issue_guidance and slicer_fixes tables. Append #<issue id> to a highlighted preview path. Raw arrays stay at report_path for slice correlation; the response includes counts.
        """
        return compact_result(await asyncio.to_thread(service.analyze_geometry, project_id, revision, overhang_angle))

    @mcp.tool(annotations=write)
    async def edit_regions(project_id: str, revision: str, edits: list[dict]) -> dict:
        """Apply spatial edits atomically to a new revision. Read bambustudio://spatial-edits for exact shapes.

        Actions: rotate, paint, modifier_box, remove_modifier, height_range, layer_heights.
        Paint edits a shared mesh resource, affecting every instance of that resource.
        """
        return await asyncio.to_thread(service.edit_regions, project_id, revision, edits)

    @mcp.tool(annotations=write)
    async def start_slice(project_id: str, revision: str | None = None, plate_index: int = 0, timeout_seconds: int = 1800) -> dict:
        """Queue a detached Studio slice. Run analyze_geometry first and show its highlighted preview. Unresolved or missing geometry analysis returns warnings, not a block. Poll get_job. 0 selects all plates; positive indexes are 1-based."""
        return await asyncio.to_thread(service.start_slice, project_id, revision, plate_index, timeout_seconds)

    @mcp.tool(annotations=read)
    def get_job(job_id: str) -> Annotated[CallToolResult, dict]:
        """Read persistent status, native_diagnostics with sourced warning explanations, log tail, estimates and output paths. Use diagnose_warning for scoped investigation."""
        return compact_result(service.get_job(job_id))

    @mcp.tool(annotations=write)
    def cancel_job(job_id: str) -> dict:
        """Cancel a queued or running job and terminate its Studio subprocesses."""
        return service.cancel_job(job_id)

    @mcp.tool(annotations=write)
    async def compare_candidates(project_id: str, revision: str, candidates: list[dict], constraints: dict | None = None) -> dict:
        """Compare unchanged baseline with 1..7 alternatives, each {name, changes} or {name, revision}.

        Returns immediately with a persistent comparison job; poll get_job. Numeric constraints:
        max_time_seconds, max_filament_g. Spatial candidates use revisions made with
        edit_regions. Reports time/material estimates and tradeoffs; strength/finish remain unverified.
        """
        return await service.compare_candidates(project_id, revision, candidates, constraints)

    @mcp.tool(annotations=write)
    def export_project(project_id: str, revision: str, destination: str, job_id: str | None = None) -> dict:
        """Export to a new filename. Supply a succeeded job_id to export that exact revision with slicing artifacts."""
        return service.export_project(project_id, revision, destination, job_id)

    @mcp.tool(annotations=write)
    async def open_in_studio(project_id: str, revision: str | None = None) -> dict:
        """Launch the saved revision in Studio for review. This does not synchronize or replace unsaved GUI state."""
        return await asyncio.to_thread(service.open_in_studio, project_id, revision)

    @mcp.resource("bambustudio://magnet-pockets")
    def magnet_pocket_guide() -> str:
        return files("bambustudio_mcp.data").joinpath("magnet-pockets.md").read_text(encoding="utf-8")

    @mcp.resource("bambustudio://quality-trials")
    def quality_trial_guide() -> str:
        return files("bambustudio_mcp.data").joinpath("quality-trials.md").read_text(encoding="utf-8")

    @mcp.resource("bambustudio://guide")
    def guide() -> str:
        """Evidence-led print preparation procedure and reference sources."""
        return files("bambustudio_mcp.data").joinpath("guide.md").read_text()

    @mcp.resource("bambustudio://spatial-edits")
    def spatial_edits() -> str:
        """Spatial edit inputs, units, and example requests."""
        return files("bambustudio_mcp.data").joinpath("spatial-edits.json").read_text()

    @mcp.resource("bambustudio://quality-guide")
    def quality_guide() -> str:
        """Sourced preparation rules, prerequisites, candidate settings and physical acceptance checks."""
        return files("bambustudio_mcp.data").joinpath("quality-guide.json").read_text()

    @mcp.resource("bambustudio://print-context")
    def print_context() -> str:
        """Exact user-declaration input shape and example for record_print_context."""
        return files("bambustudio_mcp.data").joinpath("print-context.json").read_text()

    @mcp.resource("bambustudio://coverage")
    def coverage() -> str:
        return json.dumps(service.catalog.data["coverage"], indent=2)

    @mcp.resource("bambustudio://catalog")
    def catalog() -> str:
        """Complete versioned catalog. Prefer list_options for paginated queries."""
        return json.dumps(service.catalog.data, indent=2)

    @mcp.resource("bambustudio://project/{project_id}")
    def project_report(project_id: str) -> str:
        return json.dumps(service.inspect_project(project_id), indent=2)

    @mcp.prompt()
    def prepare_print(project_id: str, intended_use: str = "unspecified") -> str:
        return f"Read bambustudio://guide and bambustudio://quality-guide. Inspect project {project_id}. Intended use: {intended_use}. {FILAMENT_INSTRUCTIONS} Call get_print_guidance and record confirmed inputs with record_print_context. Resolve missing inputs and mismatches for the actual printer, nozzles and filaments. Obtain missing load, attachment, surface, tolerance and time requirements. Explain geometry observations separately from mechanical hypotheses. Run analyze_geometry for the exact revision, show highlighted risks and preserve their issue IDs. Suggest a small hinge/clearance coupon before a long print. Make reversible candidates, compare against baseline, inspect actual slice commands, and export the selected revision. Use matched physical samples and record fit/finish observations for their exact revision. Never claim measured strength or finish without physical evidence."

    return mcp


def main():
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
