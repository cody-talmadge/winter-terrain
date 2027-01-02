import numpy as np

from snow_melt_api.debug_layers import colorize
from snow_melt_api.snow_layers import SNOW_SPECS, _indexed_snow_image


def test_snow_depth_colors_blend_and_saturate_at_60_inches():
    inches = np.array([[0, 0.5, 1, 2, 3, 6, 12, 18, 24, 30, 36, 48, 60, 96, np.nan]], dtype=np.float32)
    depth = inches * np.float32(2.54)
    rgba = colorize(depth, SNOW_SPECS["modeled_depth"])
    assert rgba[0, 0, 3] == 0
    assert rgba[0, -1, 3] == 0
    assert (rgba[0, 1:9, 3] == 185).all()
    assert (rgba[0, 12:14, 3] == 255).all()
    stops = [
        "B8CAFF", "769AFC", "769AFC", "416FF2", "3047C5", "6544A9", "822DB8",
        "99358D", "BE3965", "CC5338", "D8792C", "D9AC58", "D9AC58",
    ]
    np.testing.assert_array_equal(rgba[0, 1:14, :3], [list(bytes.fromhex(c)) for c in stops])
    image, transparency = _indexed_snow_image(depth)
    image.info["transparency"] = transparency
    np.testing.assert_array_equal(np.asarray(image.convert("RGBA")), rgba)
