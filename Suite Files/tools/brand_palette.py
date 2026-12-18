"""Apply the bottom XbotGO logo's master cyan colour family across artwork.

The transform matches hue and saturation for visible cyan/teal accents. Per-pixel
brightness/value and alpha are preserved, retaining gradients, glows, highlights,
shadows and anti-aliased edges.
"""
from __future__ import annotations

import colorsys
import statistics
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
BRANDING_DIR = ROOT / "assets" / "branding"
MASTER_LOGO = BRANDING_DIR / "XbotGO_About_Logo.png"

# The GO lettering occupies the lower-right part of the master full logo.
MASTER_GO_REGION = (0.64, 0.45, 1.00, 0.70)

# Pillow HSV hue is 0..255. This selects visible cyan/teal accents (150..215
# degrees); low-value navy shadows, white and warm colours stay unchanged.
CYAN_HUE_MIN = round(150 * 255 / 360)
CYAN_HUE_MAX = round(215 * 255 / 360)
MIN_SATURATION = 55
MIN_VALUE = 80

PNG_ASSETS = (
    "XbotGO_Wordmark.png",
    "XbotGO_About_Logo.png",
    "XbotGO_About_Logo_Light.png",
    "XbotGO_Sidebar_Logo.png",
    "XbotGO_App_Icon_1024.png",
    "XbotGO_App_Icon_512.png",
    "XbotGO_App_Icon_256.png",
)


def extract_master_palette(master: Image.Image) -> tuple[int, int]:
    """Read median hue and saturation from the GO lettering of the bottom logo."""
    rgba = master.convert("RGBA")
    width, height = rgba.size
    left = round(width * MASTER_GO_REGION[0])
    top = round(height * MASTER_GO_REGION[1])
    right = round(width * MASTER_GO_REGION[2])
    bottom = round(height * MASTER_GO_REGION[3])

    crop = rgba.crop((left, top, right, bottom)).convert("HSV")
    samples = [
        (hue, saturation)
        for hue, saturation, value in crop.getdata()
        if CYAN_HUE_MIN <= hue <= CYAN_HUE_MAX
        and saturation >= MIN_SATURATION
        and value >= MIN_VALUE
    ]
    if not samples:
        raise ValueError(
            "No cyan GO lettering pixels found in the master logo region "
            f"{(left, top, right, bottom)}."
        )
    master_hue = int(round(statistics.median(sample[0] for sample in samples)))
    master_saturation = int(round(statistics.median(sample[1] for sample in samples)))
    return master_hue, master_saturation


def normalise_cyan_hue(
    image: Image.Image,
    master_hue: int,
    master_saturation: int,
) -> Image.Image:
    """Match visible cyan/teal accents to the master hue and saturation.

    Brightness/value and alpha are retained per pixel, preserving the artwork's
    light/shadow depth. Pixels outside the cyan/teal selection are copied
    byte-for-byte, including deep navy shadows and non-cyan colours.
    """
    if not 0 <= int(master_hue) <= 255:
        raise ValueError("Pillow HSV master hue must be between 0 and 255.")
    if not 0 <= int(master_saturation) <= 255:
        raise ValueError("Pillow HSV master saturation must be between 0 and 255.")

    source = image.convert("RGBA")
    result = source.copy()
    target_hue = int(master_hue) / 255.0
    target_saturation = int(master_saturation) / 255.0
    source_pixels = source.load()
    result_pixels = result.load()

    for y in range(source.height):
        for x in range(source.width):
            red, green, blue, alpha = source_pixels[x, y]
            if alpha == 0:
                continue

            hue, saturation, value = colorsys.rgb_to_hsv(
                red / 255.0,
                green / 255.0,
                blue / 255.0,
            )
            hue_byte = round(hue * 255)
            saturation_byte = round(saturation * 255)
            value_byte = round(value * 255)

            if (
                CYAN_HUE_MIN <= hue_byte <= CYAN_HUE_MAX
                and saturation_byte >= MIN_SATURATION
                and value_byte >= MIN_VALUE
            ):
                new_red, new_green, new_blue = colorsys.hsv_to_rgb(
                    target_hue,
                    target_saturation,
                    value,
                )
                result_pixels[x, y] = (
                    round(new_red * 255),
                    round(new_green * 255),
                    round(new_blue * 255),
                    alpha,
                )

    return result


def _normalise_png(path: Path, master_hue: int, master_saturation: int) -> bool:
    with Image.open(path) as source:
        original = source.convert("RGBA")
        converted = normalise_cyan_hue(original, master_hue, master_saturation)
        if list(original.getdata()) == list(converted.getdata()):
            return False

        save_options = {"format": "PNG", "optimize": True}
        if source.info.get("icc_profile"):
            save_options["icc_profile"] = source.info["icc_profile"]
        if source.info.get("dpi"):
            save_options["dpi"] = source.info["dpi"]
        converted.save(path, **save_options)
        return True


def _normalise_ico(path: Path, master_hue: int, master_saturation: int) -> bool:
    with Image.open(path) as source:
        sizes = sorted(source.ico.sizes(), key=lambda size: size[0] * size[1])
        if not sizes:
            raise ValueError(f"No icon images found in {path.name}.")
        largest = sizes[-1]
        original = source.ico.getimage(largest).convert("RGBA")
        converted = normalise_cyan_hue(original, master_hue, master_saturation)
        if list(original.getdata()) == list(converted.getdata()):
            return False
        # Rebuild the Windows icon from the largest original frame, preserving
        # its available standard sizes while applying the same master hue.
        converted.save(path, format="ICO", sizes=sizes)
        return True


def normalise_branding_assets(branding_dir: Path = BRANDING_DIR) -> dict[str, object]:
    """Normalise all XbotGO branding variants using the bottom logo as master."""
    master_path = branding_dir / MASTER_LOGO.name
    if not master_path.is_file():
        raise FileNotFoundError(f"Master XbotGO logo not found: {master_path}")

    with Image.open(master_path) as master:
        master_hue, master_saturation = extract_master_palette(master)

    changed: list[str] = []
    for filename in PNG_ASSETS:
        path = branding_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"Required branding asset not found: {path}")
        if _normalise_png(path, master_hue, master_saturation):
            changed.append(filename)

    icon_path = branding_dir / "XbotGO_App_Icon.ico"
    if icon_path.is_file() and _normalise_ico(icon_path, master_hue, master_saturation):
        changed.append(icon_path.name)

    return {
        "master_hue": master_hue,
        "master_hue_degrees": round(master_hue * 360 / 255, 2),
        "master_saturation": master_saturation,
        "master_saturation_percent": round(master_saturation * 100 / 255, 1),
        "changed_files": changed,
    }


def main() -> None:
    report = normalise_branding_assets()
    print(
        "Master GO hue: "
        f"{report['master_hue_degrees']} degrees; "
        f"saturation {report['master_saturation_percent']}%."
    )
    changed = report["changed_files"]
    if changed:
        print("Updated branding assets:")
        for filename in changed:
            print(f"  - {filename}")
    else:
        print("All branding assets already use the master cyan hue.")


if __name__ == "__main__":
    main()
