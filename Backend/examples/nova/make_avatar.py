"""Draws the Nova logo (the same shapes as Frontend/public/favicon.svg) as nova-avatar.png:
the icon of the chat button on Nova's own site. The background is transparent: the chat button
puts it on the chat's own color (light or dark style). Run it again only if the logo changes.

    python examples/nova/make_avatar.py
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

SIZE = 256          # the saved image
SCALE = 4           # drawn larger, then reduced: smooth edges
CANVAS = SIZE * SCALE
LOGO = 0.62         # part of the circle the logo takes
STOPS = [(0.0, (0x42, 0x85, 0xF4)), (0.5, (0x9B, 0x72, 0xCB)), (1.0, (0xD9, 0x65, 0x70))]
OUT = Path(__file__).parent / "nova-avatar.png"


def to_px(x, y):
    """A point of the 40x40 logo -> canvas pixels, centered."""
    k = CANVAS * LOGO / 40
    off = CANVAS * (1 - LOGO) / 2
    return off + x * k, off + y * k


def rotate(x, y, degrees):
    a = math.radians(degrees)
    x, y = x - 20, y - 20
    return 20 + x * math.cos(a) - y * math.sin(a), 20 + x * math.sin(a) + y * math.cos(a)


def star(tip, ctrl, degrees=0):
    """The 4-ray star: quadratic curves tip -> tip, with control points near the center."""
    tips = [(20, 20 - tip), (20 + tip, 20), (20, 20 + tip), (20 - tip, 20)]
    ctrls = [(20 + ctrl, 20 - ctrl), (20 + ctrl, 20 + ctrl), (20 - ctrl, 20 + ctrl), (20 - ctrl, 20 - ctrl)]
    points = []
    for i in range(4):
        p0, c, p1 = tips[i], ctrls[i], tips[(i + 1) % 4]
        for s in range(40):
            t = s / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p1[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p1[1]
            points.append(to_px(*rotate(x, y, degrees)))
    return points


def gradient():
    """The logo's diagonal gradient, top-left blue -> bottom-right pink, across the logo's own box."""
    small = Image.new("RGB", (256, 256))
    px = small.load()
    for y in range(256):
        for x in range(256):
            t = (x + y) / 510
            for (t0, c0), (t1, c1) in zip(STOPS, STOPS[1:]):
                if t <= t1:
                    f = (t - t0) / (t1 - t0)
                    px[x, y] = tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))
                    break
    box = round(CANVAS * LOGO)
    full = Image.new("RGBA", (CANVAS, CANVAS))
    full.paste(small.resize((box, box), Image.BILINEAR), (round(CANVAS * (1 - LOGO) / 2),) * 2)
    return full


def layer(image, color, mask):
    """Paints `color` (an image or an RGB tuple) through `mask` (0-255 opacity) over `image`."""
    top = Image.new("RGBA", image.size, color if isinstance(color, tuple) else (0, 0, 0, 0))
    if not isinstance(color, tuple):
        top = color.copy()
    top.putalpha(mask)
    return Image.alpha_composite(image, top)


def main():
    image = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    color = gradient()

    # orbit ring: an ellipse 18x7 tilted -28 degrees, 2 units wide, 80% opaque
    def ellipse(rx, ry):
        return [to_px(*rotate(20 + rx * math.cos(a), 20 + ry * math.sin(a), -28))
                for a in (i / 720 * 2 * math.pi for i in range(720))]
    ring = Image.new("L", (CANVAS, CANVAS), 0)
    draw = ImageDraw.Draw(ring)
    draw.polygon(ellipse(19, 8), fill=204)
    draw.polygon(ellipse(17, 6), fill=0)
    image = layer(image, color, ring)

    # small diagonal rays (55% opaque), then the main rays
    rays = Image.new("L", (CANVAS, CANVAS), 0)
    ImageDraw.Draw(rays).polygon(star(11, 1.3, 45), fill=140)
    image = layer(image, color, rays)
    rays = Image.new("L", (CANVAS, CANVAS), 0)
    ImageDraw.Draw(rays).polygon(star(18, 1.8), fill=255)
    image = layer(image, color, rays)

    # glowing white core
    glow = Image.new("L", (CANVAS, CANVAS), 0)
    cx, cy = to_px(20, 20)
    r = 5 * CANVAS * LOGO / 40
    ImageDraw.Draw(glow).ellipse((cx - r, cy - r, cx + r, cy + r), fill=200)
    image = layer(image, (255, 255, 255), glow.filter(ImageFilter.GaussianBlur(r / 2)))
    r = 2 * CANVAS * LOGO / 40
    ImageDraw.Draw(image).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))

    image.resize((SIZE, SIZE), Image.LANCZOS).save(OUT, optimize=True)
    print(f"Saved {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
