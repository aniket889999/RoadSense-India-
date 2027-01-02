"""Seeded synthetic Indian number plate crops for recognizer training.

The same seed, Pillow version and font give the same pixels. Synthetic images are for training
only and results on them are never reported as real accuracy. Series letters skip I and O.
"""
from __future__ import annotations

import io
import random
from dataclasses import dataclass
from typing import Optional

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from src.anpr.validation import STATE_UT_CODES

SERIES_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
STYLES = {"private": ((245, 245, 240), (15, 15, 15)), "commercial": ((240, 196, 20), (15, 15, 15))}


@dataclass(frozen=True)
class SyntheticPlate:
    image: Image.Image
    text: str    # normalised label
    layout: str  # single_line or two_line
    style: str


def random_registration(rng: random.Random) -> tuple[str, str, str, str]:
    state = rng.choice(sorted(STATE_UT_CODES))
    office = f"{rng.randint(1, 99):02d}"
    series = "".join(rng.choice(SERIES_LETTERS) for _ in range(rng.choice((1, 2, 2, 3))))
    number = f"{rng.randint(1, 9999):04d}"
    return state, office, series, number


def _font(size: int, font_path: Optional[str]):
    return ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default(size=size)


def _draw_plate(lines: list[str], style: str, rng: random.Random, font_path: Optional[str]) -> Image.Image:
    background, ink = STYLES[style]
    width, height = (520, 120) if len(lines) == 1 else (340, 200)
    plate = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(plate)
    draw.rounded_rectangle((4, 4, width - 5, height - 5), radius=12, outline=ink, width=4)
    strip = 48
    draw.rectangle((10, 10, 10 + strip, height - 11), fill=(30, 70, 170))
    draw.text((10 + strip / 2, height - 30), "IND", fill=(255, 255, 255), anchor="mm", font=_font(20, font_path))
    left, right = 10 + strip + 8, width - 14
    row_height = (height - 20) / len(lines)
    for row, line in enumerate(lines):
        size = int(row_height * 0.9)
        while size > 10 and draw.textlength(line, font=_font(size, font_path)) > right - left:
            size -= 2
        draw.text(((left + right) / 2, 10 + row_height * (row + 0.5)), line, fill=ink, anchor="mm",
                  font=_font(size, font_path), stroke_width=1, stroke_fill=ink)
    for x in (left + 4, right - 4):
        if rng.random() < 0.6:
            draw.ellipse((x - 5, 14, x + 5, 24), fill=(120, 120, 120))
    return plate


def _perspective(image: Image.Image, rng: random.Random) -> Image.Image:
    w, h = image.size
    jitter = lambda limit: rng.uniform(0, limit)
    corners = [(jitter(w * .08), jitter(h * .18)), (w - jitter(w * .08), jitter(h * .18)),
               (w - jitter(w * .08), h - jitter(h * .18)), (jitter(w * .08), h - jitter(h * .18))]
    # Coefficients that map each output corner back to the flat plate corner.
    matrix, target = [], []
    for (x, y), (u, v) in zip(corners, ((0, 0), (w, 0), (w, h), (0, h))):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        target += [u, v]
    coefficients = np.linalg.solve(np.array(matrix, float), np.array(target, float))
    return image.transform((w, h), Image.Transform.PERSPECTIVE, tuple(coefficients),
                           Image.Resampling.BICUBIC, fillcolor=(70, 70, 70))


def _degrade(image: Image.Image, rng: random.Random) -> Image.Image:
    draw = ImageDraw.Draw(image, "RGBA")
    w, h = image.size
    if rng.random() < 0.4:  # dirt
        for _ in range(rng.randint(5, 40)):
            x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(1, 6)
            draw.ellipse((x - r, y - r, x + r, y + r), fill=(90, 70, 45, rng.randint(60, 170)))
    if rng.random() < 0.25:  # glare
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(h * .2, h * .6)
        glare = Image.new("L", image.size, 0)
        ImageDraw.Draw(glare).ellipse((x - r, y - r, x + r, y + r), fill=rng.randint(90, 180))
        image.paste((255, 255, 255), mask=glare.filter(ImageFilter.GaussianBlur(r / 3)))
    image = _perspective(image, rng)
    if rng.random() < 0.3:  # low light
        image = ImageEnhance.Brightness(image).enhance(rng.uniform(0.25, 0.6))
    if rng.random() < 0.5:
        image = image.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 2.2)))
    scale = rng.uniform(0.25, 0.8)  # distant plates are small
    image = image.resize((int(w * scale), int(h * scale)), Image.Resampling.BILINEAR)
    pixels = np.asarray(image, dtype=np.float32)
    noise = np.random.default_rng(rng.getrandbits(32)).normal(0, rng.uniform(0, 9), pixels.shape)
    image = Image.fromarray(np.clip(pixels + noise, 0, 255).astype(np.uint8))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=rng.randint(35, 92))
    return Image.open(io.BytesIO(buffer.getvalue())).convert("RGB")


def generate_plate(seed: int, index: int, font_path: Optional[str] = None) -> SyntheticPlate:
    """One sample; independent of how many others are generated."""
    rng = random.Random(f"{seed}:{index}")
    state, office, series, number = random_registration(rng)
    layout = rng.choice(("single_line", "two_line"))
    style = rng.choice(("private", "private", "commercial"))
    lines = [f"{state} {office} {series} {number}"] if layout == "single_line" else [f"{state} {office}", f"{series} {number}"]
    image = _degrade(_draw_plate(lines, style, rng, font_path), rng)
    return SyntheticPlate(image, state + office + series + number, layout, style)
