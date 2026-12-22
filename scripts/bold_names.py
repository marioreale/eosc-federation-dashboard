"""Set the Node names slightly heavier than in the logos: config/nodes.yaml -> web/names-bold/<id>.png.

The Node logos are pictures set in Roboto Regular, too thin to read easily in
the small boxes of the Map and Circles, above all in pink. This script sets each `map_name`
in Roboto at WEIGHT, between Regular (400) and Medium (500), in the type size and on
the lines of the cropped logos (web/logos-short, scripts/crop_logos.py). The
images are SCALE times larger than those, so they stay sharp when the Map is
enlarged.
Needs Pillow and the variable Roboto font (Roboto[wdth,wght].ttf from Google
Fonts, SIL Open Font License), not dependencies of the dashboard:
uv run --with pillow python scripts/bold_names.py "Roboto[wdth,wght].ttf"
"""
from pathlib import Path
import sys

import yaml
from PIL import Image, ImageDraw, ImageFont

from crop_logos import LEADING, LEADING_BY_ID, NODE_PX, OUT as SHORT, ROOT

OUT = ROOT / "web" / "names-bold"
SCALE = 4  # also NAME_BOLD_SCALE in src/federation_dashboard/build.py
WEIGHT = 450  # Regular is 400, Medium 500, Bold 700


def font_at(path: str, size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(path, size)
    font.set_variation_by_axes([{b"Weight": WEIGHT}.get(a["name"], a["default"]) for a in font.get_variation_axes()])
    return font


def font_for(path: str) -> ImageFont.FreeTypeFont:
    """The font at the size that makes the word "Node" NODE_PX * SCALE pixels high."""
    box = font_at(path, 1000).getbbox("Node")
    return font_at(path, round(1000 * NODE_PX * SCALE / (box[3] - box[1])))


def lines_of(name: str, two: bool, font: ImageFont.FreeTypeFont) -> list[str]:
    """The name on one line, or on two at the space that gives the narrowest result."""
    words = name.split()
    if not two or len(words) < 2:
        return [name]
    splits = [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]
    return min(splits, key=lambda s: max(font.getlength(t) for t in s))


def draw(name: str, two: bool, leading: float, font: ImageFont.FreeTypeFont) -> Image.Image:
    lines = lines_of(name, two, font)
    # Height of the name's line in the logos: from the ascenders to the descenders, if any.
    box = font.getbbox(name, anchor="ls")
    step = round((box[3] - box[1]) * (1 + leading))
    w = round(max(font.getlength(t) for t in lines)) + 40
    im = Image.new("RGBA", (w, step * len(lines) + 4 * font.size), (4, 2, 4, 0))
    d = ImageDraw.Draw(im)
    for i, t in enumerate(lines):
        d.text((w / 2, 2 * font.size + i * step), t, font=font, fill="#040204", anchor="ms")
    return im.crop(im.getchannel("A").getbbox())


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    font = font_for(sys.argv[1])
    OUT.mkdir(exist_ok=True)
    for n in yaml.safe_load((ROOT / "config" / "nodes.yaml").read_text())["nodes"]:
        short = Image.open(SHORT / f"{n['id']}.png")
        im = draw(n["map_name"], short.height > 70, LEADING_BY_ID.get(n["id"], LEADING), font)
        im.save(OUT / f"{n['id']}.png", optimize=True)
        print(f"{n['id']}: {im.width / SCALE:.0f}x{im.height / SCALE:.0f} (logo {short.width}x{short.height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
