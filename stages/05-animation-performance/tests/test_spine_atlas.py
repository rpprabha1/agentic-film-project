from pathlib import Path

from PIL import Image

from spine_atlas import parse_atlas, extract_region_image

FIXTURES = Path(__file__).parent / "fixtures" / "spine"


def test_parse_atlas_reads_region_fields():
    regions = parse_atlas(FIXTURES / "atlas.txt")
    assert set(regions.keys()) == {"square"}
    region = regions["square"]
    assert region.rotate is False
    assert region.xy == (0, 0)
    assert region.size == (10, 10)
    assert region.orig == (10, 10)
    assert region.offset == (0, 0)


def test_extract_region_image_unrotated_matches_source(tmp_path):
    regions = parse_atlas(FIXTURES / "atlas.txt")
    atlas_image = Image.open(FIXTURES / "test.png")
    extracted = extract_region_image(atlas_image, regions["square"])
    assert extracted.size == (10, 10)
    assert extracted.getpixel((5, 5)) == (255, 0, 0, 255)


def test_extract_region_image_handles_rotation_and_trim(tmp_path):
    # A 3-wide x 2-tall logical region, packed rotated (2-wide x 3-tall in
    # the atlas), trimmed by 1px on the right/bottom (orig 4x3, offset 0,0).
    # Distinct corner colors make orientation errors detectable.
    packed = Image.new("RGBA", (2, 3), (0, 0, 0, 0))
    packed.putpixel((0, 0), (255, 0, 0, 255))
    packed.putpixel((1, 0), (0, 255, 0, 255))
    packed.putpixel((0, 2), (0, 0, 255, 255))
    packed.putpixel((1, 2), (255, 255, 0, 255))
    atlas_image = Image.new("RGBA", (2, 3), (0, 0, 0, 0))
    atlas_image.paste(packed, (0, 0))

    from spine_atlas import AtlasRegion

    region = AtlasRegion("rot", rotate=True, xy=(0, 0), size=(3, 2), orig=(4, 3), offset=(0, 0))
    extracted = extract_region_image(atlas_image, region)
    assert extracted.size == (4, 3)
