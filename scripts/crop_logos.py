"""Crop "EOSC Node |" off the Node logos: web/logos/<id>.png -> web/logos-short/<id>.png.

The common part of every logo is the EOSC mark, "Node" and a thin vertical
separator; the Node's own name (and its subtitle, if any) sits right of the
separator. The separator is found as the tallest thin run of opaque, grey
pixels; everything right of it is kept and trimmed of transparent margins.
Only the Node's name is kept: a subtitle under it (e.g. "Health & Food",
"The Netherlands") is cut off.
The logos use different type sizes, so each crop is then scaled so that the
word "Node" of the original logo, set in the same size as the Node's name,
would be NODE_PX pixels high: on the Map and Circles the names then come out
the same size.
A name wider than SPLIT_PX (e.g. "Scholarly Commons", "North Macedonia") is
set on two lines, broken at the space between words that gives the narrowest
result, with the lines centred: the Node boxes then keep similar widths.
Needs Pillow (not a dependency of the dashboard): uv run --with pillow python scripts/crop_logos.py
"""
from pathlib import Path
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "web" / "logos", ROOT / "web" / "logos-short"
NODE_PX = 40
ALPHA = 40  # opacity above which a pixel counts as ink
SPLIT_PX = 300  # names wider than this go on two lines
SPACE_PX = 12  # a run of empty columns at least this wide is a space between words (letters are set at most 8 apart)
LEADING = 0.3  # gap between the two lines, as a fraction of the line height
# Tighter gap for these logos, so their boxes are less tall.
LEADING_BY_ID = {"scholarly-commons": 0.05, "eosc-dto": 0.05}


def separator(im: Image.Image) -> tuple[int, int]:
    """Left and right (exclusive) edges of the vertical separator."""
    w, h = im.size
    px = im.load()
    best = None  # (extent, x)
    for x in range(w):
        ys = [y for y in range(h) if px[x, y][3] > ALPHA]
        if not ys:
            continue
        top, bot = ys[0], ys[-1]
        run = bot - top + 1
        # The separator is a solid vertical line: every pixel between top and bottom is opaque.
        if len(ys) < run * 0.95 or run < h * 0.45:
            continue
        # The line is narrow: the columns two pixels either side are not solid over that span.
        def solid(xx):
            return 0 <= xx < w and sum(px[xx, y][3] > ALPHA for y in range(top, bot + 1)) > run * 0.9
        if solid(x - 4) or solid(x + 4):
            continue
        if best is None or run > best[0]:
            best = (run, x)
    if best is None:
        raise ValueError("no separator found")
    full = lambda xx: sum(px[xx, y][3] > ALPHA for y in range(h)) > best[0] * 0.5
    left = right = best[1]
    while left - 1 >= 0 and full(left - 1):
        left -= 1
    while right + 1 < w and full(right + 1):
        right += 1
    return left, right + 1


def ink_columns(im: Image.Image, x0: int, x1: int) -> list[bool]:
    a = im.getchannel("A").load()
    return [any(a[x, y] > ALPHA for y in range(im.height)) for x in range(x0, x1)]


def node_height(im: Image.Image, sep_left: int) -> int:
    """Ink height of the word "Node", the last word left of the separator."""
    cols = ink_columns(im, 0, max(0, sep_left - 3))  # not the separator's anti-aliased edge
    x = len(cols) - 1
    while x >= 0 and not cols[x]:  # the space before the separator
        x -= 1
    right, gap = x + 1, 0
    # Letters of a word are a few pixels apart; the space before "Node" is wider.
    max_gap = max(6, im.height // 6)
    while x >= 0:
        gap = 0 if cols[x] else gap + 1
        if gap > max_gap:
            break
        x -= 1
    start = max(x, 0)
    while not cols[start]:
        start += 1
    word = im.crop((start, 0, right, im.height))
    box = word.getchannel("A").point(lambda a: 255 if a > ALPHA else 0).getbbox()
    return box[3] - box[1]


def crop(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    left, x = separator(im)
    k = NODE_PX / node_height(im, left)
    right = im.crop((x + 3, 0, im.width, im.height))  # nor here
    box = right.getchannel("A").point(lambda a: 255 if a > ALPHA else 0).getbbox()
    right = name_only(right.crop(box))
    return right.resize((max(1, round(right.width * k)), max(1, round(right.height * k))), Image.LANCZOS)


def name_only(im: Image.Image) -> Image.Image:
    """The name line without the subtitle under it.

    Rows with ink form bands; the name is the tallest band (a subtitle is set
    smaller). Accents and dots above the letters, separate small bands, stay.
    """
    a = im.getchannel("A").load()
    rows = [any(a[x, y] > ALPHA for x in range(im.width)) for y in range(im.height)]
    bands, start = [], None
    for y, r in enumerate(rows + [False]):
        if r and start is None:
            start = y
        elif not r and start is not None:
            bands.append((start, y))
            start = None
    top, bottom = max(bands, key=lambda b: b[1] - b[0])
    name = im.crop((0, 0, im.width, bottom))
    box = name.getchannel("A").point(lambda v: 255 if v > ALPHA else 0).getbbox()
    return name.crop(box)


def two_lines(im: Image.Image, leading: float = LEADING) -> Image.Image:
    """The name on two centred lines if it is wider than SPLIT_PX and has a space."""
    if im.width <= SPLIT_PX:
        return im
    ink = ink_columns(im, 0, im.width)
    spaces, x = [], 0
    while x < im.width:
        if not ink[x]:
            e = x
            while e < im.width and not ink[e]:
                e += 1
            if e - x >= SPACE_PX and 0 < x and e < im.width:
                spaces.append((x, e))
            x = e
        else:
            x += 1
    if not spaces:
        return im
    x0, x1 = min(spaces, key=lambda sp: max(sp[0], im.width - sp[1]))
    parts = [im.crop((0, 0, x0, im.height)), im.crop((x1, 0, im.width, im.height))]
    boxes = [p.getchannel("A").point(lambda v: 255 if v > ALPHA else 0).getbbox() for p in parts]
    # Each line keeps its place within the name's line height (so the baselines
    # match); the lines are centred horizontally.
    gap = round(im.height * leading)
    w = max(b[2] - b[0] for b in boxes)
    out = Image.new("RGBA", (w, 2 * im.height + gap), (0, 0, 0, 0))
    for i, (p, b) in enumerate(zip(parts, boxes)):
        out.paste(p.crop(b), ((w - (b[2] - b[0])) // 2, i * (im.height + gap) + b[1]))
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > ALPHA else 0).getbbox())


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for p in sorted(SRC.glob("*.png")):
        out = two_lines(crop(p), LEADING_BY_ID.get(p.stem, LEADING))
        out.save(OUT / p.name, optimize=True)
        print(f"{p.name}: {out.width}x{out.height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
