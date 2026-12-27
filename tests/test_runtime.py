import json

import pytest

from bambustudio_mcp.runtime import Runtime


@pytest.fixture
def profiles(tmp_path):
    root = tmp_path / "profiles"

    def write(name, data, vendor="vendor", kind="machine"):
        path = root / vendor / kind / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        return path

    return Runtime(profiles=str(root)), write


def test_profile_merge_precedence(profiles):
    runtime, write = profiles
    write("base", {"type": "machine", "name": "base", "inherited": 1, "value": "base"})
    write("first", {"value": "first", "explicit": "first"})
    write("second", {"value": "second", "explicit": "second"})
    write("printer", {"type": "machine", "name": "printer", "inherits": "base",
                      "include": ["first", "second"], "explicit": "child"})

    result = runtime.resolve_profile("printer", "machine")
    assert result == {"type": "machine", "name": "printer", "inherited": 1,
                      "value": "second", "explicit": "child"}


def test_nested_untyped_templates_and_string_include(profiles):
    runtime, write = profiles
    write("start", {"machine_start_gcode": "M109 S[nozzle_temperature_initial_layer]"})
    write("templates", {"include": "start", "machine_end_gcode": "M104 S0"})
    write("printer", {"type": "machine", "name": "printer", "include": ["templates"]})

    result = runtime.resolve_profile("printer", "machine")
    assert result["machine_start_gcode"] == "M109 S[nozzle_temperature_initial_layer]"
    assert result["machine_end_gcode"] == "M104 S0"
    assert [profile["name"] for profile in runtime.list_profiles()] == ["printer"]


@pytest.mark.parametrize("relation", ["inherits", "include"])
def test_missing_profile_reference(profiles, relation):
    runtime, write = profiles
    write("printer", {"type": "machine", "name": "printer", relation: "missing"})
    with pytest.raises(ValueError, match="Missing or ambiguous"):
        runtime.resolve_profile("printer", "machine")


@pytest.mark.parametrize("relations", [("inherits", "inherits"), ("include", "include"),
                                       ("inherits", "include")])
def test_profile_dependency_cycles(profiles, relations):
    runtime, write = profiles
    write("first", {"type": "machine", "name": "first", relations[0]: "second"})
    write("second", {"type": "machine", "name": "second", relations[1]: "first"})
    with pytest.raises(ValueError, match="cycle"):
        runtime.resolve_profile("first", "machine")


def test_ambiguous_profile_and_explicit_path(profiles):
    runtime, write = profiles
    first = write("printer", {"type": "machine", "name": "printer"})
    write("printer", {"type": "machine", "name": "printer"}, vendor="other")
    with pytest.raises(ValueError, match="missing or ambiguous"):
        runtime.resolve_profile("printer", "machine")
    assert runtime.resolve_profile(str(first), "machine")["name"] == "printer"


def test_ambiguous_includes_and_local_preference(profiles):
    runtime, write = profiles
    write("template", {"machine_start_gcode": "first"}, vendor="first")
    write("template", {"machine_start_gcode": "second"}, vendor="second")
    write("printer", {"type": "machine", "name": "printer", "include": "template"})
    with pytest.raises(ValueError, match="Missing or ambiguous included"):
        runtime.resolve_profile("printer", "machine")
    write("template", {"machine_start_gcode": "local"})
    assert runtime.resolve_profile("printer", "machine")["machine_start_gcode"] == "local"


def test_profile_and_template_kind_checks(profiles):
    runtime, write = profiles
    template = write("template", {"machine_start_gcode": "start"})
    filament = write("filament", {"type": "filament", "name": "filament"})
    for path in (template, filament):
        with pytest.raises(ValueError, match="Expected a machine profile"):
            runtime.resolve_profile(str(path), "machine")
    write("printer", {"type": "machine", "name": "printer", "include": "filament"})
    with pytest.raises(ValueError, match="Expected a machine profile"):
        runtime.resolve_profile("printer", "machine")


@pytest.mark.parametrize("include", [True, {}, [False], [""]])
def test_invalid_include_reference(profiles, include):
    runtime, write = profiles
    write("printer", {"type": "machine", "name": "printer", "include": include})
    with pytest.raises(ValueError, match="include"):
        runtime.resolve_profile("printer", "machine")


def test_filament_template_inheritance(profiles):
    runtime, write = profiles
    write("base", {"type": "filament", "name": "base", "nozzle_temperature": ["250"]}, kind="filament")
    write("common", {"fan_max_speed": ["40"]}, kind="filament")
    write("template", {"inherits": "common", "filament_flow_ratio": ["0.95"]}, kind="filament")
    write("petg", {"type": "filament", "name": "petg", "inherits": "base",
                   "include": ["template"]}, kind="filament")
    result = runtime.resolve_profile("petg", "filament")
    assert result["nozzle_temperature"] == ["250"]
    assert result["fan_max_speed"] == ["40"]
    assert result["filament_flow_ratio"] == ["0.95"]


def test_new_catalog_runtime_contract(fake_runtime):
    from bambustudio_mcp.catalog import Catalog
    catalog = Catalog()
    assert catalog.data["studio_version"] == "02.09.02.65"
    assert catalog.data["source_revision"] == "7aff212e8ab491fb29065973e65de5e5fe0918b8"
    assert fake_runtime.environment()["compatible"]
    catalog.validate("curr_bed_type", "3D Effect Plate")
    with pytest.raises(ValueError, match="exceeds"):
        catalog.validate("line_width", 11)
    with pytest.raises(ValueError, match="below"):
        catalog.validate("nozzle_temperature", [164])
    fake_runtime.executable.write_text("#!/bin/sh\necho BambuStudio-02.08.04.57:\n")
    assert fake_runtime.environment()["compatible"] is False
    with pytest.raises(ValueError, match="not compatible"):
        fake_runtime.require()


def test_new_catalog_default_inventory_is_decodable_and_validatable():
    from bambustudio_mcp.catalog import Catalog
    catalog = Catalog()
    assert len(catalog.options) == 653
    assert catalog.data["coverage"]["missing_defaults"] == []
    assert catalog.data["coverage"]["unresolved_metadata"] == []
    for key, definition in catalog.options.items():
        if "default" not in definition:
            assert key == "extruder"
            continue
        decoded = catalog.decode(key, definition["default"])
        if "project" in definition["scopes"] and not definition.get("readonly"):
            catalog.validate(key, decoded)


def test_explicit_nozzle_layout_validation():
    from bambustudio_mcp.catalog import Catalog
    catalog = Catalog()
    layout = {"extruder_nozzle_count": [1, 1],
              "extruder_nozzle_volume_type": ["Standard", "Standard"],
              "extruder_nozzle_diameter": [.4, .4],
              "extruder_nozzle_slot": [0, 1],
              "extruder_max_nozzle_count": [1, 1]}
    catalog.validate_combination(layout, layout)
    for key, bad in [("extruder_nozzle_count", [0, 0]),
                     ("extruder_nozzle_volume_type", ["Standard"]),
                     ("extruder_nozzle_diameter", [.4]),
                     ("extruder_nozzle_slot", [0, 0])]:
        with pytest.raises(ValueError, match="[Nn]ozzle"):
            catalog.validate_combination(dict(layout, **{key: bad}), [key])
    # Reading or editing a legacy project does not imply a nozzle declaration.
    catalog.validate_combination({"extruder_nozzle_count": [1, 1]}, ["wall_loops"])

def test_runtime_upgrade_detects_mixed_bundled_profiles_and_preserves_custom(tmp_path):
    def packaged(name):
        root = tmp_path / name
        profiles = root / "resources/profiles"
        profiles.mkdir(parents=True)
        launcher = root / "AppRun"
        launcher.write_text("#!/bin/sh\necho BambuStudio-02.09.02.65:\n")
        launcher.chmod(0o755)
        return launcher, profiles
    launcher, new_profiles = packaged("new")
    _, old_profiles = packaged("old")
    correct = Runtime(str(launcher), str(new_profiles)).environment()
    assert correct["compatible"] and correct["profile_origin"] == "matching_bundled"
    mixed = Runtime(str(launcher), str(old_profiles))
    assert mixed.environment()["profile_origin"] == "different_bundled"
    assert not mixed.environment()["compatible"]
    with pytest.raises(ValueError, match="different extracted Studio package"):
        mixed.require()
    custom = tmp_path / "intentional-profiles"
    custom.mkdir()
    report = Runtime(str(launcher), str(custom)).environment()
    assert report["compatible"] and report["profile_origin"] == "custom_unverified"


@pytest.mark.parametrize("key,value", [
    ("extruder_max_nozzle_count", [0, 1]),
    ("extruder_max_nozzle_count", [-1, 1]),
    ("extruder_max_nozzle_count", [1]),
    ("extruder_max_nozzle_count", [1, 1]),
    ("extruder_max_nozzle_count", []),
    ("extruder_max_nozzle_count", [None, 1]),
    ("extruder_nozzle_slot", [0, 7]),
    ("extruder_nozzle_slot", [1, 2]),
])
def test_explicit_capacity_and_slot_reject_without_revision(service, opened, key, value):
    pid, revision = opened["project_id"], opened["revision"]
    valid = {"extruder_max_nozzle_count": [1, 6], "extruder_nozzle_count": [1, 1],
             "extruder_nozzle_volume_type": ["Standard", "Standard"],
             "extruder_nozzle_diameter": [.4, .4], "extruder_nozzle_slot": [0, 3]}
    revision = service.apply_settings(pid, revision, valid)["revision"]
    before = service.inspect_project(pid)
    with pytest.raises(ValueError, match="[Nn]ozzle"):
        service.apply_settings(pid, revision, {key: value})
    assert service.inspect_project(pid) == before


def test_slots_sparse_dense_and_legacy_capacity(service, opened):
    pid, revision = opened["project_id"], opened["revision"]
    valid = {"extruder_max_nozzle_count": [1, 6], "extruder_nozzle_count": [1, 1],
             "extruder_nozzle_volume_type": ["Standard", "Standard"],
             "extruder_nozzle_diameter": [.4, .4], "extruder_nozzle_slot": [0, 6]}
    revision = service.apply_settings(pid, revision, valid)["revision"]
    revision = service.apply_settings(pid, revision, {"extruder_nozzle_slot": []})["revision"]
    assert service.get_settings(pid, revision, keys=["extruder_nozzle_slot"])["settings"]["extruder_nozzle_slot"]["value"] == []
    # Missing layout metadata must not block a normal revision.
    from bambustudio_mcp.catalog import Catalog
    Catalog.validate_combination({"extruder_nozzle_count": [1, 1]}, ["wall_loops"])
    # Preserve an inherited nullable capacity as unknown rather than asserting
    # hardware capacity from incomplete metadata (no upper-bound claim).
    Catalog.validate_combination(dict(valid, extruder_max_nozzle_count=[1, None]), ["extruder_nozzle_slot"])
