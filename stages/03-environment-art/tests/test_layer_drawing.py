from layer_drawing import (
    CANVAS_SIZE,
    HORIZON_Y,
    compose_layers,
    draw_bunting,
    draw_fence_silhouette,
    draw_ground_plane,
    draw_hill_silhouette,
    draw_rooftop_row,
    draw_scrap_piles,
    draw_sky_gradient,
)


def count_opaque_pixels(img, box=None):
    region = img.crop(box) if box else img
    return sum(1 for pixel in region.getdata() if pixel[3] > 0)


def test_draw_sky_gradient_size_and_color_transition():
    img = draw_sky_gradient("#4FA8E0", "#FFD59E")
    assert img.size == CANVAS_SIZE
    top_pixel = img.getpixel((0, 0))
    bottom_pixel = img.getpixel((0, CANVAS_SIZE[1] - 1))
    assert top_pixel[:3] != bottom_pixel[:3]


def test_draw_ground_plane_only_fills_below_horizon():
    img = draw_ground_plane("#7CB35A")
    assert img.size == CANVAS_SIZE
    assert img.getpixel((10, HORIZON_Y + 10))[3] == 255
    assert img.getpixel((10, HORIZON_Y - 10))[3] == 0


def test_draw_hill_silhouette_has_opaque_pixels_near_bottom():
    img = draw_hill_silhouette("#7CB35A")
    assert img.size == CANVAS_SIZE
    assert count_opaque_pixels(img, (0, CANVAS_SIZE[1] - 5, CANVAS_SIZE[0], CANVAS_SIZE[1])) > 0


def test_draw_rooftop_row_has_opaque_pixels_above_horizon():
    img = draw_rooftop_row("#B5473A")
    assert count_opaque_pixels(img, (0, HORIZON_Y - 50, CANVAS_SIZE[0], HORIZON_Y)) > 0


def test_draw_bunting_has_opaque_pixels_near_top():
    img = draw_bunting("#B5473A", y=60)
    assert count_opaque_pixels(img, (0, 55, CANVAS_SIZE[0], 100)) > 0


def test_draw_fence_silhouette_has_opaque_pixels():
    img = draw_fence_silhouette("#6E6E6E")
    assert count_opaque_pixels(img) > 0


def test_draw_scrap_piles_has_opaque_pixels():
    img = draw_scrap_piles("#6E6E6E")
    assert count_opaque_pixels(img) > 0


def test_compose_layers_stacks_in_order():
    back = draw_ground_plane("#111111")
    front = draw_ground_plane("#EEEEEE")
    composed = compose_layers([back, front])
    # front (later in list) should win where both are opaque
    assert composed.getpixel((10, HORIZON_Y + 10))[:3] == (0xEE, 0xEE, 0xEE)
