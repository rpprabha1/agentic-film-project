from PIL import Image

from grading import LIGHTING_PRESETS, apply_lighting, make_vignette_mask


def make_test_image():
    return Image.new("RGB", (100, 100), (120, 120, 120))


def test_apply_lighting_bright_day_increases_brightness():
    img = make_test_image()
    graded = apply_lighting(img, LIGHTING_PRESETS["bright_day"])
    original_avg = sum(img.getpixel((50, 50)))
    graded_avg = sum(graded.getpixel((50, 50)))
    assert graded_avg > original_avg


def test_apply_lighting_overcast_decreases_brightness():
    img = make_test_image()
    graded = apply_lighting(img, LIGHTING_PRESETS["overcast"])
    original_avg = sum(img.getpixel((50, 50)))
    graded_avg = sum(graded.getpixel((50, 50)))
    assert graded_avg < original_avg


def test_apply_lighting_golden_hour_shifts_toward_orange():
    img = make_test_image()
    graded = apply_lighting(img, LIGHTING_PRESETS["golden_hour"])
    r, g, b = graded.getpixel((50, 50))
    assert r > b  # orange tint should push red above blue


def test_apply_lighting_moody_dusk_darkens_edges_more_than_center():
    img = make_test_image()
    graded = apply_lighting(img, LIGHTING_PRESETS["moody_dusk"])
    center = sum(graded.getpixel((50, 50)))
    corner = sum(graded.getpixel((2, 2)))
    assert corner < center  # vignette should darken the corner relative to center


def test_apply_lighting_preserves_image_size():
    img = make_test_image()
    for preset in LIGHTING_PRESETS.values():
        graded = apply_lighting(img, preset)
        assert graded.size == img.size


def test_make_vignette_mask_darker_at_edges():
    mask = make_vignette_mask((100, 100), strength=0.5)
    center_val = mask.getpixel((50, 50))
    corner_val = mask.getpixel((0, 0))
    assert corner_val > center_val  # mask value = darkening amount, higher at edges
