from pathlib import Path

from PIL import Image

from camera import CANVAS_SIZE, compute_camera_rect, placeholder_mark, render_shot_images


def test_placeholder_mark_spaces_evenly():
    x0, y0 = placeholder_mark(0, 3)
    x1, y1 = placeholder_mark(1, 3)
    x2, y2 = placeholder_mark(2, 3)
    assert x0 < x1 < x2
    assert y0 == y1 == y2


def test_compute_camera_rect_wide_covers_full_canvas():
    rect = compute_camera_rect("wide", None)
    assert (rect.x, rect.y, rect.width, rect.height) == (0, 0, CANVAS_SIZE[0], CANVAS_SIZE[1])


def test_compute_camera_rect_medium_smaller_than_wide():
    rect = compute_camera_rect("medium", (480, 320))
    assert rect.width < CANVAS_SIZE[0]
    assert rect.height < CANVAS_SIZE[1]


def test_compute_camera_rect_close_up_smaller_than_medium():
    medium = compute_camera_rect("medium", (480, 320))
    close_up = compute_camera_rect("close_up", (480, 320))
    assert close_up.width < medium.width
    assert close_up.height < medium.height


def test_compute_camera_rect_stays_within_canvas_bounds_near_edge():
    rect = compute_camera_rect("close_up", (5, 320))
    assert rect.x >= 0
    assert rect.x + rect.width <= CANVAS_SIZE[0]


def test_compute_camera_rect_no_focus_centers_on_canvas():
    rect = compute_camera_rect("medium", None)
    assert rect.x == (CANVAS_SIZE[0] - rect.width) / 2


def test_render_shot_images_writes_both_files(tmp_path):
    background_path = tmp_path / "bg.png"
    Image.new("RGBA", CANVAS_SIZE, (100, 150, 200, 255)).save(background_path)

    rect = compute_camera_rect("medium", (480, 320))
    preview_out = tmp_path / "preview.png"
    crop_out = tmp_path / "crop.png"

    render_shot_images(str(background_path), rect, str(preview_out), str(crop_out))

    assert preview_out.exists()
    assert crop_out.exists()
    assert Image.open(preview_out).size == CANVAS_SIZE
    assert Image.open(crop_out).width == 640
