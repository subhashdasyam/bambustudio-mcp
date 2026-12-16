from io import StringIO

import pytest

from bambustudio_mcp.gcode import _inspect
from bambustudio_mcp.magnets import PAUSES, add_pause


def test_pause_placement_in_gcode():
    start = "G90\nM83\nG1 X10 Y10 Z3.2\n; Z_HEIGHT: 3.2\n; FEATURE: Bridge\n"
    movement = "G1 X15 E0.5\n"
    for middle, end, expected in [
        ("M400 U1\n", "", "before_model_extrusion"),
        ("", "", "absent"),
        ("", "M400 U1\n", "unexpected_pause"),
        ("M622 J1\nM400 U1\nM623\n", "", "unexpected_pause"),
        ("M400 U1\nM400 U1\n", "", "unexpected_pause"),
    ]:
        assert _inspect(StringIO(start+middle+movement+end), {}, pause_z=3.2)["magnet_pause"]["status"] == expected
    assert _inspect(StringIO(start+movement), {}, pause_z=3.3)["magnet_pause"]["status"] == "unknown"


def test_native_pause_refuses_duplicate_height_and_unsupported_command():
    class Project:
        entries = {}
        settings = {"machine_pause_gcode": "M400 U1"}

    p = Project()
    add_pause(p, 1, 3.2)
    assert b'type="1"' in p.entries[PAUSES]
    with pytest.raises(ValueError, match="already has a custom event"):
        add_pause(p, 1, 3.2001)
    p.settings = {"machine_pause_gcode": "M0"}
    with pytest.raises(ValueError, match="exactly M400 U1"):
        add_pause(p, 1, 3.8)
