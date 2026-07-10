import pytest

from pipeline import FIRST_STAGE, LAST_STAGE, STAGE_DEFS, build_args


def test_stage_defs_cover_01_through_08():
    assert FIRST_STAGE == 1
    assert LAST_STAGE == 8
    assert set(STAGE_DEFS.keys()) == set(range(1, 9))


def test_stage_dir_and_paths_are_well_formed():
    stage = STAGE_DEFS[3]
    assert stage.stage_dir.name == "03-environment-art"
    assert stage.venv_python.parts[-2:] == ("Scripts", "python.exe")
    assert stage.script_path.name == "build_environments.py"
    assert stage.output_scene_state.name == "scene_state.json"


def test_build_args_stage1_requires_logline():
    with pytest.raises(ValueError):
        build_args(1, logline=None)

    args = build_args(1, logline="A test premise.")
    assert "--logline" in args
    assert "A test premise." in args
    assert "--output-dir" in args


def test_build_args_stage2_uses_stage1_output_as_input():
    args = build_args(2)
    assert "--input" in args
    input_path = args[args.index("--input") + 1]
    assert "01-script-story" in input_path
    assert input_path.endswith("scene_state.json")
    assert "--base-dir" not in args
    assert "--character-assets-dir" not in args


def test_build_args_stage4_includes_base_dir_pointing_at_stage3():
    args = build_args(4)
    assert "--base-dir" in args
    base_dir = args[args.index("--base-dir") + 1]
    assert "03-environment-art" in base_dir


def test_build_args_stage5_includes_both_asset_dirs():
    args = build_args(5)
    assert "--character-assets-dir" in args
    assert "--environment-assets-dir" in args
    char_dir = args[args.index("--character-assets-dir") + 1]
    env_dir = args[args.index("--environment-assets-dir") + 1]
    assert "02-character-design" in char_dir
    assert "03-environment-art" in env_dir


def test_build_args_stage7_includes_character_assets_dir_only():
    args = build_args(7)
    assert "--character-assets-dir" in args
    assert "--environment-assets-dir" not in args


def test_build_args_stage8_no_extra_flags():
    args = build_args(8)
    assert "--input" in args
    assert "--output-dir" in args
    assert "--assets-dir" not in args  # relies on its own correct default


def test_build_args_unknown_stage_raises():
    with pytest.raises(ValueError):
        build_args(99)
