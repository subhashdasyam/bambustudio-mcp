from io import StringIO
import zipfile

import pytest

from bambustudio_mcp.gcode import _inspect
from bambustudio_mcp.seams import seam_regions

REGIONS = {"protected_front_mm": [[0, 0, 0], [30, 3, 5]],
           "hidden_target_mm": [[8, 18, 0], [12, 22, 5]]}


def loop(y=20, end=None):
    end = y if end is None else end
    return f"""G90
M83
T1000
G1 X10 Y{y} Z0.2
; Z_HEIGHT: 0.2
; FEATURE: Outer wall
G1 X20 E1
G1 Y10 E1
G1 X10 E1
G1 Y{end} E1
G1 E-0.5
"""


def inspect(code, settings=None):
    return _inspect(StringIO(code), settings or {}, seam_boxes=seam_regions(REGIONS))["seam_check"]


def test_rear_join_pass_and_negative_control():
    good = inspect(loop())
    assert (good["status"], good["observed_joins"], good["front_hits"]) == ("pass", 1, 0)
    bad = inspect(loop(2))
    assert (bad["status"], bad["front_hits"], bad["outside_target"]) == ("fail", 1, 1)


def test_open_and_scarf_are_not_clean():
    assert inspect(loop(end=16))["status"] == "unknown"
    assert inspect(loop(), {"seam_slope_type": "external"})["status"] == "unknown"
    assert inspect("G90\n")["status"] == "unknown"


def test_front_contact_at_join_end_is_detected():
    result = inspect(loop(3.05, 2.95))
    assert result["status"] == "fail"
    assert result["front_hits"] == 1


def test_coordinate_mode_after_loop_does_not_hide_unknown_for_next_loop():
    result = inspect(loop() + "G92 X0\n" + loop())
    assert result["status"] == "unknown"
    assert result["observed_joins"] == 1


def test_invalid_regions():
    with pytest.raises(ValueError, match="overlap"):
        seam_regions(dict(REGIONS, hidden_target_mm=REGIONS["protected_front_mm"]))
    with pytest.raises(ValueError, match="finite"):
        seam_regions(dict(REGIONS, hidden_target_mm=[[float("nan"), 0, 0], [1, 1, 1]]))


def test_revision_and_plate_scoping(service, opened, monkeypatch):
    pid, revision = opened["project_id"], opened["revision"]
    job_id = "a" * 32
    job = service.workspace / "jobs" / job_id
    job.mkdir(parents=True)
    with zipfile.ZipFile(job / "sliced.3mf", "w") as archive:
        archive.writestr("Metadata/plate_1.gcode", loop())
        archive.writestr("Metadata/plate_2.gcode", loop(2))
    monkeypatch.setattr(service, "get_job", lambda _: {
        "project_id": pid, "revision": revision, "status": "succeeded", "plate_index": 1})
    assert service.verify_seams(pid, revision, job_id, 1, REGIONS)["status"] == "pass"
    with pytest.raises(ValueError, match="was not requested"):
        service.verify_seams(pid, revision, job_id, 2, REGIONS)
    changed = service.apply_settings(pid, revision, {"wall_loops": 3})
    with pytest.raises(ValueError, match="exact project revision"):
        service.verify_seams(pid, changed["revision"], job_id, 1, REGIONS)
