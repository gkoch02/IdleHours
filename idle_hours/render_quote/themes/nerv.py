"""The ``nerv`` theme: a command centre's display, after *Neon Genesis Evangelion*.

Design notes: docs/themes.md § nerv
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .._paths import BARLOWCOND_BOLD, BARLOWCOND_SEMIBOLD, META_FONT_BOLD_CANDIDATES, YUJI_BOKU_REGULAR
from ..fonts import load_font
from ..furniture import _clock_hh_mm, fallback_title
from ..palette import SPECTRA6, SPECTRA6_PALETTE, gray_pixel_access, pixel_access, snap_image_to_palette
from ..primitives import wrap_quote_into_masks
from ..spec import FrameSpec
from ..text import draw_tracked, tracked_width

_NERV_BAND = (30, 18, 770, 42)
_NERV_COLUMN_X, _NERV_COLUMN_W = 30, 180
_NERV_COMB_ORIGIN = (30, 226)
_NERV_CELL_W = 40
_NERV_BARS = (30, 366, 204, 382)
_NERV_PANE = (226, 58, 770, 392)
_NERV_QUOTE_RECT = (250, 92, 748, 378)
_NERV_BYLINE = (30, 404, 770, 452)
_NERV_SCENE: dict = {}


def _nerv_cond(size: int, *, semibold: bool = False):
    return load_font([BARLOWCOND_SEMIBOLD if semibold else BARLOWCOND_BOLD, *META_FONT_BOLD_CANDIDATES], size=size)


def _nerv_kanji(size: int):
    return load_font([YUJI_BOKU_REGULAR, *META_FONT_BOLD_CANDIDATES], size=size)


def _nerv_status_rect(index: int) -> tuple[int, int, int, int]:
    top = 58 + index * 48
    return (_NERV_COLUMN_X, top, _NERV_COLUMN_X + _NERV_COLUMN_W, top + 42)


def _nerv_cell_centre(index: int) -> tuple[float, float]:
    """A comb cell's centre, in reading order: three rows of four regular
    hexagons, a point at the top, the middle row half a cell to the right."""
    row, column = divmod(index, 4)
    radius = _NERV_CELL_W / math.sqrt(3)
    x = _NERV_COMB_ORIGIN[0] + _NERV_CELL_W / 2 + column * _NERV_CELL_W + (_NERV_CELL_W / 2 if row == 1 else 0)
    return x, _NERV_COMB_ORIGIN[1] + radius + row * radius * 1.5


def _nerv_hour_cell(hour12: int) -> int:
    """The cell lit for an hour: one first, twelve last."""
    return (hour12 + 11) % 12


def _nerv_bars_lit(minute: int) -> int:
    """One bar to five minutes: none on the hour, eleven at :55."""
    return min(11, max(0, minute) // 5)


def _nerv_hexagon(centre: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    cx, cy = centre
    return [(cx + radius * math.cos(math.radians(60 * k - 90)), cy + radius * math.sin(math.radians(60 * k - 90)))
            for k in range(6)]


def _nerv_mask(paint) -> Image.Image:
    mask = Image.new("L", (800, 480), 0)
    paint(ImageDraw.Draw(mask))
    return mask


def _nerv_paint_solid(image: Image.Image, paint, ink) -> None:
    """Whatever ``paint`` draws on a mask, in one ink with hard edges."""
    mask = _nerv_mask(paint).point(lambda v: 255 if v > 127 else 0)
    image.paste(ink, (0, 0), mask)
    mask.close()


def _nerv_paint_text(image: Image.Image, xy, text: str, font, ink, *, tracking: float = 0.0, anchor_right: bool = False) -> float:
    """A run of lettering in one ink, hard-edged; returns its width."""
    width = tracked_width(ImageDraw.Draw(image), text, font, tracking=tracking)
    _nerv_paint_solid(image, lambda d: draw_tracked(d, xy, text, font, 255, tracking=tracking, anchor_right=anchor_right), ink)
    return width


def _nerv_paint_label(image: Image.Image, xy, kanji: str, text: str, ink, *, size: int = 14) -> None:
    """A caption in both languages, as the display sets them: the kanji
    large, its condensed caps small beside it, on one baseline. ``xy`` is the
    top left of the caps."""
    big = size + 4
    width = _nerv_paint_text(image, (xy[0], xy[1] - 5), kanji, _nerv_kanji(big), ink)
    _nerv_paint_text(image, (xy[0] + width + 6, xy[1]), text, _nerv_cond(size), ink, tracking=1.5)


# MARK: the ground


def _nerv_scene() -> Image.Image:
    """Black glass with a faint honeycomb: red hairlines, every other pixel.
    Painted once per process."""
    cached = _NERV_SCENE.get("ground")
    if cached is not None:
        return cached
    lines = Image.new("L", (800, 480), 0)
    draw = ImageDraw.Draw(lines)
    radius = 17.0
    width = radius * math.sqrt(3)
    row, y = 0, -radius
    while y < 480 + radius:
        x = -width + (0 if row % 2 == 0 else width / 2)
        while x < 800 + width:
            corners = _nerv_hexagon((x, y), radius)
            draw.line([*corners, corners[0]], fill=255, width=1)
            x += width
        y += radius * 1.5
        row += 1
    image = Image.new("RGB", (800, 480), SPECTRA6["black"])
    px, lp = pixel_access(image), gray_pixel_access(lines)
    red = SPECTRA6["red"]
    for y in range(480):
        for x in range(800):
            if lp[x, y] > 127 and (x + y) % 2 == 0:
                px[x, y] = red
    lines.close()
    _NERV_SCENE["ground"] = image
    return image


# MARK: the furniture


def _nerv_paint_band(image: Image.Image) -> None:
    """The header band: solid yellow, its lettering black."""
    x0, y0, x1, y1 = _NERV_BAND
    black = SPECTRA6["black"]
    ImageDraw.Draw(image).rectangle((x0, y0, x1 - 1, y1 - 1), fill=SPECTRA6["yellow"])
    _nerv_paint_label(image, (x0 + 10, y0 + 2), "時刻照合", "TEMPORAL REFERENCE", black, size=17)
    _nerv_paint_text(image, (x1 - 10, y0 + 2), "LITERARY CLOCK", _nerv_cond(17), black, tracking=1.4, anchor_right=True)


def _nerv_paint_status(image: Image.Image, quote_row: dict) -> None:
    """Three cells: the source, the line, and the state in a box of its own
    colour."""
    yellow, white, black = SPECTRA6["yellow"], SPECTRA6["white"], SPECTRA6["black"]
    source = str(quote_row.get("source_id") or "").strip()
    line = quote_row.get("line_number")
    cells = (
        ("SOURCE", "出典", f"PG {source}" if source else "--"),
        ("RECORD", "記録", f"L {int(line):06d}" if isinstance(line, int) and line >= 0 else "--"),
        ("STATUS", "状態", "NORMAL"),
    )
    draw = ImageDraw.Draw(image)
    for i, (caption, kanji, value) in enumerate(cells):
        x0, y0, x1, y1 = _nerv_status_rect(i)
        draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=black, outline=yellow, width=1)
        _nerv_paint_text(image, (x0 + 7, y0 + 8), kanji, _nerv_kanji(22), yellow)
        left = x0 + 60
        _nerv_paint_text(image, (left, y0 + 3), caption, _nerv_cond(14), yellow, tracking=1.5)
        _nerv_paint_text(image, (x1 - 7, y0 + 3), f"0{i + 1}", _nerv_cond(14), yellow, anchor_right=True)
        if i == 2:
            box = (left, y0 + 21, x1 - 8, y1 - 5)
            draw.rectangle(box, fill=SPECTRA6["green"])
            font = _nerv_cond(16)
            width = tracked_width(draw, value, font, tracking=2)
            _nerv_paint_text(image, ((box[0] + box[2] - width) / 2, box[1] - 2), value, font, white, tracking=2)
        else:
            font = _nerv_cond(21)
            while len(value) > 2 and tracked_width(draw, value, font, tracking=1) > x1 - left - 7:
                value = value[:-2] + "…"
            _nerv_paint_text(image, (left, y0 + 18), value, font, yellow, tracking=1)


def _nerv_paint_comb(image: Image.Image, hour12: int) -> None:
    """The hour comb: twelve cells, the hour's lit solid."""
    yellow, black = SPECTRA6["yellow"], SPECTRA6["black"]
    _nerv_paint_label(image, (_NERV_COLUMN_X, 205), "時", "HOUR", yellow)
    draw = ImageDraw.Draw(image)
    radius = _NERV_CELL_W / math.sqrt(3) - 1
    lit = _nerv_hour_cell(hour12)
    for cell in range(12):
        centre = _nerv_cell_centre(cell)
        corners = _nerv_hexagon(centre, radius)
        on = cell == lit
        if on:
            draw.polygon(corners, fill=yellow)
        else:
            draw.polygon(corners, fill=black)
        _nerv_paint_solid(image, lambda d, corners=corners, on=on: d.line([*corners, corners[0]], fill=255, width=2 if on else 1), yellow)
        font = _nerv_cond(19 if on else 16)
        label = f"{cell + 1:02d}"
        width = draw.textlength(label, font=font)
        _nerv_paint_text(image, (centre[0] - width / 2, centre[1] - (12 if on else 10)), label, font, black if on else yellow)


def _nerv_paint_bars(image: Image.Image, minute: int) -> None:
    """The minute bars: leaning, lit up to the minute, the rest outlined."""
    yellow = SPECTRA6["yellow"]
    _nerv_paint_label(image, (_NERV_COLUMN_X, 346), "分", "MINUTE", yellow)
    x0, y0, x1, y1 = _NERV_BARS
    count, gap = 12, 3
    width = (x1 - x0 - gap * (count - 1)) / count
    lean = (y1 - y0) * 0.35
    shown = _nerv_bars_lit(minute)
    for k in range(count):
        x = x0 + k * (width + gap)
        bar = [(x, y1), (x + lean, y0), (x + width + lean, y0), (x + width, y1)]
        if k < shown:
            _nerv_paint_solid(image, lambda d, bar=bar: d.polygon(bar, fill=255), yellow)
        else:
            _nerv_paint_solid(image, lambda d, bar=bar: d.line([*bar, bar[0]], fill=255, width=1), yellow)


def _nerv_paint_pane(image: Image.Image) -> None:
    """The quote's pane: its frame and its tab."""
    x0, y0, x1, y1 = _NERV_PANE
    draw = ImageDraw.Draw(image)
    draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=SPECTRA6["black"], outline=SPECTRA6["yellow"], width=2)
    draw.rectangle((x0, y0, x0 + 138, y0 + 22), fill=SPECTRA6["yellow"])
    _nerv_paint_label(image, (x0 + 8, y0 + 4), "引用", "QUOTATION", SPECTRA6["black"])


def _nerv_paint_words(image: Image.Image, quote_row: dict) -> None:
    """The quote, set like a title card: white, the phrase in yellow."""
    draw = ImageDraw.Draw(image)
    prose, hot, _ = wrap_quote_into_masks(draw, image.size, quote_row, _NERV_QUOTE_RECT, theme="nerv",
                                          font_max=42, font_min=16, line_height_mult=1.22, align="left")
    for mask, ink in ((prose, SPECTRA6["white"]), (hot, SPECTRA6["yellow"])):
        hard = mask.point(lambda v: 255 if v > 127 else 0)
        image.paste(ink, (0, 0), hard)
        hard.close()
        mask.close()


def _nerv_paint_byline(image: Image.Image, quote_row: dict) -> None:
    """The author and the title in a bar, warning stripes at both ends."""
    x0, y0, x1, y1 = _NERV_BYLINE
    yellow, white, red, black = SPECTRA6["yellow"], SPECTRA6["white"], SPECTRA6["red"], SPECTRA6["black"]
    draw = ImageDraw.Draw(image)
    draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=black, outline=yellow, width=1)
    height = y1 - y0
    for left in (x0 + 1, x1 - 31):
        stripes = Image.new("L", (30, height - 2), 0)
        sd = ImageDraw.Draw(stripes)
        x = -height
        while x < 30:
            sd.polygon([(x, height), (x + height * 0.6, 0), (x + height * 0.6 + 8, 0), (x + 8, height)], fill=255)
            x += 16
        hard = stripes.point(lambda v: 255 if v > 127 else 0)
        image.paste(red, (left, y0 + 1), hard)
        hard.close()
        stripes.close()

    author = (quote_row.get("author") or "").strip().upper()
    title = ((quote_row.get("title") or "").strip() or (fallback_title(quote_row) or "").strip()).upper()

    def fit(text: str, font, max_w: int) -> str:
        while len(text) > 2 and tracked_width(draw, text, font, tracking=1) > max_w:
            text = text[:-2].rstrip(" ,.;:") + "…"
        return text

    left, split = x0 + 44, x0 + 330
    if author:
        _nerv_paint_label(image, (left, y0 + 5), "著者", "AUTHOR", yellow)
        font = _nerv_cond(22)
        _nerv_paint_text(image, (left, y0 + 21), fit(author, font, 270), font, white, tracking=1)
    if title:
        x = split if author else left
        _nerv_paint_label(image, (x, y0 + 5), "題名", "TITLE", yellow)
        font = _nerv_cond(22, semibold=True)
        _nerv_paint_text(image, (x, y0 + 21), fit(title, font, 370 if author else 640), font, white, tracking=1)


# MARK: the screen


def render_nerv_frame(time_str: str, quote_row: dict, width: int, height: int) -> Image.Image:
    """The display: the hour a lit cell in the comb, the minute its bars, the
    quote in its pane (see docs/themes.md)."""
    hour, minute = _clock_hh_mm(time_str)
    image = _nerv_scene().copy()
    _nerv_paint_band(image)
    _nerv_paint_status(image, quote_row)
    _nerv_paint_comb(image, hour % 12 or 12)
    _nerv_paint_bars(image, minute)
    _nerv_paint_pane(image)
    _nerv_paint_words(image, quote_row)
    _nerv_paint_byline(image, quote_row)
    image = snap_image_to_palette(image, SPECTRA6_PALETTE)
    if (width, height) != (800, 480):
        image = image.resize((width, height), Image.Resampling.NEAREST)
    return image


SPEC = FrameSpec(themes=("nerv",), render=render_nerv_frame)
