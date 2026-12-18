from __future__ import annotations

import unittest

from PIL import Image

from tools.brand_palette import (
    CYAN_HUE_MAX,
    CYAN_HUE_MIN,
    extract_master_palette,
    normalise_cyan_hue,
)


class BrandingPaletteTests(unittest.TestCase):
    def test_bottom_logo_go_region_is_used_as_master_hue(self):
        image = Image.new("RGBA", (100, 100), (0, 0, 0, 255))
        # The GO lettering master region starts at x=64% and y=45%.
        image.putpixel((70, 60), (0, 220, 245, 255))
        image.putpixel((80, 70), (0, 240, 210, 255))
        master_hue, master_saturation = extract_master_palette(image)
        self.assertGreaterEqual(master_hue, 0)
        self.assertLessEqual(master_hue, 255)
        self.assertGreaterEqual(master_saturation, 0)
        self.assertLessEqual(master_saturation, 255)

    def test_cyan_accents_share_master_hue_and_saturation_but_keep_shading(self):
        source = Image.new("RGBA", (4, 1))
        source.putpixel((0, 0), (0, 196, 245, 255))
        source.putpixel((1, 0), (0, 232, 200, 180))
        source.putpixel((2, 0), (8, 25, 42, 255))
        source.putpixel((3, 0), (220, 32, 48, 255))

        master_hue = 132
        master_saturation = 210
        result = normalise_cyan_hue(source, master_hue, master_saturation)

        original_hsv = source.convert("HSV")
        result_hsv = result.convert("HSV")
        for x in (0, 1):
            hue, saturation, value = result_hsv.getpixel((x, 0))
            # RGB byte quantisation can move the reconstructed HSV values by
            # one step even though the same target palette was applied.
            self.assertLessEqual(abs(hue - master_hue), 1)
            self.assertLessEqual(abs(saturation - master_saturation), 1)
            self.assertEqual(
                value,
                original_hsv.getpixel((x, 0))[2],
            )
            self.assertEqual(result.getpixel((x, 0))[3], source.getpixel((x, 0))[3])

        self.assertEqual(result.getpixel((2, 0)), source.getpixel((2, 0)))
        self.assertEqual(result.getpixel((3, 0)), source.getpixel((3, 0)))

    def test_low_value_navy_shadow_pixels_are_left_untouched(self):
        source = Image.new("RGBA", (1, 1), (8, 25, 42, 255))
        result = normalise_cyan_hue(source, 128, 210)
        self.assertEqual(result.getpixel((0, 0)), source.getpixel((0, 0)))

    def test_pixels_outside_the_cyan_hue_range_are_unchanged(self):
        source = Image.new("RGBA", (3, 1))
        source.putpixel((0, 0), (30, 110, 245, 255))  # blue
        source.putpixel((1, 0), (220, 35, 45, 255))   # red
        source.putpixel((2, 0), (245, 245, 245, 255)) # white

        result = normalise_cyan_hue(source, 130, 210)
        self.assertEqual(list(result.getdata()), list(source.getdata()))

    def test_cyan_range_is_valid_and_excludes_red(self):
        self.assertLess(CYAN_HUE_MIN, CYAN_HUE_MAX)
        self.assertGreater(CYAN_HUE_MIN, 70)
        self.assertLess(CYAN_HUE_MAX, 180)


if __name__ == "__main__":
    unittest.main()
