"""Original floral repeats for the saree. No records or controls enter this module."""

from math import cos, hypot, pi, sin, tau
from typing import NamedTuple

from PIL import Image, ImageChops, ImageDraw, ImageOps

INK = "#101331"
BLUE = "#222555"
DUSK = "#403666"
BRONZE = "#955e36"
GOLD = "#d7a34e"
LIGHT = "#ffe2a1"
SILK = "#161834"


class Dye(NamedTuple):
    dark: str
    body: str
    glint: str
    jewel: str


DYES = {
    "lagoon": Dye("#063443", "#086364", "#4cb9a3", "#cf5355"),
    "lac": Dye("#4c112d", "#8e203e", "#eb846d", "#1ca7a0"),
}


def _dot(draw, x, y, r, fill):
    draw.ellipse((x - r, y - r, x + r, y + r), fill)


def _curve(a, b, c, d):
    """Cubic stem sampled at fixed intervals on the design grid."""
    line = []
    for i in range(33):
        t = i / 32
        s = 1 - t
        weights = (s**3, 3 * t * s**2, 3 * t**2 * s, t**3)
        line.append(
            tuple(
                round(sum(w * p for w, p in zip(weights, axis)))
                for axis in zip(a, b, c, d)
            )
        )
    return line


def _leaf(draw, root, tip, width, fill, edge=GOLD):
    x, y = root
    u, v = tip
    dx, dy = u - x, v - y
    k = width / (dx * dx + dy * dy) ** 0.5
    mid = ((x + u) / 2, (y + v) / 2)
    left = (mid[0] + k * dy, mid[1] - k * dx)
    right = (mid[0] - k * dy, mid[1] + k * dx)
    lens = _curve(root, left, left, tip) + _curve(tip, right, right, root)
    draw.polygon(lens, fill, edge)


def _rosette(draw, x, y, radius, petals, fill, angle=0):
    for i in range(petals):
        theta = angle + tau * i / petals
        tip = (round(x + radius * cos(theta)), round(y + radius * sin(theta)))
        _leaf(draw, (x, y), tip, radius * 2.1 / petals, fill)
    _dot(draw, x, y, radius // 4, GOLD)
    _dot(draw, x, y, radius // 7, INK)


def _flower(dye, alternate, padding=False):
    """Repeat the north petal, its diagonal buds and the corner trellis."""
    # Rotate around an integer centre, then trim the shared bottom/right edges.
    tile = Image.new("RGB", (129, 129), INK)
    fill = BLUE if alternate else dye.body
    for _ in range(4):
        draw = ImageDraw.Draw(tile)
        # A quarter of the linked medallion between adjacent flowers.
        draw.line(_curve((0, 61), (5, 24), (26, 7), (62, 0)), DUSK, 2)
        draw.line(_curve((0, 53), (6, 21), (24, 6), (54, 0)), BRONZE)
        _leaf(draw, (5, 6), (23, 22), 5, dye.body, BRONZE)
        _leaf(draw, (5, 8), (6, 31), 4, DUSK, BRONZE)
        _leaf(draw, (8, 5), (31, 6), 4, DUSK, BRONZE)
        _dot(draw, 0, 0, 9, GOLD)
        _dot(draw, 0, 0, 6, dye.jewel)
        _dot(draw, 0, 0, 3, LIGHT)
        for x, y in [(13, 24), (24, 13), (3, 39), (39, 3)]:
            _dot(draw, x, y, 1, GOLD)

        if not padding:
            # Cusped petal with a double zari outline and a dark central vein.
            for w, tip, face in [
                (21, 3, BRONZE),
                (20, 5, GOLD),
                (17, 7, fill),
                (13, 11, SILK),
            ]:
                side = _curve((64, tip), (64 - w, 19), (64 - w * 1.25, 32), (64, 61))
                draw.polygon(side + [(128 - x, y) for x, y in reversed(side)], face)
            for side in (-1, 1):
                draw.line((64 + 13 * side, 27, 64 + 12 * side, 36), LIGHT)
            _dot(draw, 64, 6, 1, LIGHT)
            # A smaller bud between the major petals holds four check stitches.
            _leaf(draw, (76, 52), (114, 14), 18, BRONZE)
            _leaf(draw, (78, 50), (112, 16), 16, dye.body if alternate else BLUE)
            _dot(draw, 91, 37, 11, SILK)
            _dot(draw, 107, 21, 2, LIGHT)
            _dot(draw, 78, 50, 2, dye.glint)
        tile = tile.transpose(Image.Transpose.ROTATE_270)

    draw = ImageDraw.Draw(tile)
    if padding:
        for r, color in [(45, BRONZE), (39, GOLD), (34, DUSK)]:
            draw.polygon(
                [(64, 64 - r), (64 + r, 64), (64, 64 + r), (64 - r, 64)],
                outline=color,
                width=2,
            )
        draw.ellipse((45, 45, 83, 83), outline=GOLD, width=2)
    for r, color in [(10, GOLD), (8, dye.jewel), (6, LIGHT), (5, SILK)]:
        _dot(draw, 64, 64, r, color)
    return tile.crop((0, 0, 128, 128))


def _cartouche(dye, header=False):
    tile = Image.new("RGB", (128, 128), dye.body if header else BRONZE)
    draw = ImageDraw.Draw(tile)
    for x in (0, 127):
        for y in (0, 127):
            _rosette(draw, x, y, 28, 8, dye.dark)
            _dot(draw, x, y, 6, LIGHT)
    for a, b, c, color in [
        (70, 61, 26, LIGHT),
        (68, 59, 26, INK),
        (66, 56, 24, GOLD),
        (64, 53, 23, SILK),
    ]:
        pts = [
            (-c, -b),
            (c, -b),
            (a, -12),
            (a, 12),
            (c, b),
            (-c, b),
            (-a, 12),
            (-a, -12),
        ]
        draw.polygon([(64 + x, 64 + y) for x, y in pts], color)
    for y in (5, 122):
        for x in range(40, 94, 8):
            _dot(draw, x, y, 2, LIGHT)
    return tile


def _rail(dye):
    rail = Image.new("RGB", (128, 64), dye.dark)
    draw = ImageDraw.Draw(rail)
    for i, color in enumerate((BRONZE, GOLD, LIGHT, BRONZE, INK, GOLD, INK, INK, GOLD)):
        for y in (i, 63 - i):
            draw.line((0, y, 128, y), color)
    for x in range(0, 128, 8):
        for y in (13, 50):
            draw.line((x, y - 2, x + 4, y + 2), LIGHT, 2)
    for x in (0, 32, 64, 96, 128):
        draw.polygon([(x, 16), (x + 16, 32), (x, 48), (x - 16, 32)], GOLD)
        draw.polygon([(x, 19), (x + 12, 32), (x, 45), (x - 12, 32)], INK)
        _rosette(draw, x, 32, 11, 4, dye.glint, pi / 4)
        _dot(draw, x + 16, 32, 3, LIGHT)
    return rail


def _vine(dye):
    tile = Image.new("RGB", (256, 128), dye.dark)
    draw = ImageDraw.Draw(tile)
    for i in range(0, 256, 128):
        points = _curve((i, 64), (i + 36, -6), (i + 92, -6), (i + 128, 64))
        for vine in (points, [(x, 128 - y) for x, y in points]):
            draw.line(vine, BRONZE, 7)
            draw.line(vine, GOLD, 4)
            draw.line(vine, LIGHT, 1)
        for x in (i + 2, i + 126):
            _leaf(draw, (x, 64), (x, 10), 11, GOLD)
            _leaf(draw, (x, 64), (x, 118), 11, GOLD)
        for y in (5, 122):
            draw.line((0, y, 256, y), GOLD, 3)
        _rosette(draw, i + 64, 64, 47, 12, dye.body, pi / 12)
        _rosette(draw, i + 64, 64, 32, 8, GOLD)
        _rosette(draw, i + 64, 64, 23, 8, dye.jewel, pi / 8)
        _dot(draw, i + 64, 64, 7, LIGHT)
        for x in (i + 19, i + 109):
            for y in (19, 109):
                _dot(draw, x, y, 6, GOLD)
                _dot(draw, x, y, 3, dye.jewel)
    for x in (0, 128, 256):
        _rosette(draw, x, 64, 23, 8, INK)
    return tile


def _paisley(dye):
    """Mango-shaped boteh with nested blooms, a beaded rim and curling leaves."""
    panel = Image.new("RGB", (512, 512), dye.body)
    draw = ImageDraw.Draw(panel)
    for x in range(0, 513, 32):
        for y in range(x % 64, 513, 64):
            _dot(draw, x, y, 3, dye.dark)
            _dot(draw, x, y, 1, GOLD)

    for origin, controls, end in [
        ((24, 360), ((55, 410), (106, 498)), (218, 490)),
        ((490, 105), ((455, 68), (481, 45)), (410, 17)),
        ((445, 459), ((520, 339), (453, 190)), (346, 173)),
        ((24, 250), ((16, 104), (38, 46)), (177, 18)),
        ((299, 476), ((378, 472), (451, 365)), (420, 284)),
    ]:
        path = _curve(origin, *controls, end)
        draw.line(path, GOLD, 4)
        for i in range(4, 27, 6):
            x, y = path[i]
            dx, dy = path[i + 3][0] - x, path[i + 3][1] - y
            length = hypot(dx, dy)
            scale = max(13, min(length, 25)) / length
            for side in (-1, 1):
                tip = (
                    round(x + scale * (dx - side * dy)),
                    round(y + scale * (dy + side * dx)),
                )
                _leaf(draw, (x, y), tip, 5 if length < 12 else 9, dye.dark)
        _dot(draw, *origin, 7, LIGHT)
        _dot(draw, *end, 5, GOLD)
    for x, y, radius in [(53, 54, 43), (444, 455, 51), (431, 219, 43), (63, 437, 38)]:
        _rosette(draw, x, y, radius, 10, GOLD)
        _rosette(draw, x, y, radius * 2 // 3, 8, INK, pi / 8)
        _dot(draw, x, y, 8, dye.jewel)

    rim = []
    for segment in [
        ((412, 135), (433, 12), (221, -1), (120, 119)),
        ((120, 119), (-6, 258), (68, 453), (220, 453)),
        ((220, 453), (381, 453), (427, 306), (315, 224)),
        ((315, 224), (192, 133), (341, 49), (390, 136)),
        ((390, 136), (398, 153), (407, 153), (412, 135)),
    ]:
        rim.extend(_curve(*segment))
    draw.polygon(rim, INK)
    for width, color in [
        (40, dye.dark),
        (34, LIGHT),
        (29, BRONZE),
        (23, GOLD),
        (16, INK),
    ]:
        draw.line(rim, color, width, joint="curve")
    for x, y in rim[:99:2]:
        _dot(draw, x, y, 5, GOLD)
        _dot(draw, x, y, 2, LIGHT)
    _rosette(draw, 401, 137, 39, 10, GOLD)
    _rosette(draw, 401, 137, 25, 8, dye.jewel)
    _dot(draw, 401, 137, 8, LIGHT)
    for a, b in [
        ((129, 231), (226, 92)),
        ((177, 197), (157, 147)),
        ((208, 188), (237, 138)),
        ((226, 114), (283, 64)),
        ((217, 210), (251, 195)),
    ]:
        _leaf(draw, a, b, 22, dye.body)
        _leaf(draw, a, b, 9, GOLD)
    _rosette(draw, 183, 145, 28, 8, dye.jewel, pi / 8)
    for radius, color in [(131, GOLD), (126, BRONZE), (122, INK), (117, dye.dark)]:
        _dot(draw, 218, 299, radius, color)
    for i in range(48):
        theta = tau * i / 48
        _dot(
            draw, 218 + round(122 * cos(theta)), 299 + round(122 * sin(theta)), 3, LIGHT
        )
    for radius, petals, color, angle in [
        (116, 16, GOLD, 0),
        (98, 16, INK, 0),
        (83, 8, dye.glint, pi / 8),
        (65, 8, dye.body, pi / 8),
        (48, 8, GOLD, 0),
        (32, 8, dye.jewel, pi / 8),
    ]:
        _rosette(draw, 218, 299, radius, petals, color, angle)
    for i in range(16):
        theta = tau * i / 16
        _dot(draw, 218 + round(88 * cos(theta)), 299 + round(88 * sin(theta)), 3, LIGHT)
    _dot(draw, 218, 299, 11, LIGHT)
    _dot(draw, 218, 299, 6, dye.jewel)
    return panel


def _repeat(image, tile, box):
    left, top, right, bottom = box
    for y in range(top, bottom, tile.height):
        for x in range(left, right, tile.width):
            image.paste(tile, (x, y))


def _threads(image):
    # A fixed over-under repeat catches the light along the warp and weft.
    tile = Image.new("L", (128, 128))
    tile.putdata(
        [
            128
            + (3, -3, 1, -2)[x % 4]
            + (2, -2, 3, -4)[y % 4]
            + (3 if (x + 2 * y) % 8 < 3 else -1)
            + round(4 * sin(tau * x / 128))
            for y in range(128)
            for x in range(128)
        ]
    )
    weave = Image.new("L", image.size)
    _repeat(weave, tile, (0, 0, *image.size))
    return ImageChops.add(image, weave.convert("RGB"), offset=-128)


def cloth(palette, padding):
    """Lay out decoration using only the palette and the calendar's non-dates."""
    dye = DYES[palette]
    image = Image.new("RGB", (5120, 1920), INK)
    flowers = [_flower(dye, False), _flower(dye, True), _flower(dye, False, True)]
    for m in range(12):
        for d in range(31):
            choice = 2 if (m, d) in padding else (m + d) % 2
            image.paste(flowers[choice], (128 + 128 * d, 192 + 128 * m))
    rail, vine, border = _rail(dye), _vine(dye), _cartouche(dye)
    for x in (0, 64, 4992, 5056):
        _repeat(
            image, rail.transpose(Image.Transpose.ROTATE_90), (x, 192, x + 64, 1728)
        )
    for x in (4224, 4864):
        _repeat(
            image, vine.transpose(Image.Transpose.ROTATE_90), (x, 192, x + 128, 1728)
        )
    mango = _paisley(dye)
    for i in range(3):
        image.paste(ImageOps.mirror(mango) if i == 1 else mango, (4352, 192 + 512 * i))
    _repeat(image, vine, (0, 64, 5120, 192))
    _repeat(image, ImageOps.flip(vine), (0, 1728, 5120, 1856))
    _repeat(image, rail, (0, 0, 5120, 64))
    _repeat(image, rail, (0, 1856, 5120, 1920))
    _repeat(image, border, (4096, 192, 4224, 1728))
    _repeat(image, border, (128, 1728, 4096, 1856))
    image.paste(_cartouche(dye, header=True), (4096, 1728))
    return _threads(image)
