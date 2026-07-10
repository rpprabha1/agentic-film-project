from schema import FinalCut, SceneState


def test_scene_state_without_final_cut_is_valid():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
    }
    state = SceneState.model_validate(data)
    assert state.final_cut is None
    assert state.version == "0.8.0"


def test_scene_state_with_final_cut_is_valid():
    data = {
        "project": {"title": "T", "logline": "L"},
        "characters": [],
        "locations": [],
        "scenes": [],
        "final_cut": {
            "video_path": "outputs/final_cut.mp4",
            "duration_seconds": 12.5,
            "fps": 10,
            "canvas_size": [640, 480],
        },
    }
    state = SceneState.model_validate(data)
    assert state.final_cut.video_path == "outputs/final_cut.mp4"
    assert state.final_cut.canvas_size == (640, 480)


def test_final_cut_standalone():
    fc = FinalCut(video_path="x.mp4", duration_seconds=5.0, fps=10, canvas_size=(640, 480))
    assert fc.fps == 10
