from __future__ import annotations

import asyncio
import copy
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

from .catalog import Catalog
from .common import atomic_json, identifier, locked
from .geometry import analyze
from .project import Project, children, metadata
from .runtime import Runtime
from .reports import geometry_summary, inspection_summary
from .presets import Presets, editable_setting


class Service:
    def __init__(self, workspace=None, runtime=None):
        self.workspace = Path(workspace or os.environ.get("BAMBUSTUDIO_WORKSPACE", "~/.local/share/bambustudio-mcp")).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.runtime = runtime or Runtime()
        self.catalog = Catalog()
        self.presets = Presets()

    def _directory(self, project_id):
        path = self.workspace / "projects" / identifier(project_id)
        if not (path / "project.json").is_file():
            raise ValueError("Unknown project_id")
        return path

    def _load(self, project_id, revision=None):
        directory = self._directory(project_id)
        state = json.loads((directory / "project.json").read_text())
        revision = revision or state["head"]
        identifier(revision)
        path = directory / f"{revision}.3mf"
        if not path.is_file():
            raise ValueError("Unknown project revision")
        return directory, state, revision, Project(path)

    def _commit(self, directory, state, parent, project, changes, invalidate=True):
        if state["head"] != parent:
            raise ValueError("Stale revision; inspect the current project and retry")
        revision = uuid.uuid4().hex
        project.save(directory / f"{revision}.3mf", invalidate=invalidate)
        atomic_json(directory / f"{revision}.json", {"revision": revision, "parent": parent, "changes": changes})
        state["head"] = revision
        atomic_json(directory / "project.json", state)
        return {"project_id": state["project_id"], "revision": revision, "parent": parent, "changes": changes,
                "slice_valid": False, "path": str(directory / f"{revision}.3mf")}

    def open_project(self, path, machine_profile=None, process_profile=None, filament_profiles=None):
        source = Path(path).expanduser().resolve()
        if not source.is_file():
            raise ValueError("Input file does not exist")
        project_id, revision = uuid.uuid4().hex, uuid.uuid4().hex
        directory = self.workspace / "projects" / project_id
        directory.mkdir(parents=True)
        working = directory / f"{revision}.3mf"
        profiles = {}
        for kind, name in [("machine", machine_profile), ("process", process_profile)]:
            if name:
                profiles[kind] = self.runtime.resolve_profile(name, kind)
        profiles["filament"] = [self.runtime.resolve_profile(name, "filament") for name in (filament_profiles or [])]
        if source.suffix.lower() == ".3mf" and not any([machine_profile, process_profile, filament_profiles]):
            project = Project(source)
            shutil.copyfile(source, working)
        else:
            self.runtime.require()
            if source.suffix.lower() != ".3mf" and not (machine_profile and process_profile and filament_profiles):
                raise ValueError("Model import requires explicit machine, process, and filament profiles")
            inputs = directory / "import"
            inputs.mkdir()
            arguments = []
            general = []
            for kind in ("machine", "process"):
                if kind in profiles:
                    name = inputs / f"{kind}.json"
                    atomic_json(name, profiles[kind])
                    general.append(str(name))
            if general:
                arguments += ["--load-settings", ";".join(general)]
            filaments = []
            for i, profile in enumerate(profiles["filament"]):
                name = inputs / f"filament-{i}.json"
                atomic_json(name, profile)
                filaments.append(str(name))
            if filaments:
                arguments += ["--load-filaments", ";".join(filaments)]
            arguments += ["--export-3mf", "imported.3mf", str(source)]
            self.runtime.run(arguments, inputs)
            shutil.copyfile(inputs / "imported.3mf", working)
            project = Project(working)
        state = {"project_id": project_id, "head": revision, "source": str(source)}
        atomic_json(directory / "project.json", state)
        atomic_json(directory / f"{revision}.json", {"revision": revision, "parent": None, "changes": []})
        return dict(state, revision=revision, project=project.describe())

    def inspect_project(self, project_id, revision=None):
        directory, state, revision, project = self._load(project_id, revision)
        return {"project_id": project_id, "revision": revision, "head": state["head"], "project": project.describe(),
                "history": self._history(directory, state["head"])}

    def _history(self, directory, head):
        # Commits only extend the head, so following parents from the head gives edit order.
        records = {p.stem: json.loads(p.read_text()) for p in directory.glob("*.json") if len(p.stem) == 32}
        chain, current = [], head
        while current in records and current not in chain:
            chain.append(current)
            current = records[current].get("parent")
        ordered = chain[::-1]
        # Records left off the chain (for example after an interrupted commit) follow in write order.
        ordered += sorted(set(records) - set(chain), key=lambda r: ((directory / f"{r}.json").stat().st_mtime_ns, r))
        return [records[r] for r in ordered]

    def get_settings(self, project_id, revision=None, scope="project", target=None, keys=None):
        _, _, revision, project = self._load(project_id, revision)
        values = project.get_settings(self.catalog, scope, target)
        if keys is not None:
            values = {k: v for k, v in values.items() if k in keys}
        return {"revision": revision, "scope": scope, "settings": values,
                "evidence": "project and catalog; Studio effective export is available after slicing"}

    def record_print_context(self, project_id, revision, context):
        from .preparation import validate_context

        validate_context(context)
        directory = self._directory(project_id)
        with locked(directory / "project.lock"):
            _, state, _, _ = self._load(project_id, revision)
            if revision != state["head"]:
                raise ValueError("Stale revision")
            for observation in context.get("observations", []):
                if observation.get("job_id"):
                    job = self.get_job(observation["job_id"])
                    if job["project_id"] != project_id or job["revision"] != revision or job["status"] != "succeeded":
                        raise ValueError("Observation job must have succeeded for this exact project revision")
            record = {"revision": revision, "context": context, "evidence": "user_reported"}
            atomic_json(directory / "print-context.json", record)
        return self.get_print_guidance(project_id, revision)

    def get_print_guidance(self, project_id, revision=None, quality_scenario=None, quality_evidence=None):
        from .preparation import prepare

        directory, _, revision, project = self._load(project_id, revision)
        path = directory / "print-context.json"
        record = json.loads(path.read_text()) if path.exists() else {}
        context = record.get("context", {})
        report = prepare(self.catalog, project.settings, context)
        report.update(project_id=project_id, revision=revision, context_revision=record.get("revision"),
                      context_evidence="user_reported", context=context,
                      physical_observations=context.get("observations", []) if record.get("revision") == revision else [])
        if context.get("observations") and record.get("revision") != revision:
            report["warnings"].append({"code": "observations_from_other_revision", "revision": record["revision"]})
        geometry, unresolved = self._geometry_status(directory,revision)
        report["unresolved_geometry_issues"] = unresolved
        report["geometry_analysis_status"] = geometry.get("analysis_status") if geometry else "not_run_or_stale"
        if geometry:
            from .preparation import quality_guide
            from .preflight import GUIDE_CATEGORIES
            inferred={GUIDE_CATEGORIES.get(i["category"],i["category"]) for i in geometry["issues"]}
            selected={c["id"] for c in report["selected_guides"]}
            report["selected_guides"].extend(c for c in quality_guide()["categories"] if c["id"] in inferred-selected)
            report["inferred_concerns"]=sorted(inferred)
            if "print_in_place" in inferred:
                report["test_piece_recommendation"]="Use CAD or a manual Studio cut to isolate the risky joint with its mating surfaces. Preserve clearance, orientation and the original process. The MCP does not generate a cut-out automatically."
        if quality_scenario is not None:
            from .quality_trials import candidate
            plates = project.describe()["plates"]
            settings = dict(project.settings)
            if len(plates) == 1:
                bed = project.get_settings(self.catalog, "plate", {"plate_index": 1}).get("curr_bed_type")
                if bed:
                    settings["curr_bed_type"] = bed["value"]
            if record.get("revision") != revision:
                report["quality_trial"] = {"status": "needs_evidence", "changes": {},
                                           "reason": "Confirm the print setup on this exact revision first."}
            else:
                report["quality_trial"] = candidate(self.catalog, settings, context, quality_scenario,
                                                    quality_evidence if quality_evidence is not None else {},
                                                    len(plates) == 1)
        return report

    @staticmethod
    def _geometry_context(directory,revision):
        path=directory/"print-context.json"
        record=json.loads(path.read_text()) if path.exists() else {}
        context=copy.deepcopy(record.get("context",{}))
        if record.get("revision")!=revision:
            context.pop("cosmetic_faces",None)
        return context

    def _geometry_status(self,directory,revision):
        from .preflight import ANALYSIS_VERSION, context_signature
        path=directory/f"{revision}-geometry-report.json"
        report=json.loads(path.read_text()) if path.exists() else None
        if not report or report.get("analysis_version")!=ANALYSIS_VERSION or report.get("context_signature")!=context_signature(self._geometry_context(directory,revision)):
            return None,[{"id":"geometry_analysis_missing","category":"analysis","severity":"high",
                          "message":"Run analyze_geometry for this exact revision and current face requirements, and show the highlighted SVG before slicing or export."}]
        unresolved=[{key:issue[key] for key in ("id","category","severity","location","measurement")}
                    for issue in report["issues"] if issue["severity"]=="high" and issue["status"]=="open"]
        if report.get("analysis_status")!="complete":
            unresolved.append({"id":"geometry_analysis_incomplete","category":"analysis","severity":"high",
                               "message":"Geometry analysis has unknown or partial coverage. Review its limitations."})
        return report,unresolved

    def inspect_slice(self, project_id, revision=None, job_id=None):
        from .gcode import inspect_sliced_project

        directory, _, revision, _ = self._load(project_id, revision)
        path = directory / f"{revision}.3mf"
        if job_id:
            job = self.get_job(job_id)
            if job["project_id"] != project_id or job["revision"] != revision or job["status"] != "succeeded":
                raise ValueError("Slice job must have succeeded for this exact project revision")
            path = self.workspace / "jobs" / job_id / "sliced.3mf"
        geometry,_=self._geometry_status(directory,revision)
        report=dict(inspect_sliced_project(path,geometry), project_id=project_id, revision=revision)
        # Keep the worker's original inspection snapshot when rechecking a job with current geometry/context.
        report_path=directory/f"{revision}-slice-inspection{('-'+job_id) if job_id else ''}.json"
        atomic_json(report_path,report)
        return inspection_summary(report,report_path)

    def verify_seams(self, project_id, revision, job_id, plate_index, regions):
        from .gcode import inspect_sliced_project
        from .seams import seam_regions

        boxes = seam_regions(regions)
        if type(plate_index) is not int or plate_index < 1:
            raise ValueError("Select a positive 1-based plate index")
        _, _, revision, _ = self._load(project_id, revision)
        job = self.get_job(job_id)
        if job["project_id"] != project_id or job["revision"] != revision or job["status"] != "succeeded":
            raise ValueError("Slice job must have succeeded for this exact project revision")
        requested_plate = job.get("plate_index")
        job_dir = self.workspace / "jobs" / identifier(job_id)
        if requested_plate is None:
            requested_plate = json.loads((job_dir / "request.json").read_text())["plate_index"]
        if requested_plate not in (0, plate_index):
            raise ValueError("The selected plate was not requested in this slice job")
        report = inspect_sliced_project(job_dir / "sliced.3mf", seam_boxes=boxes, plate_index=plate_index)
        match = next((p["seam_check"] for p in report["plates"] if "seam_check" in p), None)
        if match is None:
            match = {"status": "unknown", "reasons": ["No G-code for the selected plate."]}
        return dict(match, project_id=project_id, revision=revision, job_id=job_id,
                    plate_index=plate_index, regions=regions,
                    archived_seam_position=report["archive_settings"].get("seam_position"))

    def magnet_pause(self, project_id, revision, job_id, plate_index, closing_z_mm,
                     stage=False, confirmed_fit=False):
        from .gcode import inspect_sliced_project
        from .magnets import add_pause, closing_layer

        if type(plate_index) is not int or plate_index < 1:
            raise ValueError("Select a positive 1-based plate index")
        z = closing_layer(closing_z_mm)
        directory, _, revision, _ = self._load(project_id, revision)
        job = self.get_job(job_id)
        if job["project_id"] != project_id or job["revision"] != revision or job["status"] != "succeeded":
            raise ValueError("Slice job must have succeeded for this exact project revision")
        job_dir = self.workspace / "jobs" / identifier(job_id)
        requested = json.loads((job_dir / "request.json").read_text())["plate_index"]
        if requested not in (0, plate_index):
            raise ValueError("The selected plate was not requested in this slice job")
        result = inspect_sliced_project(job_dir / "sliced.3mf", plate_index=plate_index, pause_z=z)
        observation = next((p["magnet_pause"] for p in result["plates"]),
                           {"status": "unknown", "reason": "No G-code for that plate"})
        report = dict(observation, project_id=project_id, revision=revision, job_id=job_id,
                      plate_index=plate_index, closing_z_mm=z)
        if stage is False:
            return report
        if stage is not True or confirmed_fit is not True:
            raise ValueError("Confirm the roof layer in Preview and physical magnet clearance before staging")
        if observation["status"] != "absent":
            raise ValueError("Stage requires a single labeled closing layer with model extrusion and no existing pause")
        self.runtime.require()
        with locked(directory / "project.lock"):
            directory, state, _, project = self._load(project_id, revision)
            if revision != state["head"]:
                raise ValueError("Stale revision")
            colours = project.settings.get("filament_colour")
            if len(project.describe()["plates"]) != 1 or plate_index != 1 or not isinstance(colours, list) or len(colours) != 1:
                raise ValueError("Staging is limited to single-filament, single-plate projects")
            add_pause(project, plate_index, z)
            change = {"action": "magnet_pause", "plate_index": plate_index,
                      "closing_z_mm": z, "baseline_job_id": job_id}
            return dict(self._commit(directory, state, revision, project, [change]),
                        pause_status="staged_pending_reslice", baseline=report)

    def diagnose_warning(self, project_id, revision=None, warning_text="", job_id=None, target=None, studio_version=None):
        from .diagnostics import classify, collect_native, native_summary, warning_guide

        if not isinstance(warning_text, str) or len(warning_text) > 4000:
            raise ValueError("warning_text must be text, at most 4000 characters")
        if studio_version is not None and (not isinstance(studio_version, str) or len(studio_version) > 64):
            raise ValueError("studio_version must be text, at most 64 characters")
        target = {} if target is None else target
        if not isinstance(target, dict) or set(target) - {"object_id", "plate_index"}:
            raise ValueError("target supports only object_id and plate_index")
        directory, _, revision, project = self._load(project_id, revision)
        if "object_id" in target:
            project.target("object", target)
        if "plate_index" in target:
            if isinstance(target["plate_index"], bool):
                raise ValueError("plate_index must be an existing 1-based index")
            project.target("plate", target)
        guide = warning_guide()
        native = {"status": "not_run", "messages": []}
        job_evidence, effective = None, {}
        if job_id:
            job = self.get_job(job_id)
            if job.get("project_id") != project_id or job.get("revision") != revision:
                raise ValueError("Slice job must belong to this exact project revision")
            job_dir = self.workspace / "jobs" / identifier(job_id)
            request = json.loads((job_dir / "request.json").read_text())
            if request.get("kind") == "comparison":
                raise ValueError("Use the individual slice job_id, not a comparison job")
            native = collect_native(job_dir)
            atomic_json(job_dir / "diagnostics.json", native)
            environment = request.get("environment", {})
            job_evidence = {"job_id": job_id, "status": job["status"],
                            "studio_version": environment.get("version"), "binary_sha256": environment.get("binary_sha256"),
                            "result_path": str(job_dir / "result.json"), "log_path": str(job_dir / "studio.log")}
            if (job_dir / "effective-settings.json").is_file():
                effective = json.loads((job_dir / "effective-settings.json").read_text())
            if job["status"] in {"queued", "running"}:
                native["status"] = "incomplete"
        if not warning_text.strip() and not job_id:
            raise ValueError("Provide warning_text from Studio or a slice job_id")
        reported_ids = classify(warning_text)
        rule_ids = set(reported_ids) | {key for message in native["messages"] for key in message["rule_ids"]}
        keys = sorted({key for rule_id in rule_ids for key in guide["rules"][rule_id]["settings"]})
        settings = project.get_settings(self.catalog)
        values = {"project": {key: settings[key] for key in keys if key in settings}, "objects": []}
        objects = children(project.config, "object")
        names = re.findall(r"It seems object (.+?) has (?:floating regions|floating cantilever|large overhangs)\.", warning_text, re.I)
        names += re.findall(r'Model "([^"]+)"|Object: ([^\n]+)', warning_text)
        names = {name if isinstance(name, str) else next(n for n in name if n) for name in names}
        selected = [obj for obj in objects if (obj.get("id") == str(target["object_id"]) if "object_id" in target
                    else not names or metadata(obj).get("name") in names)]
        for obj in selected[:8]:
            object_target = {"object_id": obj.get("id")}
            scoped = project.get_settings(self.catalog, "object", object_target)
            values["objects"].append({**object_target, "name": metadata(obj).get("name"),
                                      "values": {key: scoped[key] for key in keys if key in scoped},
                                      "enforcer_volumes": sum(part.get("subtype") == "support_enforcer" for part in children(obj, "part")),
                                      "local_overrides": [{"volume_id": part.get("id"), "values": {
                                          key: self.catalog.decode(key, value) for key, value in metadata(part).items() if key in keys}}
                                          for part in children(obj, "part") if set(metadata(part)) & set(keys)][:8]})
        values["matching_object_count"] = len(selected)
        painted, enforced, split = 0, 0, 0
        for mesh in project.meshes():
            for face in children(children(mesh["mesh"], "triangles")[0], "triangle"):
                code = face.get("paint_supports")
                painted += bool(code and code != "0")
                enforced += code == "4"
                split += bool(code and code not in {"0", "4", "8"})
        values["support_paint"] = {"painted_faces": painted, "unsplit_enforced_faces": enforced,
                                   "split_encoding_faces": split, "scope": "Whole project, repeated instances counted; split encodings are not decoded."}
        if "plate_index" in target:
            scoped = project.get_settings(self.catalog, "plate", target)
            values["plate"] = {key: scoped[key] for key in keys if key in scoped}
        values["studio_exported_project_values"] = {key: self.catalog.decode(key, effective[key]) for key in keys if key in effective}
        values["coverage"] = "Saved project/object values and local overrides; Studio exports are project-level, not a per-region effective configuration."
        differences = project.settings.get("different_settings_to_system")
        values["preset_difference_metadata"] = {
            "present": differences is not None,
            "group_count": len(differences) if isinstance(differences, list) else None,
            "nonempty_group_count": sum(bool(value) for value in differences) if isinstance(differences, list) else None,
            "interpretation": "GUI preset loading uses this metadata. Empty or missing entries alone do not prove a reload error. If GUI values disagree, save and reopen the GUI file and compare the relevant settings.",
            "source": f'https://github.com/bambulab/BambuStudio/blob/{guide["source_revision"]}/src/libslic3r/PresetBundle.cpp#L3760-L3999'}
        geometry, unresolved = self._geometry_status(directory, revision)
        categories = {category for key in rule_ids for category in guide["rules"][key]["categories"]}
        related = [issue for issue in (geometry or {}).get("issues", []) if issue["category"] in categories]
        observed = [message for message in native["messages"] if set(message["rule_ids"]) & set(reported_ids)
                    and ("plate_index" not in target or message["plate_index"] == target["plate_index"])]
        # Matching text is evidence of the warning class, not a native object/feature identity.
        reproduction = "warning_class_observed" if observed else "not_observed" if job_id else "not_run"
        if not reported_ids:
            reproduction = "unknown_message" if warning_text.strip() else "no_reported_message"
        if native["status"] == "incomplete":
            reproduction = "incomplete"
        questions = []
        if not warning_text.strip():
            questions.append("Paste the exact GUI warning text to compare it with the native job messages.")
        if "object_id" not in target:
            questions.append("Confirm the affected object from inspect_project; message names may be duplicated or unavailable.")
        if "plate_index" not in target:
            questions.append("Confirm the affected 1-based plate index.")
        if not studio_version:
            questions.append("Confirm the GUI Studio version if this warning came from the desktop app.")
        if job_id is None:
            questions.append("Save GUI edits to a new 3MF, open that file in MCP, then analyze and slice the exact revision to reproduce the warning.")
        native_view = native_summary(native, self.workspace / "jobs" / job_id / "diagnostics.json") if job_id else native
        native_view.pop("rules", None)
        result = {"project_id": project_id, "revision": revision, "target": target,
                  "reported_warning": {"text": warning_text, "rule_ids": reported_ids, "evidence": "user_reported"},
                  "recognition": "Heuristic matching of known English message templates or exact short phrases.",
                  "rule_version": guide["studio_version"], "source_revision": guide["source_revision"],
                  "gui_version": studio_version, "gui_version_matches_rules": None if studio_version is None else studio_version == guide["studio_version"],
                  "job": job_evidence, "reproduction": reproduction,
                  "reproduction_scope": "Warning class on the exact saved revision and selected plate when supplied; object identity, location and unsaved GUI state are not confirmed.",
                  "native_diagnostics": native_view,
                  "rules": {key: value for key, value in guide["rules"].items() if key in rule_ids},
                  "settings_evidence": values, "missing_inputs": questions,
                  "setting_options": {key: {"label": self.catalog.options[key].get("label", key), "scopes": self.catalog.options[key]["scopes"]} for key in keys},
                  "geometry": {"status": (geometry or {}).get("analysis_status", "not_run_or_stale"),
                               "related_issue_count": len(related), "related_issues": [{key: issue[key] for key in ("id", "category", "location")} for issue in related[:12]],
                               "link_evidence": "Related categories only; these are not confirmed native warning locations.",
                               "report_path": str(directory / f"{revision}-geometry-report.json") if geometry else None,
                               "previews": (geometry or {}).get("previews", [])[:4], "unresolved_issue_count": len(unresolved)},
                  "next_tools": ["analyze_geometry", "get_settings", "start_slice", "get_job", "inspect_slice"],
                  "limitations": guide["limitations"]}
        if warning_text.strip() and not reported_ids:
            result["unknown_message_action"] = "Keep this message unknown. Inspect native artifacts and saved settings first. Only if still unexplained, consult the matching Studio version/source revision; do not assume upstream master matches."
        report_path = directory / f"{revision}-warning-diagnosis.json"
        atomic_json(report_path, result)
        return dict(result, report_path=str(report_path))

    def restore_revision(self, project_id, revision, restore):
        self.runtime.require()
        directory = self._directory(project_id)
        with locked(directory / "project.lock"):
            _, state, _, _ = self._load(project_id, revision)
            _, _, _, previous = self._load(project_id, restore)
            return self._commit(directory, state, revision, previous, [{"restored_from": restore}])

    def apply_settings(self, project_id, revision, changes, scope="project", target=None):
        self.runtime.require()
        directory = self._directory(project_id)
        with locked(directory / "project.lock"):
            directory, state, _, project = self._load(project_id, revision)
            if revision != state["head"]:
                raise ValueError("Stale revision")
            if not changes:
                raise ValueError("Provide at least one setting change")
            diff = project.apply(self.catalog, changes, scope, target)
            return self._commit(directory, state, revision, project, diff)

    def apply_preset(self, project_id, revision, target, kind, name, keys, filament_index=None,
                     dry_run=True, expected_preset_revision=None):
        if not isinstance(dry_run, bool) or not isinstance(keys, list) or not keys or len(keys)>50 or not all(isinstance(key,str) for key in keys) or len(set(keys))!=len(keys):
            raise ValueError("Select 1..50 distinct setting keys and a boolean dry_run")
        directory = self._directory(project_id)

        def prepare():
            _, state, _, project = self._load(project_id, revision)
            if revision != state["head"]:
                raise ValueError("Stale project revision")
            source = self.presets.run(target, "read", kind=kind, name=name, keys=keys)
            if expected_preset_revision is not None and expected_preset_revision != source["resolution_revision"]:
                raise ValueError("Stale preset ancestry; read the preset again")
            printer = project.settings.get("printer_settings_id")
            printers = source["compatible_printers"]
            if not isinstance(printer,str) or not isinstance(printers,list) or not printers or printer not in printers:
                raise ValueError("Saved printer/nozzle profile is missing or not explicitly compatible with this preset")
            if source["compatibility_conditions_present"]:
                raise ValueError("Conditional compatibility expressions require manual verification; automatic application is unavailable")
            processes = source["compatible_prints"]
            if not isinstance(processes,list) or (processes and project.settings.get("print_settings_id") not in processes):
                raise ValueError("Saved process profile is not explicitly compatible with this preset")
            changes = {}
            for key in keys:
                editable_setting(key, source["settings"], self.catalog)
                value = self.catalog.decode(key, source["settings"][key])
                if kind == "filament":
                    assignments = project.settings.get("filament_settings_id") or project.settings.get("filament_type")
                    current = self.catalog.decode(key, project.settings.get(key))
                    if (not isinstance(assignments,list) or not isinstance(filament_index,int) or isinstance(filament_index,bool)
                            or not 0<=filament_index<len(assignments) or not isinstance(value,list) or len(value)!=1
                            or not isinstance(current,list) or len(current)!=len(assignments)):
                        raise ValueError(f"{key}: ambiguous filament/extruder vector mapping; select an existing filament slot")
                    combined = list(current)
                    combined[filament_index] = value[0]
                    value = combined
                changes[key] = value
            for key in ("layer_height", "initial_layer_print_height"):
                if key not in changes:
                    continue
                lower = self.catalog.decode("min_layer_height", project.settings.get("min_layer_height")) or []
                upper = self.catalog.decode("max_layer_height", project.settings.get("max_layer_height")) or []
                if (any(v and v>0 and changes[key]<v for v in lower) or any(v and v>0 and changes[key]>v for v in upper)):
                    raise ValueError("Preset layer height is outside the saved nozzle-profile limits")
            diff = project.apply(self.catalog, changes)
            provenance = {"target":target,"kind":kind,"name":name,"resolution_revision":source["resolution_revision"]}
            return state,project,diff,provenance

        if dry_run:
            _,_,diff,source = prepare()
            return {"project_id":project_id,"revision":revision,"dry_run":True,"changes":diff,"preset_source":source}
        self.runtime.require()
        with locked(directory/"project.lock"):
            state,project,diff,source = prepare()
            return dict(self._commit(directory,state,revision,project,[*diff,{"preset_source":source}]),dry_run=False,preset_source=source)

    def analyze_geometry(self, project_id, revision=None, overhang_angle=45.0):
        directory, _, revision, project = self._load(project_id, revision)
        report = analyze(project, overhang_angle, context=self._geometry_context(directory,revision))
        previews = report.pop("previews")
        for i, preview in enumerate(previews):
            path = directory / f"{revision}-view-{i}.svg"
            path.write_text(preview.pop("svg"))
            preview["path"] = str(path)
        report.update(revision=revision, previews=previews)
        for issue in report["issues"]:
            issue["highlight_svg"]=[f'{p["path"]}#{issue["id"]}' for p in previews if p.get("projection")]
        report_path = directory / f"{revision}-geometry-report.json"
        atomic_json(report_path, report)
        return geometry_summary(report,report_path)

    def edit_regions(self, project_id, revision, edits):
        self.runtime.require()
        directory = self._directory(project_id)
        with locked(directory / "project.lock"):
            directory, state, _, project = self._load(project_id, revision)
            if revision != state["head"]:
                raise ValueError("Stale revision")
            if not edits:
                raise ValueError("Provide at least one spatial edit")
            for edit in edits:
                action = edit["action"]
                if action == "rotate":
                    project.rotate(edit["instance"], edit["degrees_xyz"])
                elif action == "paint":
                    indices = edit.get("face_indices")
                    if indices is None:
                        import numpy as np
                        mesh = next(m for m in project.meshes() if m["resource_id"] == edit["resource_id"] and m["instance"] == edit.get("instance", 0))
                        centers = mesh["vertices"][mesh["faces"]].mean(axis=1)
                        bounds = np.asarray(edit["bounds_mm"], dtype=float)
                        if bounds.shape != (2, 3) or not np.isfinite(bounds).all() or (bounds[0] > bounds[1]).any():
                            raise ValueError("Selection bounds require [minimum_xyz, maximum_xyz] in world millimetres")
                        indices = np.flatnonzero(((centers >= bounds[0]) & (centers <= bounds[1])).all(axis=1)).tolist()
                    if edit["kind"] == "seam" and not indices:
                        raise ValueError("No seam facets selected; confirm the mesh, coordinates, or explicit face indices")
                    project.paint(edit["resource_id"], indices, edit["state"], edit["kind"])
                elif action == "layer_heights":
                    settings = {k: v["value"] for k, v in project.get_settings(self.catalog).items()}
                    project.set_layer_heights(edit["object_id"], edit["profile"], min(settings["min_layer_height"]), max(settings["max_layer_height"]))
                elif action == "height_range":
                    project.apply(self.catalog, edit["changes"], "height_range", edit["target"])
                elif action == "modifier_box":
                    project.modifier_box(self.catalog, edit["object_id"], edit["bounds_mm"], edit["changes"])
                elif action == "remove_modifier":
                    project.remove_modifier(edit["object_id"], edit["volume_id"])
                else:
                    raise ValueError(f"Unknown spatial action: {action}")
            return self._commit(directory, state, revision, project, edits)

    def start_slice(self, project_id, revision=None, plate_index=0, timeout_seconds=1800):
        environment = self.runtime.require()
        directory, _, revision, _ = self._load(project_id, revision)
        if isinstance(plate_index, bool) or not isinstance(plate_index, int) or plate_index < 0:
            raise ValueError("plate_index must be 0 for all plates or a positive Studio plate index")
        if not 1 <= timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be 1..86400")
        job_id = uuid.uuid4().hex
        job = self.workspace / "jobs" / job_id
        job.mkdir(parents=True)
        shutil.copyfile(directory / f"{revision}.3mf", job / "input.3mf")
        atomic_json(job / "request.json", {"executable": str(self.runtime.executable), "project_id": project_id,
                                           "revision": revision, "plate_index": plate_index, "timeout_seconds": timeout_seconds,
                                           "environment": environment})
        atomic_json(job / "state.json", {"job_id": job_id, "project_id": project_id, "revision": revision, "status": "queued"})
        geometry,unresolved=self._geometry_status(directory,revision)
        if geometry:
            atomic_json(job/"geometry.json",geometry)
        state=json.loads((job/"state.json").read_text())
        state["unresolved_geometry_issues"]=unresolved
        atomic_json(job/"state.json",state)
        with (job / "worker.log").open("w") as log:
            process = subprocess.Popen([sys.executable, "-m", "bambustudio_mcp.worker", str(job)],
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
        atomic_json(job / "process.json", {"pid": process.pid, "start_ticks": self._process_ticks(process.pid)})
        return self.get_job(job_id)

    @staticmethod
    def _process_ticks(pid):
        try:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            return None if fields[0] == "Z" else fields[19]
        except (OSError, IndexError):
            return None

    def get_job(self, job_id):
        job = self.workspace / "jobs" / identifier(job_id)
        if not (job / "state.json").is_file():
            raise ValueError("Unknown job_id")
        state = json.loads((job / "state.json").read_text())
        if state["status"] in {"queued", "running"} and (job / "process.json").exists():
            process = json.loads((job / "process.json").read_text())
            current = self._process_ticks(process["pid"])
            if current is None or current != process["start_ticks"]:
                state = json.loads((job / "state.json").read_text())
                if state["status"] in {"queued", "running"}:
                    state.update(status="cancelled" if (job / "cancelled").exists() else "interrupted",
                                 error="Worker no longer exists; start a new slice if needed")
                    atomic_json(job / "state.json", state)
        state["directory"] = str(job)
        if "inspection" in state:
            state["inspection"]=inspection_summary(state["inspection"],job/"inspection.json")
        if (job / "studio.log").exists():
            with (job / "studio.log").open("rb") as log:
                log.seek(max(0, (job / "studio.log").stat().st_size - 4000))
                state["log_tail"] = log.read().decode(errors="replace")
        return state

    def cancel_job(self, job_id):
        state = self.get_job(job_id)
        job = self.workspace / "jobs" / identifier(job_id)
        if state["status"] not in {"queued", "running"}:
            return state
        (job / "cancelled").touch()
        if state.get("active_job_id"):
            self.cancel_job(state["active_job_id"])
        process = json.loads((job / "process.json").read_text())
        if self._process_ticks(process["pid"]) == process["start_ticks"]:
            try:
                os.killpg(process["pid"], signal.SIGTERM)
            except ProcessLookupError:
                pass
        return self.get_job(job_id)

    async def compare_candidates(self, project_id, revision, candidates, constraints=None):
        if not isinstance(candidates, list) or not 1 <= len(candidates) <= 7:
            raise ValueError("Provide 1..7 alternatives; the baseline is added automatically")
        self.runtime.require()
        self._load(project_id, revision)
        constraints = constraints or {}
        if set(constraints) - {"max_time_seconds", "max_filament_g"}:
            raise ValueError("Only max_time_seconds and max_filament_g are measured constraints")
        from .common import finite_number
        for value in constraints.values():
            if finite_number(value) < 0:
                raise ValueError("Comparison limits must be nonnegative")
        for candidate in candidates:
            if candidate.get("revision") and candidate.get("changes"):
                raise ValueError("Use either a candidate revision or setting changes")
            if candidate.get("edits"):
                raise ValueError("Create spatial revisions with edit_regions first")
            if candidate.get("revision"):
                self._load(project_id, candidate["revision"])
            for key, value in candidate.get("changes", {}).items():
                self.catalog.validate(key, value)
        job_id = uuid.uuid4().hex
        job = self.workspace / "jobs" / job_id
        job.mkdir(parents=True)
        atomic_json(job / "request.json", {"kind": "comparison", "executable": str(self.runtime.executable),
                    "project_id": project_id, "revision": revision, "candidates": candidates, "constraints": constraints})
        atomic_json(job / "state.json", {"job_id": job_id, "project_id": project_id, "revision": revision,
                                          "kind": "comparison", "status": "queued"})
        with (job / "worker.log").open("w") as log:
            process = subprocess.Popen([sys.executable, "-m", "bambustudio_mcp.worker", str(job)],
                                       stdout=log, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
        atomic_json(job / "process.json", {"pid": process.pid, "start_ticks": self._process_ticks(process.pid)})
        return self.get_job(job_id)

    async def _evaluate_candidates(self, project_id, revision, candidates, constraints, comparison_directory):
        directory, _, _, baseline = self._load(project_id, revision)
        results = []
        for candidate in [{"name": "baseline", "changes": {}}] + candidates:
            candidate_revision = revision
            if candidate.get("changes") or candidate.get("edits"):
                temporary = Project(directory / f"{revision}.3mf")
                temporary.apply(self.catalog, candidate.get("changes", {}))
                if candidate.get("edits"):
                    raise ValueError("Create spatial candidate revisions with edit_regions, then pass their revision")
                candidate_revision = uuid.uuid4().hex
                temporary.save(directory / f"{candidate_revision}.3mf")
                atomic_json(directory / f"{candidate_revision}.json", {"revision": candidate_revision, "parent": revision, "changes": candidate.get("changes", {})})
            if candidate.get("revision"):
                _, _, candidate_revision, _ = self._load(project_id, candidate["revision"])
            job = self.start_slice(project_id, candidate_revision)
            state_file = comparison_directory / "state.json"
            state = json.loads(state_file.read_text())
            state.update(status="running", active_job_id=job["job_id"], completed_candidates=results)
            atomic_json(state_file, state)
            while job["status"] in {"queued", "running"}:
                await asyncio.sleep(0.2)
                if (comparison_directory / "cancelled").exists():
                    self.cancel_job(job["job_id"])
                    raise InterruptedError("Comparison cancelled")
                job = self.get_job(job["job_id"])
            plates = job.get("result", {}).get("sliced_plates", [])
            duration = sum(p.get("total_predication", 0) for p in plates) if plates else None
            grams = sum(f.get("total_used_g", 0) for p in plates for f in p.get("filaments", [])) if plates else None
            meets = duration is not None and grams is not None and job["status"] == "succeeded"
            for key, actual in [("max_time_seconds", duration), ("max_filament_g", grams)]:
                if key in (constraints or {}) and (actual is None or actual > constraints[key]):
                    meets = False
            results.append({"name": candidate.get("name", candidate_revision), "revision": candidate_revision,
                            "job_id": job["job_id"], "status": job["status"], "estimated_time_seconds": duration,
                            "estimated_filament_g": grams, "meets_measured_constraints": meets,
                            "strength": "unverified", "surface_finish": "unverified", "plates": plates,
                            "inspection_status": job.get("inspection", {}).get("status", "not_inspected")})
        baseline_time = results[0]["estimated_time_seconds"]
        for candidate in results:
            duration = candidate["estimated_time_seconds"]
            difference = duration - baseline_time if duration is not None and baseline_time is not None else None
            candidate["time_difference_seconds"] = difference
            candidate["time_difference_inconclusive"] = difference is None or abs(difference) <= max(1.0, (baseline_time or 0) * .01)
        return {"baseline_revision": revision, "candidates": results,
                "selection": "Client selects using requirements and these measured estimates; no strength score is computed."}

    def export_project(self, project_id, revision, destination, job_id=None):
        directory, _, revision, _ = self._load(project_id, revision)
        source = directory / f"{revision}.3mf"
        if job_id:
            job = self.get_job(job_id)
            if job["status"] != "succeeded" or job["revision"] != revision or job["project_id"] != project_id:
                raise ValueError("Slice job must have succeeded for this exact project revision")
            if job.get("kind") == "comparison":
                raise ValueError("Use the individual slice job_id, not a comparison job")
            source = self.workspace / "jobs" / identifier(job_id) / "sliced.3mf"
            if not source.is_file():
                raise ValueError("Slice job has no sliced project to export")
        destination = Path(destination).expanduser().absolute()
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Open the source first so a failure never leaves an empty file at the destination.
        with source.open("rb") as input_stream:
            with destination.open("xb") as output:
                try:
                    shutil.copyfileobj(input_stream, output)
                except BaseException:
                    output.close()
                    destination.unlink(missing_ok=True)
                    raise
        _,unresolved=self._geometry_status(directory,revision)
        return {"path": str(destination), "revision": revision, "sliced": bool(job_id), "unresolved_geometry_issues":unresolved}

    def open_in_studio(self, project_id, revision=None):
        self.runtime.require()
        directory, _, revision, _ = self._load(project_id, revision)
        log_path = directory / "gui-launch.log"
        with log_path.open("a") as log:
            subprocess.Popen([str(self.runtime.executable), str(directory / f"{revision}.3mf")],
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        return {"revision": revision, "launched": True, "state_sync": "none; opening a saved revision does not synchronize unsaved GUI state"}
