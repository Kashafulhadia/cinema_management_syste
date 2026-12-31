"""Loads the pictures in the assets folder and builds the banners, cinema hall and tickets."""
import logging
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from ..config import APP_NAME, ASSETS_DIR, POSTER_DIR
from ..models import Booking, Movie, format_date, format_time, money
from . import theme

CARD_SIZE = (360, 540)       # posters on the movie cards, in pixels
SMOOTH = Image.Resampling.LANCZOS


@lru_cache(maxsize=64)
def load(path: Path) -> Image.Image | None:
    """Open a picture, or return None when it is missing or damaged."""
    try:
        with Image.open(path) as picture:
            return picture.convert("RGBA")
    except (OSError, ValueError):
        logging.warning("Picture could not be loaded: %s", path)
        return None


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        font = ImageFont.truetype("bahnschrift.ttf", size)
        font.set_variation_by_name("Bold Condensed")
        return font
    except OSError:                     # the font only exists on Windows
        return ImageFont.load_default(size)


# ---------- small pictures ----------
def icon(name: str, size: int = 20) -> ctk.CTkImage:
    return ctk.CTkImage(load(ASSETS_DIR / "icons" / f"{name}.png") or Image.new("RGBA", (8, 8)),
                        size=(size, size))


def logo(size: int, brightness: float = 1.0) -> ctk.CTkImage:
    picture = load(ASSETS_DIR / "logo.png") or Image.new("RGBA", (8, 8))
    if brightness < 1:
        picture = picture.copy()
        picture.putalpha(picture.getchannel("A").point(lambda v: int(v * brightness)))
    return ctk.CTkImage(picture, size=(size, size))


def wordmark(width: int) -> ctk.CTkImage:
    """The CINEORA name with the film reel."""
    picture = load(ASSETS_DIR / "wordmark.png") or Image.new("RGBA", (8, 2))
    return ctk.CTkImage(picture, size=(width, width * picture.height // picture.width))


@lru_cache(maxsize=128)
def chair(status: str, size: int) -> Image.Image:
    """status is available, booked, selected or closed."""
    picture = load(ASSETS_DIR / "seats" / f"{status}.png")
    if picture is None:
        color = getattr(theme, f"SEAT_{status.upper()}")
        return ImageOps.expand(Image.new("RGBA", (max(size - 4, 1),) * 2, color), 2, (0, 0, 0, 0))
    return picture.resize((size, size), SMOOTH)


# ---------- backgrounds ----------
def fade_mask(width: int, height: int, start: float, end: float) -> Image.Image:
    """Invisible on the left of start, fully visible on the right of end (both 0 to 1)."""
    mask = Image.new("L", (width, height), 255)
    x1, x2 = int(width * start), max(int(width * end), int(width * start) + 1)
    mask.paste(0, (0, 0, x1, height))
    mask.paste(Image.linear_gradient("L").rotate(90).resize((x2 - x1, height)), (x1, 0))
    return mask


@lru_cache(maxsize=12)
def background(name: str, width: int, height: int, start: float = 0.0, end: float = .7) -> Image.Image:
    """A photo that fades into the background colour on the left, where text goes."""
    image = Image.new("RGB", (width, height), theme.BACKGROUND)
    photo = load(ASSETS_DIR / "backgrounds" / f"{name}.png")
    if photo:
        photo = ImageOps.fit(photo.convert("RGB"), (width, height), SMOOTH, centering=(.5, .7))
        image.paste(photo, mask=fade_mask(width, height, start, end))
    return image


# ---------- posters ----------
def _poster_file(movie: Movie) -> Image.Image | None:
    return load(POSTER_DIR / movie.poster) if movie.poster else None


def _soft_copy(picture: Image.Image, width: int, height: int) -> Image.Image:
    """The poster enlarged, blurred and darkened, used behind the sharp poster."""
    small = ImageOps.fit(picture.convert("RGB"), (max(width // 6, 1), max(height // 6, 1)))
    soft = small.filter(ImageFilter.GaussianBlur(4)).resize((width, height), Image.Resampling.BICUBIC)
    return Image.blend(soft, Image.new("RGB", (width, height), theme.BACKGROUND), .7)


@lru_cache(maxsize=96)
def poster(movie: Movie, width: int, height: int) -> Image.Image:
    """The whole poster at its own shape. A blurred copy fills any space around it."""
    picture = _poster_file(movie)
    if picture is None:
        return _title_card(movie.title, width, height)
    image = _soft_copy(picture, width, height)
    sharp = ImageOps.contain(picture, (width, height), SMOOTH)
    image.paste(sharp, ((width - sharp.width) // 2, (height - sharp.height) // 2), sharp)
    return image


def _title_card(title: str, width: int, height: int) -> Image.Image:
    """Shown when a movie has no poster or its file cannot be opened."""
    image = Image.new("RGB", (width, height), theme.RAISED)
    mark = load(ASSETS_DIR / "logo.png")
    if mark:
        mark = mark.resize((width * 2 // 3,) * 2, SMOOTH)
        image.paste(mark, (width // 6, height // 8), mark)
    draw = ImageDraw.Draw(image)
    font = load_font(max(width // 9, 10))
    lines: list[str] = []
    for word in title.split():
        joined = f"{lines[-1]} {word}" if lines else word
        if lines and draw.textlength(joined, font=font) <= width * .85:
            lines[-1] = joined
        else:
            lines.append(word)
    draw.multiline_text((width / 2, height * .78), "\n".join(lines), font=font, fill=theme.TEXT, anchor="mm",
                        align="center")
    return image


@lru_cache(maxsize=8)
def featured(movie: Movie, width: int, height: int) -> Image.Image:
    """The dashboard banner: a soft copy of the poster with the sharp poster on the right."""
    image = Image.new("RGB", (width, height), theme.BACKGROUND)
    picture = _poster_file(movie)
    if picture:
        image.paste(_soft_copy(picture, width, height), mask=fade_mask(width, height, .1, .8))
    sharp = (ImageOps.contain(picture, (width // 2, height), SMOOTH) if picture
             else _title_card(movie.title, height * 2 // 3, height))
    image.paste(sharp, (width - sharp.width - width // 16, (height - sharp.height) // 2))
    return image


def screen_picture(movie: Movie) -> Image.Image:
    """The poster for the big screen of the 3D hall, 1200 pixels wide."""
    picture = _poster_file(movie) or _title_card(movie.title, 800, 1200)
    picture = picture.convert("RGB")
    return picture.resize((1200, 1200 * picture.height // picture.width), SMOOTH)


def row_colors(image: Image.Image, count: int) -> list[tuple[float, ...]]:
    """The average colour of the picture at several heights, from top to bottom, as numbers from 0 to 1."""
    column = image.resize((1, count), Image.Resampling.BOX)
    return [tuple(value / 255 for value in column.getpixel((0, row))) for row in range(count)]


# ---------- the cinema hall behind the seats ----------
@dataclass(frozen=True)
class RowFloor:
    """Where the floor of one row of seats is drawn."""
    top: int
    bottom: int
    half_width: int
    is_vip: bool


def hall(movie: Movie, width: int, height: int, rows: tuple[RowFloor, ...]) -> Image.Image:
    """A dark hall in perspective, with the movie on its screen and one step for every row."""
    middle = width // 2
    image = Image.new("RGB", (width, height), "#0B001F")
    draw = ImageDraw.Draw(image)
    far, wall_top, wall_bottom = int(width * .36), int(height * .03), int(height * .28)
    for side in (-1, 1):                                    # side walls with neon strips
        edge, corner = middle + side * width // 2, middle + side * far
        draw.polygon([(edge, 0), (corner, wall_top), (corner, wall_bottom), (edge, height)], fill="#1C0745")
    glow = Image.new("RGB", (width, height))
    neon = ImageDraw.Draw(glow)
    for side, color in ((-1, "#8FE04A"), (1, "#B14BFF")):
        for step in (.12, .4, .8):
            x = middle + side * int(far + (width / 2 - far) * step)
            y1 = int(wall_top * (1 - step) + height * .03)
            y2 = int(wall_bottom + (height * .9 - wall_bottom) * step)
            neon.line((x, y1, x, y2), fill=color, width=max(2, int(2 + 4 * step)))

    # The screen shows the movie and lights up the room.
    half, top, bottom = int(width * .31), int(height * .035), int(height * .235)
    screen_size = (half * 2, bottom - top)
    picture = _poster_file(movie)
    still = Image.new("RGB", screen_size, theme.ACCENT)
    if picture:
        still = Image.blend(_soft_copy(picture, *screen_size), ImageOps.fit(picture.convert("RGB"), screen_size),
                            .35)
    neon.rectangle((middle - half, top, middle + half, bottom), fill="#C9B6FF")
    soft = glow.resize((max(width // 8, 1), max(height // 8, 1))).filter(ImageFilter.GaussianBlur(4))
    image = Image.composite(Image.new("RGB", (width, height), "#D9C6FF"), image,
                            soft.resize((width, height)).convert("L").point(lambda v: v // 4))
    image.paste(glow, mask=glow.convert("L").point(lambda v: min(v * 2, 255)))
    image.paste(still, (middle - half, top))
    draw = ImageDraw.Draw(image)
    font = load_font(max(int(height * .055), 10))
    draw.text((middle + 2, (top + bottom) // 2 + 2), movie.title, font=font, fill="#000000", anchor="mm")
    draw.text((middle, (top + bottom) // 2), movie.title, font=font, fill="#FFFFFF", anchor="mm")
    draw.rectangle((middle - half, top, middle + half, bottom), outline="#F3EAFF", width=3)

    for number, row in enumerate(rows):                     # one step of the floor for every row
        back = int(row.half_width * .96)
        draw.polygon([(middle - back, row.top), (middle + back, row.top),
                      (middle + row.half_width, row.bottom), (middle - row.half_width, row.bottom)],
                     fill="#2B0F5C" if number % 2 else "#240B4F")
        draw.line((middle - row.half_width, row.bottom, middle + row.half_width, row.bottom),
                  fill=theme.PINK if row.is_vip else theme.ACCENT, width=2)
    return image


# ---------- digital ticket ----------
def ticket(booking: Booking) -> Image.Image:
    """The booking as a ticket with a tear-off stub."""
    width, height, tear = 1200, 460, 880
    label_color = "#C9B6E8"
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), 26, fill=theme.RAISED)
    draw.rounded_rectangle((tear, 0, width - 1, height - 1), 26, fill=theme.PRIMARY)
    draw.rectangle((tear, 0, tear + 40, height), fill=theme.PRIMARY)
    art = poster(booking.show.movie, 270, 405)
    corners = Image.new("L", art.size)
    ImageDraw.Draw(corners).rounded_rectangle((0, 0, 269, 404), 14, fill=255)
    image.paste(art, (28, 28), corners)

    def field(x: int, y: int, label: str, value: str, room: int, size: int = 36, ink: str = theme.TEXT,
              faded: str = label_color) -> None:
        draw.text((x, y), label, font=load_font(22), fill=faded)
        while size > 14 and draw.textlength(value, font=load_font(size)) > room:
            size -= 2
        draw.text((x, y + 26), value, font=load_font(size), fill=ink)

    show, left, right = booking.show, 330, 640
    draw.text((left, 30), APP_NAME, font=load_font(28), fill=theme.PRIMARY)
    title_size = 64
    while title_size > 20 and draw.textlength(show.movie.title, font=load_font(title_size)) > 530:
        title_size -= 2
    draw.text((left, 66), show.movie.title, font=load_font(title_size), fill=theme.TEXT)
    field(left, 164, "Date", format_date(show.starts_at), 290)
    field(right, 164, "Time", format_time(show.starts_at), 215)
    field(left, 256, "Hall", show.hall.name, 290)
    field(right, 256, "Total", money(booking.total), 215)
    field(left, 348, "Seats", booking.seats_text, 290)
    field(right, 348, "Payment", booking.payment or "Not recorded", 215)

    for y in range(34, height - 24, 22):
        draw.ellipse((tear - 5, y - 5, tear + 5, y + 5), fill=theme.BACKGROUND)
    for y in (0, height):
        draw.ellipse((tear - 26, y - 26, tear + 26, y + 26), fill=(0, 0, 0, 0))
    ink, faded = theme.BACKGROUND, "#4A5F1C"
    field(925, 40, "Booking ID", booking.code, 240, 50, ink, faded)
    field(925, 142, "Name", booking.user.full_name, 240, 32, ink, faded)
    if not booking.is_active:           # no barcode, so it cannot be used at the entrance
        stamp = Image.new("RGBA", (620, 150), (16, 0, 43, 215))
        pen = ImageDraw.Draw(stamp)
        pen.rectangle((4, 4, 615, 145), outline=theme.DANGER_HOVER, width=9)
        pen.text((310, 78), "CANCELLED", font=load_font(120), fill=theme.DANGER_HOVER, anchor="mm")
        stamp = stamp.rotate(12, expand=True, resample=Image.Resampling.BICUBIC)
        image.alpha_composite(stamp, (270, 110))
        return image
    rng, x = random.Random(booking.id), 925
    while x < 1155:
        bar = rng.choice((3, 3, 5, 8))
        draw.rectangle((x, 250, min(x + bar, 1158), 410), fill=ink)
        x += bar + rng.choice((3, 4, 7))
    return image
