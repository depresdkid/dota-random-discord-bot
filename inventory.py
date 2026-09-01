from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from randomizer import DATA_DIR, Build, Hero, Item

ICONS_DIR = DATA_DIR / "icons"
HEROES_DIR = DATA_DIR / "heroes"
FONTS_DIR = DATA_DIR / "fonts"

SCALE = 3
SLOT_SIZE = (88 * SCALE, 64 * SCALE)
GAP = 5 * SCALE
PAD = 7 * SCALE
RADIUS = 4 * SCALE
BORDER_WIDTH = 2 * SCALE

BG = (16, 14, 12, 255)
SLOT_BG = (28, 24, 20, 255)
SLOT_BORDER = (78, 70, 56, 255)
MISSING = (48, 42, 36, 255)
TEXT = (236, 228, 214, 255)
TEXT_MUTED = (168, 156, 138, 255)
ROW_LINE = (42, 36, 30, 255)


def _load_icon(item: Item) -> Image.Image:
    path = ICONS_DIR / f"{item.key}.png"
    if not path.is_file():
        return Image.new("RGBA", (88, 64), MISSING)
    return Image.open(path).convert("RGBA")


def _slot_image(item: Item, slot_size: tuple[int, int]) -> Image.Image:
    canvas = Image.new("RGBA", slot_size, SLOT_BG)
    icon = _load_icon(item).resize(slot_size, Image.Resampling.NEAREST)
    canvas.paste(icon, (0, 0), icon)
    border = max(2, slot_size[1] // 32)
    radius = max(4, slot_size[1] // 16)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [1, 1, slot_size[0] - 2, slot_size[1] - 2],
        radius=radius,
        outline=SLOT_BORDER,
        width=border,
    )
    return canvas


def _inventory_row(items: list[Item], slot_size: tuple[int, int], gap: int) -> Image.Image:
    width = len(items) * slot_size[0] + (len(items) - 1) * gap
    row = Image.new("RGBA", (width, slot_size[1]), BG)
    x = 0
    for item in items:
        slot = _slot_image(item, slot_size)
        row.paste(slot, (x, 0), slot)
        x += slot_size[0] + gap
    return row


def render_inventory(items: list[Item]) -> BytesIO:
    if not items:
        raise ValueError("Нет предметов для инвентаря")

    row = _inventory_row(items, SLOT_SIZE, GAP)
    canvas = Image.new("RGBA", (row.width + PAD * 2, row.height + PAD * 2), BG)
    canvas.paste(row, (PAD, PAD), row)
    return _to_png(canvas)


def _load_hero(hero: Hero, height: int) -> Image.Image:
    path = HEROES_DIR / f"{hero.key}.png"
    if not path.is_file():
        width = int(height * 256 / 144)
        return Image.new("RGBA", (width, height), MISSING)
    image = Image.open(path).convert("RGBA")
    width = max(1, round(image.width * height / image.height))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS_DIR / name), size)


def _fit_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> str:
    if font.getlength(text) <= max_width:
        return text
    ellipsis = "…"
    trimmed = text
    while trimmed and font.getlength(trimmed + ellipsis) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + ellipsis) if trimmed else ellipsis


def render_party(players: list[tuple[str, Build]]) -> BytesIO:
    if not players:
        raise ValueError("Нет игроков для драфта")

    scale = 2
    slot_size = (88 * scale, 64 * scale)
    gap = 5 * scale
    pad = 10 * scale
    name_width = 250
    inner_gap = 12 * scale

    name_font = _font("DejaVuSans-Bold.ttf", 22)
    hero_font = _font("DejaVuSans.ttf", 16)

    inventories = [_inventory_row(build.slots, slot_size, gap) for _, build in players]
    portraits = [_load_hero(build.hero, slot_size[1]) for _, build in players]
    portrait_width = max(image.width for image in portraits)

    row_height = slot_size[1]
    width = pad * 2 + name_width + inner_gap + portrait_width + inner_gap + inventories[0].width
    height = pad * 2 + len(players) * row_height + (len(players) - 1) * gap
    canvas = Image.new("RGBA", (width, height), BG)
    draw = ImageDraw.Draw(canvas)

    y = pad
    for index, ((name, build), portrait, inventory) in enumerate(
        zip(players, portraits, inventories)
    ):
        if index:
            line_y = y - gap // 2
            draw.line([(pad, line_y), (width - pad, line_y)], fill=ROW_LINE, width=1)

        text_x = pad
        fitted_name = _fit_text(name, name_font, name_width)
        fitted_hero = _fit_text(build.hero.name, hero_font, name_width)
        name_box = name_font.getbbox(fitted_name)
        hero_box = hero_font.getbbox(fitted_hero)
        name_h = name_box[3] - name_box[1]
        hero_h = hero_box[3] - hero_box[1]
        block_h = name_h + 6 + hero_h
        text_y = y + (row_height - block_h) // 2
        draw.text((text_x, text_y), fitted_name, font=name_font, fill=TEXT)
        draw.text((text_x, text_y + name_h + 6), fitted_hero, font=hero_font, fill=TEXT_MUTED)

        portrait_x = pad + name_width + inner_gap + (portrait_width - portrait.width)
        canvas.paste(portrait, (portrait_x, y), portrait)

        inv_x = pad + name_width + inner_gap + portrait_width + inner_gap
        canvas.paste(inventory, (inv_x, y), inventory)
        y += row_height + gap

    return _to_png(canvas)


def _to_png(canvas: Image.Image) -> BytesIO:
    buffer = BytesIO()
    canvas.convert("RGB").save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    return buffer
