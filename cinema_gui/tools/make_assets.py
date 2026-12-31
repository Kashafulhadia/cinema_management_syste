"""Draws the PNG icons and chairs, and prepares the logo and backgrounds.

The PNG files are already in the assets folder, so the app does not need this script.
Run it only to change the pictures: python tools/make_assets.py
The original pictures in assets/theme and assets/posters are only read, never changed.
"""
import math
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ASSETS = Path(__file__).resolve().parent.parent / "assets"
THEME = ASSETS / "theme"
SIGN_IN = THEME / "save.png"
LINE, LIME, PINK, GREY = "#EADFFF", "#C7F464", "#FF4FA0", "#A99FB5"
UNIT = 16               # icons are designed on a 64 x 64 grid and drawn 16 times larger

BACKGROUNDS = {
    "login": "WhatsApp Image 2026-12-27 at 4.11.32 PM (1).jpeg",        # neon cinema seats
    "hall": "WhatsApp Image 2026-12-27 at 4.11.30 PM (2).jpeg",         # screen and seats
    "lounge": "WhatsApp Image 2026-12-27 at 4.11.30 PM (1).jpeg",       # purple lounge
    "lobby": "WhatsApp Image 2026-12-27 at 4.11.35 PM.jpeg",            # snack counter
    "tunnel": "WhatsApp Image 2026-12-27 at 4.11.35 PM (1).jpeg",       # neon tunnel
}


class Pen:
    """Draws rounded lines in grid units, so every icon has the same line style."""

    def __init__(self) -> None:
        self.image = Image.new("RGBA", (64 * UNIT, 64 * UNIT))
        self.draw = ImageDraw.Draw(self.image)

    def line(self, *points: tuple[float, float], color: str = LINE, width: float = 4) -> None:
        scaled = [(x * UNIT, y * UNIT) for x, y in points]
        self.draw.line(scaled, fill=color, width=int(width * UNIT), joint="curve")
        radius = width * UNIT / 2
        for x, y in scaled:
            self.draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

    def box(self, x1: float, y1: float, x2: float, y2: float, radius: float = 5, color: str = LINE) -> None:
        self.draw.rounded_rectangle([v * UNIT for v in (x1, y1, x2, y2)], radius * UNIT, outline=color,
                                    width=4 * UNIT)

    def circle(self, x: float, y: float, r: float, color: str = LINE, fill: bool = False) -> None:
        area = [v * UNIT for v in (x - r, y - r, x + r, y + r)]
        self.draw.ellipse(area, fill=color if fill else None, outline=color, width=4 * UNIT)

    def arc(self, x: float, y: float, r: float, start: int, end: int, color: str = LINE) -> None:
        self.draw.arc([v * UNIT for v in (x - r, y - r, x + r, y + r)], start, end, fill=color, width=4 * UNIT)


def home(p: Pen) -> None:
    p.line((8, 31), (32, 10), (56, 31))
    p.line((15, 29), (15, 53), (49, 53), (49, 29))
    p.line((32, 53), (32, 40), color=LIME, width=8)


def movies(p: Pen) -> None:
    p.box(8, 24, 56, 55)
    p.line((9, 23), (53, 10))
    for x in (18, 32, 46):
        p.line((x, 24), (x - 5, 34), color=LIME)


def showtimes(p: Pen) -> None:
    p.circle(32, 32, 24)
    p.line((32, 18), (32, 33), (42, 39), color=LIME)


def bookings(p: Pen) -> None:
    p.line((8, 27), (8, 16), (56, 16), (56, 27))
    p.line((8, 37), (8, 48), (56, 48), (56, 37))
    p.arc(8, 32, 7, 270, 90)
    p.arc(56, 32, 7, 90, 270)
    for y in (24, 32, 40):
        p.circle(38, y, 2, LIME, fill=True)


def cancel(p: Pen) -> None:
    p.circle(32, 32, 24)
    p.line((24, 24), (40, 40), color=PINK)
    p.line((40, 24), (24, 40), color=PINK)


def profile(p: Pen) -> None:
    p.circle(32, 21, 11, LIME)
    p.arc(32, 58, 21, 190, 350)


def settings(p: Pen) -> None:
    for step in range(8):
        a = math.radians(step * 45 + 22.5)
        p.line((32 + 19 * math.cos(a), 32 + 19 * math.sin(a)), (32 + 25 * math.cos(a), 32 + 25 * math.sin(a)),
               width=7)
    p.circle(32, 32, 19)
    p.circle(32, 32, 7, LIME)


def logout(p: Pen) -> None:
    p.line((34, 10), (12, 10), (12, 54), (34, 54))
    p.line((27, 32), (54, 32), color=LIME)
    p.line((44, 22), (54, 32), (44, 42), color=LIME)


def seat(p: Pen) -> None:
    p.box(18, 8, 46, 38, 8)
    p.line((10, 28), (10, 48), (54, 48), (54, 28), color=LIME)
    p.line((16, 48), (16, 56))
    p.line((48, 48), (48, 56))


def money(p: Pen) -> None:
    p.box(6, 16, 58, 48)
    p.circle(32, 32, 8, LIME)
    for x in (15, 49):
        p.circle(x, 32, 2, fill=True)


def card(p: Pen) -> None:
    p.box(6, 13, 58, 51, 7)
    p.line((8, 26), (56, 26), color=LIME, width=6)
    p.line((15, 40), (27, 40))


def wallet(p: Pen) -> None:
    p.box(18, 6, 46, 58, 6)
    p.line((29, 50), (35, 50))
    p.line((25, 29), (30, 35), (40, 22), color=LIME)


def popcorn(p: Pen) -> None:
    p.line((14, 28), (20, 57), (44, 57), (50, 28), (14, 28))
    p.line((27, 29), (29, 56), color=LIME)
    p.line((37, 29), (35, 56), color=LIME)
    for x, y, start, end in ((19, 21, 100, 320), (32, 15, 180, 360), (45, 21, 220, 80)):
        p.arc(x, y, 9, start, end, PINK)


def drink(p: Pen) -> None:
    p.line((16, 24), (21, 57), (43, 57), (48, 24))
    p.line((12, 22), (52, 22))
    p.line((33, 21), (37, 6), (47, 6), color=PINK)
    p.line((19, 38), (45, 38), color=LIME)


ICONS: tuple[Callable[[Pen], None], ...] = (home, movies, showtimes, bookings, cancel, profile, settings, logout,
                                            seat, money, card, wallet, popcorn, drink)
GLOWING = ("popcorn", "drink", "card", "wallet", "money")


def make_icons() -> None:
    for draw_icon in ICONS:
        pen = Pen()
        draw_icon(pen)
        image = pen.image.resize((256, 256), Image.Resampling.LANCZOS)
        if draw_icon.__name__ in GLOWING:
            image = Image.alpha_composite(image.filter(ImageFilter.GaussianBlur(9)), image)
        image.save(ASSETS / "icons" / f"{draw_icon.__name__}.png")


# ---------- cinema chairs, seen from behind like in a real hall ----------
CHAIRS = {"available": "#2FBF6B", "booked": "#E23650", "selected": "#FFC93C", "closed": "#6A5E7D"}


def shade(color: str, amount: float) -> tuple[int, int, int]:
    """Lighter for positive amounts, darker for negative ones."""
    target = 255 if amount > 0 else 0
    return tuple(int(c + (target - c) * abs(amount)) for c in Image.new("RGB", (1, 1), color).getpixel((0, 0)))


def make_chair(color: str) -> Image.Image:
    size = 1024
    image = Image.new("RGBA", (size, size))

    def part(area: tuple[int, int, int, int], radius: int, top: float, bottom: float) -> None:
        """A rounded block with a light-to-dark gradient."""
        mask = Image.new("L", (size, size))
        ImageDraw.Draw(mask).rounded_rectangle(area, radius, fill=255)
        height = area[3] - area[1]
        blend = Image.new("L", (size, size))
        blend.paste(Image.linear_gradient("L").resize((size, height)), (0, area[1]))
        colors = Image.composite(Image.new("RGB", (size, size), shade(color, bottom)),
                                 Image.new("RGB", (size, size), shade(color, top)), blend)
        image.paste(colors, (0, 0), mask)

    shadow = Image.new("RGBA", (size, size))
    ImageDraw.Draw(shadow).ellipse((60, 850, 964, 1010), fill=(4, 0, 14, 210))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(26)))
    part((400, 800, 624, 960), 30, -.75, -.85)                  # foot
    part((90, 700, 934, 880), 70, -.35, -.7)                    # seat
    for x in (36, 828):                                         # arm rests
        part((x, 470, x + 160, 900), 60, -.3, -.75)
        part((x, 450, x + 160, 540), 45, .3, -.15)
    part((150, 60, 874, 800), 150, -.45, -.8)                   # outer shell
    part((178, 84, 846, 750), 130, .22, -.22)                   # padded back
    part((240, 120, 784, 300), 85, .5, .02)                     # head rest
    draw = ImageDraw.Draw(image)
    draw.line((215, 640, 809, 640), fill=(*shade(color, -.55), 255), width=12)
    draw.arc((190, 92, 834, 380), 195, 345, fill=(*shade(color, .75), 255), width=14)
    return image.resize((256, 256), Image.Resampling.LANCZOS)


# ---------- logo and backgrounds ----------
def cut_out(box: tuple[int, int, int, int], gain: float = 1.5, darkest: int = 30) -> Image.Image:
    """Copy a bright part of the sign in picture and make the dark behind it transparent."""
    with Image.open(SIGN_IN) as photo:
        part = photo.convert("RGB").crop(box)
    red, green, blue = part.split()
    brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    alpha = brightest.point(lambda v: max(0, min(int((v - darkest) * gain), 255)))
    # Undo the mix with the dark background so the edges stay clean on any colour.
    channels = []
    for channel in part.split():
        pairs = zip(channel.tobytes(), alpha.tobytes())
        channels.append(Image.frombytes("L", part.size, bytes(min(255, c * 255 // a) if a else 0 for c, a in pairs)))
    return Image.merge("RGBA", (*channels, alpha))


def make_logo() -> None:
    """The logo, its two halves (the C and the name) and the small icons of the sign in form."""
    cut_out((235, 78, 635, 398)).save(ASSETS / "lockup.png")
    emblem = cut_out((334, 80, 560, 260), 2.4)
    ImageOps.pad(emblem, (512, 512), Image.Resampling.LANCZOS).save(ASSETS / "logo.png")
    cut_out((238, 260, 630, 352)).save(ASSETS / "wordmark.png")
    cut_out((148, 472, 186, 510), 2.6, 75).save(ASSETS / "icons" / "user.png")
    cut_out((148, 594, 186, 632), 2.6, 75).save(ASSETS / "icons" / "lock.png")
    for name, is_open in (("eye", True), ("eye_off", False)):
        big = Image.new("RGBA", (380, 380))
        draw = ImageDraw.Draw(big)
        draw.arc((35, 90, 345, 400), 212, 328, fill=GREY, width=26)
        draw.arc((35, -20, 345, 290), 32, 148, fill=GREY, width=26)
        draw.ellipse((145, 145, 235, 235), fill=GREY)
        if not is_open:
            draw.line((80, 70, 310, 300), fill=GREY, width=26)
        big.resize((76, 76), Image.Resampling.LANCZOS).save(ASSETS / "icons" / f"{name}.png")


def make_sign_in_background() -> None:
    """The sign in picture without its drawn logo and form, because the app draws working ones."""
    with Image.open(SIGN_IN) as photo:
        picture = photo.convert("RGB")
    # Rows of the picture without any drawing on them. The hole between two rows gets a mix of both.
    clean_rows = (70, 408, 541, 662, 880)
    result = picture.copy()
    for left, right, top, bottom in ((226, 642, 70, 408), (100, 746, 408, 880)):
        patch = Image.new("RGB", (right - left, bottom - top))
        for first, last in zip(clean_rows, clean_rows[1:]):
            if first < top or last > bottom:
                continue
            size = (right - left, last - first)
            upper, lower = (picture.crop((left, row - 2, right, row + 3)).resize((24, 1), Image.Resampling.BOX)
                            .resize(size, Image.Resampling.BICUBIC) for row in (first, last))
            patch.paste(Image.composite(lower, upper, Image.linear_gradient("L").resize(size)), (0, first - top))
        mask = Image.new("L", picture.size)
        ImageDraw.Draw(mask).rectangle((left + 5, top + 6, right - 5, bottom - 6), fill=255)
        layer = picture.copy()
        layer.paste(patch.filter(ImageFilter.GaussianBlur(8)), (left, top))
        result = Image.composite(layer, result, mask.filter(ImageFilter.GaussianBlur(5)))
    result.save(ASSETS / "backgrounds" / "sign_in.png", optimize=True)


def make_backgrounds() -> None:
    for name, source in BACKGROUNDS.items():
        with Image.open(THEME / source) as photo:
            copy = photo.convert("RGB")
        copy.thumbnail((1400, 1000), Image.Resampling.LANCZOS)
        copy.save(ASSETS / "backgrounds" / f"{name}.png", optimize=True)


def main() -> None:
    for folder in ("icons", "seats", "backgrounds"):
        (ASSETS / folder).mkdir(exist_ok=True)
    make_icons()
    for name, color in CHAIRS.items():
        make_chair(color).save(ASSETS / "seats" / f"{name}.png")
    make_logo()
    make_backgrounds()
    make_sign_in_background()


if __name__ == "__main__":
    main()
