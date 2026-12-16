"""Stage a native Bambu layer pause without commanding a printer."""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET

from defusedxml.ElementTree import fromstring

PAUSES = "Metadata/custom_gcode_per_layer.xml"
EPS_MM = 0.0005


def closing_layer(value):
    if type(value) not in (int, float) or not 0 < value <= 1000:
        raise ValueError("closing_z_mm must be a positive finite layer height in millimetres")
    return float(value)


def add_pause(project, plate_index, z):
    if project.settings.get("machine_pause_gcode", "").strip() != "M400 U1":
        raise ValueError("This workflow requires the saved Bambu machine profile to emit exactly M400 U1")
    root = fromstring(project.entries.get(PAUSES, b"<custom_gcodes_per_layer/>"))
    if root.tag != "custom_gcodes_per_layer" or any(x.tag != "plate" for x in root):
        raise ValueError("Unrecognized or legacy custom-layer format; review in Studio before scheduling a pause")
    plates = [p for p in root if p.find("plate_info") is not None and p.find("plate_info").get("id") == str(plate_index)]
    if len(plates) > 1:
        raise ValueError("Duplicate custom-layer plate")
    if plates:
        plate = plates[0]
        if any(x.tag not in {"plate_info", "layer", "mode"} for x in plate):
            raise ValueError("Unrecognized custom layer data")
        layers = plate.findall("layer")
        heights = [float(x.attrib["top_z"]) for x in layers]
        if any(not math.isfinite(x) for x in heights):
            raise ValueError("Non-finite custom layer height")
        if any(abs(x-z) <= EPS_MM for x in heights):
            raise ValueError("This layer already has a custom event. Review it in Studio instead of stacking pauses.")
        idx = next((i for i, el in enumerate(plate) if el.tag == "mode" or
                    (el.tag == "layer" and float(el.attrib["top_z"]) > z)), len(plate))
    else:
        plate = ET.SubElement(root, "plate")
        ET.SubElement(plate, "plate_info", id=str(plate_index))
        ET.SubElement(plate, "mode", value="SingleExtruder")
        idx = 1
    pause = ET.Element("layer", top_z=format(z, ".10g"), type="1", extruder="1",
                       color="", extra="Check magnet is fully seated before resuming", gcode="M400 U1")
    plate.insert(idx, pause)
    project.entries[PAUSES] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
