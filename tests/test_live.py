"""Run with BAMBUSTUDIO_EXECUTABLE and BAMBUSTUDIO_PROFILES configured."""
import json
import os
import time
from pathlib import Path

import numpy as np
import pytest

from bambustudio_mcp.project import Project, children, metadata
from bambustudio_mcp.runtime import Runtime
from bambustudio_mcp.service import Service

pytestmark = pytest.mark.skipif(not os.environ.get("BAMBUSTUDIO_TEST_MODEL"), reason="Live Studio/model paths not configured")


def test_real_studio_warning_diagnosis(tmp_path):
    import trimesh
    from bambustudio_mcp.server import compact_result

    base = trimesh.creation.box(extents=[6, 6, 10])
    base.apply_translation([0, 0, 5])
    island = trimesh.creation.box(extents=[4, 4, 2])
    island.apply_translation([12, 0, 6])
    source = tmp_path / "floating-control.stl"
    trimesh.util.concatenate([base, island]).export(source)
    service = Service(tmp_path / "native-warning", Runtime())
    opened = service.open_project(str(source), "Bambu Lab P1S 0.4 nozzle", "0.20mm Standard @BBL X1C",
                                  ["Bambu PLA Basic @BBL P1S 0.4 nozzle"])
    pid, revision = opened["project_id"], opened["revision"]
    edited = service.apply_settings(pid, revision, {"enable_support": False})
    revision = edited["revision"]
    service.analyze_geometry(pid, revision)
    job = wait(service, service.start_slice(pid, revision))
    assert any("floating_regions" in message["rule_ids"] for message in job["native_diagnostics"]["messages"]), job["native_diagnostics"]
    diagnosis = service.diagnose_warning(pid, revision, "floating regions", job["job_id"], {"plate_index": 1}, "02.08.04.57")
    assert diagnosis["reproduction"] == "warning_class_observed"
    assert diagnosis["geometry"]["related_issue_count"] > 0
    assert len(compact_result(diagnosis).model_dump_json(by_alias=True).encode()) < 60_000
    assert service.inspect_slice(pid, revision, job["job_id"])["plates"]
    supported = service.apply_settings(pid, revision, {"enable_support": True})
    supported_job = wait(service, service.start_slice(pid, supported["revision"]))
    diagnosis = service.diagnose_warning(pid, supported["revision"], "floating regions", supported_job["job_id"])
    assert diagnosis["reproduction"] == "not_observed"


def wait(service, job):
    end = time.monotonic() + 180
    while job["status"] in {"queued", "running"} and time.monotonic() < end:
        time.sleep(.1)
        job = service.get_job(job["job_id"])
    assert job["status"] == "succeeded", job
    return job


def test_real_studio_roundtrip(tmp_path):
    service = Service(tmp_path / "live", Runtime())
    opened = service.open_project(os.environ["BAMBUSTUDIO_TEST_MODEL"], "Bambu Lab P1S 0.4 nozzle",
                                  "0.20mm Standard @BBL X1C", ["Bambu PLA Basic @BBL P1S 0.4 nozzle"])
    pid, revision = opened["project_id"], opened["revision"]
    baseline = wait(service, service.start_slice(pid, revision))
    inspection = service.inspect_slice(pid, revision, baseline["job_id"])
    first = inspection["plates"][0]["first_object_extrusion"]
    archive = Project(Path(baseline["directory"]) / "sliced.3mf")
    assert first["target_temperature_c"] == float(archive.settings["nozzle_temperature_initial_layer"][0])
    assert first["target_temperature_c"] > 205
    assert first["status"] in {"matched", "unknown"}
    obj = opened["project"]["objects"][0]
    mesh = opened["project"]["meshes"][0]
    edited = service.apply_settings(pid, revision, {"wall_loops": 4, "sparse_infill_density": 12})
    edited = service.edit_regions(pid, edited["revision"], [
        {"action": "paint", "resource_id": mesh["resource_id"], "face_indices": [0], "kind": "support", "state": "enforce"},
        {"action": "paint", "resource_id": mesh["resource_id"], "face_indices": [1], "kind": "seam", "state": "block"},
        {"action": "modifier_box", "object_id": obj["id"], "bounds_mm": [[-5, -5, 0], [5, 5, 10]], "changes": {"wall_loops": 5}},
        {"action": "height_range", "target": {"object_id": obj["id"], "min_z": 0, "max_z": 5}, "changes": {"sparse_infill_density": 40}},
        {"action": "layer_heights", "object_id": obj["id"], "profile": [[0, 0.2], [10, 0.12], [30, 0.2]]}
    ])
    sliced = wait(service, service.start_slice(pid, edited["revision"]))
    output = Project(Path(sliced["directory"]) / "sliced.3mf")
    assert output.settings["wall_loops"] == "4"
    assert float(output.settings["sparse_infill_density"].rstrip("%")) == 12
    parts = output.describe()["objects"][0]["volumes"]
    modifier = next(p for p in parts if p["subtype"] == "modifier_part")
    assert modifier["metadata"]["wall_loops"] == "5"
    triangles = children(children(output.meshes()[0]["mesh"], "triangles")[0], "triangle")
    assert triangles[0].get("paint_supports") == "4"
    assert triangles[1].get("paint_seam") == "8"
    assert output.height_lines and children(output.ranges, "object")
    np.testing.assert_allclose(output.describe()["meshes"][0]["bounds_mm"], mesh["bounds_mm"], atol=1e-4)
    assert baseline["result"]["sliced_plates"][0]["total_predication"] > 0
    assert sliced["result"]["sliced_plates"][0]["filaments"][0]["total_used_g"] > 0
    report = service.analyze_geometry(pid, edited["revision"])
    assert report["meshes"][0]["sampled_thickness_count"] > 0
    direct = tmp_path / "direct"
    original = service._directory(pid) / f"{revision}.3mf"
    service.runtime.run(["--slice", "0", "--export-3mf", "direct.3mf", str(original)], direct)
    reference = json.loads((direct / "result.json").read_text())["sliced_plates"][0]
    # Studio varies generated paths between independent runs. Check estimates and material separately.
    assert reference["total_predication"] == pytest.approx(baseline["result"]["sliced_plates"][0]["total_predication"], rel=.01)
    assert reference["filaments"][0]["total_used_g"] == pytest.approx(baseline["result"]["sliced_plates"][0]["filaments"][0]["total_used_g"], rel=.001)


def test_real_studio_rear_seam_verification(tmp_path):
    import trimesh

    source = tmp_path / "seam-box.stl"
    mesh = trimesh.creation.box(extents=[20, 20, 5])
    mesh.apply_translation([0, 0, 2.5])
    mesh.export(source)
    service = Service(tmp_path / "native-seam", Runtime())
    opened = service.open_project(str(source), "Bambu Lab P1S 0.4 nozzle", "0.20mm Standard @BBL X1C",
                                  ["Bambu PLA Basic @BBL P1S 0.4 nozzle"])
    pid = opened["project_id"]
    revised = service.apply_settings(pid, opened["revision"], {"seam_position": "back"})["revision"]
    job = wait(service, service.start_slice(pid, revised, 1))
    regions = {"protected_front_mm": [[116, 115, 0], [140, 119, 6]],
               "hidden_target_mm": [[136, 134, 0], [139, 137, 6]]}
    report = service.verify_seams(pid, revised, job["job_id"], 1, regions)
    assert report["archived_seam_position"] == "back"
    assert report["status"] == "pass" and report["observed_joins"] == 25, report
    negative = service.verify_seams(pid, revised, job["job_id"], 1,
                                    {"protected_front_mm": regions["hidden_target_mm"],
                                     "hidden_target_mm": regions["protected_front_mm"]})
    assert negative["status"] == "fail" and negative["front_hits"] == 25, negative

    # Paint the normally protected face as a negative control. The actual slice
    # should honor the 3MF paint even though the saved process still says back.
    _, _, _, project = service._load(pid, revised)
    mesh = project.meshes()[0]
    triangles = mesh["vertices"][mesh["faces"]]
    front_y = triangles[:, :, 1].min()
    faces = np.flatnonzero(np.isclose(triangles[:, :, 1], front_y).all(axis=1)).tolist()
    assert len(faces) == 2
    painted = service.edit_regions(pid, revised, [{
        "action": "paint", "kind": "seam", "state": "enforce",
        "resource_id": mesh["resource_id"], "face_indices": faces,
    }])["revision"]
    painted_job = wait(service, service.start_slice(pid, painted, 1))
    paint_check = service.verify_seams(pid, painted, painted_job["job_id"], 1, regions)
    assert paint_check["status"] == "fail" and paint_check["front_hits"] == 25, paint_check


def test_real_studio_native_magnet_pause(tmp_path):
    import trimesh

    # Synthetic slice control only: no actual magnet, pocket or printer.
    source = tmp_path / "pause-box.stl"
    mesh = trimesh.creation.box(extents=[20, 20, 5])
    mesh.apply_translation([0, 0, 2.5])
    mesh.export(source)
    service = Service(tmp_path / "native-pause", Runtime())
    opened = service.open_project(str(source), "Bambu Lab P1S 0.4 nozzle", "0.20mm Standard @BBL X1C",
                                  ["Bambu PLA Basic @BBL P1S 0.4 nozzle"])
    pid, revision = opened["project_id"], opened["revision"]
    job = wait(service, service.start_slice(pid, revision, 1))
    assert service.magnet_pause(pid, revision, job["job_id"], 1, 3.2)["status"] == "absent"
    staged = service.magnet_pause(pid, revision, job["job_id"], 1, 3.2, True, True)
    assert staged["pause_status"] == "staged_pending_reslice"
    new_job = wait(service, service.start_slice(pid, staged["revision"], 1))
    report = service.magnet_pause(pid, staged["revision"], new_job["job_id"], 1, 3.2)
    assert report["status"] == "before_model_extrusion", report
    assert report["pause_count"] == 1
