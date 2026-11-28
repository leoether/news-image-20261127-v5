#!/usr/bin/env python3
"""The world in one day: Saturday 28 November 2026 in a single image.

Attempt 3 for the make.fun news-image-20261127 bounty. A small,
self-contained drawing program: it rasterises a one-page world news
broadsheet onto a 1024 by 1024 canvas with its own bitmap typeface,
a dotted world map, a UTC timeline and hand-coded pictograms, then
encodes the result as a PNG using only the Python standard library
(zlib for the IDAT chunks, struct for chunk framing).

Every story was read on the wires on 28 November 2026 (WITA date)
from Reuters, AP, BBC, Al Jazeera, Xinhua, CNA, AFP, The Guardian
and NPR, and is drawn with its region, its UTC report time and a
pictogram. No network, no clock, no randomness: every run writes
the same bytes. The output path honours MAKEFUN_OUTPUT_DIR and
defaults to /output/entry.png.
"""

import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# ------------------------------------------------------------------ canvas

PAPER = (246, 242, 231)
INK = (22, 22, 26)
MUTED = (98, 94, 86)
RULE = (50, 48, 44)
WHITE = (255, 255, 255)
MAPLAND = (176, 168, 148)
MAPDOT = (120, 112, 94)

REGION_COLOURS = {
    "EUROPE": (38, 84, 160),
    "N AMERICA": (178, 44, 44),
    "CARIBBEAN": (214, 96, 140),
    "S AMERICA": (24, 128, 84),
    "MIDEAST": (176, 110, 20),
    "AFRICA": (140, 84, 168),
    "E ASIA": (196, 84, 24),
    "S ASIA": (206, 132, 16),
    "SE ASIA": (16, 148, 116),
    "OCEANIA": (20, 130, 150),
    "SPACE": (40, 44, 110),
    "GLOBAL": (90, 90, 96),
}


class Canvas:
    """A flat RGB pixel buffer with tiny drawing primitives."""

    def __init__(self, w, h, colour):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(colour) * (w * h))

    def set(self, x, y, colour):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(colour)

    def rect(self, x, y, w, h, colour):
        x0 = max(x, 0)
        y0 = max(y, 0)
        x1 = min(x + w, self.w)
        y1 = min(y + h, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(colour) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def frame(self, x, y, w, h, colour, thick=1):
        for t in range(thick):
            self.rect(x + t, y + t, w - 2 * t, 1, colour)
            self.rect(x + t, y + h - 1 - t, w - 2 * t, 1, colour)
            self.rect(x + t, y + t, 1, h - 2 * t, colour)
            self.rect(x + w - 1 - t, y + t, 1, h - 2 * t, colour)

    def disc(self, cx, cy, r, colour):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, colour)

    def ring(self, cx, cy, r, colour):
        for yy in range(cy - r - 1, cy + r + 2):
            for xx in range(cx - r - 1, cx + r + 2):
                d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                if (r - 1) ** 2 < d2 <= (r + 1) ** 2:
                    self.set(xx, yy, colour)

    def line(self, x0, y0, x1, y1, colour, thick=1):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for s in range(steps + 1):
            x = x0 + (x1 - x0) * s // steps
            y = y0 + (y1 - y0) * s // steps
            for dx in range(thick):
                for dy in range(thick):
                    self.set(x + dx, y + dy, colour)

    def diamond(self, cx, cy, r, colour):
        for yy in range(cy - r, cy + r + 1):
            span = r - abs(yy - cy)
            for xx in range(cx - span, cx + span + 1):
                self.set(xx, yy, colour)


# -------------------------------------------------------------------- font
# A hand-drawn 5 by 7 bitmap face. Each glyph is seven rows of five
# bits, written as seven integers whose low five bits are the row.

FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x0A, 0x04, 0x04, 0x04, 0x0A, 0x11),
    "Y": (0x11, 0x0A, 0x04, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ",": (0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08),
    ":": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00),
    ";": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x04, 0x08),
    "'": (0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00),
    "-": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04),
    "&": (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "%": (0x18, 0x19, 0x02, 0x04, 0x08, 0x13, 0x03),
    "$": (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "=": (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    "*": (0x00, 0x04, 0x15, 0x0E, 0x15, 0x04, 0x00),
}


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, colour, bold=False):
    cx = x
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits & (0x10 >> col):
                    cv.rect(cx + col * scale, y + row * scale,
                            scale, scale, colour)
                    if bold:
                        cv.rect(cx + col * scale + scale, y + row * scale,
                                scale, scale, colour)
        cx += 6 * scale + (scale if bold else 0)
    return cx


def wrap(text, per_line):
    words = text.split()
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if len(trial) <= per_line:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------- icons
# Each pictogram is drawn inside a 30 by 30 box at (x, y) in one ink
# colour. They are simple, bold shapes that stay legible at small size.

def _i_vote(cv, x, y, c):
    cv.frame(x + 4, y + 12, 22, 14, c, 2)
    cv.rect(x + 7, y + 4, 16, 3, c)
    cv.line(x + 9, y + 7, x + 14, y + 12, c, 2)
    cv.line(x + 21, y + 7, x + 16, y + 12, c, 2)


def _i_flag(cv, x, y, c):
    cv.rect(x + 5, y + 3, 2, 24, c)
    cv.rect(x + 7, y + 4, 17, 10, c)
    cv.rect(x + 7, y + 9, 17, 2, PAPER)


def _i_ship(cv, x, y, c):
    cv.line(x + 3, y + 20, x + 27, y + 20, c, 2)
    cv.line(x + 5, y + 20, x + 8, y + 26, c, 2)
    cv.line(x + 25, y + 20, x + 22, y + 26, c, 2)
    cv.rect(x + 11, y + 13, 9, 7, c)
    cv.rect(x + 14, y + 6, 3, 7, c)
    cv.rect(x + 20, y + 15, 4, 5, c)


def _i_bank(cv, x, y, c):
    cv.line(x + 3, y + 9, x + 15, y + 3, c, 2)
    cv.line(x + 15, y + 3, x + 27, y + 9, c, 2)
    cv.rect(x + 3, y + 10, 24, 3, c)
    for dx in (5, 12, 19):
        cv.rect(x + dx, y + 15, 3, 8, c)
    cv.rect(x + 3, y + 24, 24, 3, c)


def _i_cross(cv, x, y, c):
    cv.rect(x + 12, y + 4, 6, 22, c)
    cv.rect(x + 4, y + 12, 22, 6, c)


def _i_tag(cv, x, y, c):
    cv.frame(x + 5, y + 6, 20, 13, c, 2)
    cv.disc(x + 10, y + 12, 2, c)
    cv.line(x + 14, y + 16, x + 22, y + 9, c, 2)
    cv.line(x + 10, y + 24, x + 20, y + 24, c, 2)


def _i_plane(cv, x, y, c):
    cv.line(x + 3, y + 22, x + 24, y + 6, c, 3)
    cv.line(x + 10, y + 24, x + 16, y + 12, c, 2)
    cv.line(x + 20, y + 18, x + 27, y + 20, c, 2)
    cv.disc(x + 25, y + 6, 2, c)


def _i_storm(cv, x, y, c):
    cv.disc(x + 11, y + 11, 6, c)
    cv.disc(x + 19, y + 9, 7, c)
    cv.rect(x + 5, y + 11, 20, 5, c)
    for dx in (8, 15, 22):
        cv.line(x + dx, y + 20, x + dx - 2, y + 27, c, 2)


def _i_balloon(cv, x, y, c):
    cv.disc(x + 15, y + 11, 8, c)
    cv.ring(x + 15, y + 11, 8, c)
    cv.line(x + 11, y + 18, x + 13, y + 23, c)
    cv.line(x + 19, y + 18, x + 17, y + 23, c)
    cv.rect(x + 12, y + 23, 6, 4, c)


def _i_gavel(cv, x, y, c):
    cv.line(x + 8, y + 22, x + 20, y + 10, c, 3)
    cv.rect(x + 17, y + 4, 9, 6, c)
    cv.rect(x + 4, y + 25, 14, 3, c)


def _i_scales(cv, x, y, c):
    cv.rect(x + 14, y + 4, 2, 18, c)
    cv.rect(x + 5, y + 6, 20, 2, c)
    cv.line(x + 6, y + 8, x + 3, y + 15, c)
    cv.line(x + 6, y + 8, x + 9, y + 15, c)
    cv.line(x + 2, y + 15, x + 10, y + 15, c, 2)
    cv.line(x + 24, y + 8, x + 21, y + 15, c)
    cv.line(x + 24, y + 8, x + 27, y + 15, c)
    cv.line(x + 20, y + 15, x + 28, y + 15, c, 2)
    cv.rect(x + 9, y + 24, 12, 3, c)


def _i_ball(cv, x, y, c):
    cv.ring(x + 15, y + 15, 10, c)
    cv.disc(x + 15, y + 15, 3, c)
    cv.line(x + 15, y + 5, x + 15, y + 12, c)
    cv.line(x + 6, y + 11, x + 12, y + 14, c)
    cv.line(x + 24, y + 11, x + 18, y + 14, c)
    cv.line(x + 9, y + 23, x + 13, y + 18, c)
    cv.line(x + 21, y + 23, x + 17, y + 18, c)


def _i_cart(cv, x, y, c):
    cv.line(x + 3, y + 6, x + 7, y + 6, c, 2)
    cv.line(x + 7, y + 6, x + 10, y + 20, c, 2)
    cv.line(x + 10, y + 20, x + 24, y + 20, c, 2)
    cv.line(x + 11, y + 9, x + 26, y + 9, c, 2)
    cv.line(x + 24, y + 20, x + 26, y + 9, c, 2)
    cv.disc(x + 12, y + 24, 2, c)
    cv.disc(x + 23, y + 24, 2, c)


def _i_trophy(cv, x, y, c):
    cv.rect(x + 9, y + 4, 12, 10, c)
    cv.line(x + 9, y + 6, x + 4, y + 8, c, 2)
    cv.line(x + 21, y + 6, x + 26, y + 8, c, 2)
    cv.rect(x + 13, y + 14, 4, 6, c)
    cv.rect(x + 8, y + 20, 14, 4, c)


def _i_shield(cv, x, y, c):
    cv.line(x + 15, y + 3, x + 25, y + 6, c, 2)
    cv.line(x + 25, y + 6, x + 25, y + 15, c, 2)
    cv.line(x + 25, y + 15, x + 15, y + 27, c, 2)
    cv.line(x + 15, y + 27, x + 5, y + 15, c, 2)
    cv.line(x + 5, y + 15, x + 5, y + 6, c, 2)
    cv.line(x + 5, y + 6, x + 15, y + 3, c, 2)
    cv.disc(x + 15, y + 14, 3, c)


def _i_flame(cv, x, y, c):
    cv.disc(x + 15, y + 20, 7, c)
    cv.line(x + 15, y + 20, x + 15, y + 5, c, 3)
    cv.line(x + 11, y + 16, x + 8, y + 10, c, 2)
    cv.line(x + 19, y + 16, x + 22, y + 11, c, 2)
    cv.disc(x + 15, y + 8, 3, c)


def _i_dollar(cv, x, y, c):
    cv.ring(x + 15, y + 15, 11, c)
    cv.rect(x + 14, y + 6, 2, 18, c)
    cv.line(x + 10, y + 11, x + 20, y + 11, c, 2)
    cv.line(x + 10, y + 19, x + 20, y + 19, c, 2)


def _i_alert(cv, x, y, c):
    cv.line(x + 15, y + 4, x + 27, y + 25, c, 2)
    cv.line(x + 27, y + 25, x + 3, y + 25, c, 2)
    cv.line(x + 3, y + 25, x + 15, y + 4, c, 2)
    cv.rect(x + 14, y + 12, 2, 7, c)
    cv.disc(x + 15, y + 22, 1, c)


def _i_virus(cv, x, y, c):
    cv.disc(x + 15, y + 15, 6, c)
    for dx, dy in ((0, -10), (0, 10), (-10, 0), (10, 0),
                   (-7, -7), (7, -7), (-7, 7), (7, 7)):
        cv.line(x + 15, y + 15, x + 15 + dx, y + 15 + dy, c)
        cv.disc(x + 15 + dx, y + 15 + dy, 2, c)


def _i_syringe(cv, x, y, c):
    cv.line(x + 8, y + 22, x + 20, y + 10, c, 3)
    cv.line(x + 20, y + 10, x + 26, y + 4, c)
    cv.line(x + 17, y + 7, x + 23, y + 13, c, 2)
    cv.line(x + 5, y + 25, x + 8, y + 22, c, 2)


def _i_boat(cv, x, y, c):
    cv.line(x + 4, y + 19, x + 26, y + 19, c, 2)
    cv.line(x + 6, y + 19, x + 9, y + 25, c, 2)
    cv.line(x + 24, y + 19, x + 21, y + 25, c, 2)
    cv.rect(x + 14, y + 5, 2, 14, c)
    cv.line(x + 16, y + 6, x + 23, y + 13, c)
    cv.line(x + 23, y + 13, x + 16, y + 13, c)


def _i_anchor(cv, x, y, c):
    cv.ring(x + 15, y + 7, 3, c)
    cv.rect(x + 14, y + 10, 2, 15, c)
    cv.rect(x + 8, y + 14, 14, 2, c)
    cv.line(x + 6, y + 19, x + 6, y + 25, c, 2)
    cv.line(x + 24, y + 19, x + 24, y + 25, c, 2)
    cv.line(x + 6, y + 25, x + 15, y + 27, c, 2)
    cv.line(x + 24, y + 25, x + 15, y + 27, c, 2)


def _i_rocket(cv, x, y, c):
    cv.line(x + 15, y + 3, x + 20, y + 12, c, 2)
    cv.line(x + 20, y + 12, x + 20, y + 20, c, 2)
    cv.line(x + 20, y + 20, x + 15, y + 24, c, 2)
    cv.line(x + 15, y + 24, x + 10, y + 20, c, 2)
    cv.line(x + 10, y + 20, x + 10, y + 12, c, 2)
    cv.line(x + 10, y + 12, x + 15, y + 3, c, 2)
    cv.disc(x + 15, y + 12, 2, c)
    cv.line(x + 10, y + 20, x + 6, y + 25, c, 2)
    cv.line(x + 20, y + 20, x + 24, y + 25, c, 2)
    cv.disc(x + 15, y + 27, 2, c)


def _i_satellite(cv, x, y, c):
    cv.rect(x + 12, y + 12, 7, 7, c)
    cv.frame(x + 3, y + 8, 8, 8, c)
    cv.frame(x + 20, y + 16, 8, 8, c)
    cv.line(x + 11, y + 14, x + 12, y + 14, c)
    cv.line(x + 19, y + 17, x + 20, y + 17, c)
    cv.line(x + 15, y + 19, x + 12, y + 25, c)
    cv.disc(x + 11, y + 26, 1, c)


def _i_chip(cv, x, y, c):
    cv.frame(x + 9, y + 9, 12, 12, c, 2)
    cv.frame(x + 13, y + 13, 4, 4, c)
    for d in (11, 15, 19):
        cv.line(x + d, y + 9, x + d, y + 4, c)
        cv.line(x + d, y + 21, x + d, y + 26, c)
        cv.line(x + 9, y + d, x + 4, y + d, c)
        cv.line(x + 21, y + d, x + 26, y + d, c)


def _i_waves(cv, x, y, c):
    for row, off in ((9, 0), (16, 3), (23, 0)):
        for xx in range(4, 27, 6):
            cv.line(x + xx + off, y + row, x + xx + off + 3, y + row - 3, c, 2)
            cv.line(x + xx + off + 3, y + row - 3, x + xx + off + 6, y + row, c, 2)


def _i_building(cv, x, y, c):
    cv.frame(x + 8, y + 4, 14, 23, c, 2)
    for ry in (9, 14, 19):
        for rx in (12, 17):
            cv.rect(x + rx, y + ry, 2, 3, c)
    cv.rect(x + 13, y + 23, 4, 4, c)


def _i_phone(cv, x, y, c):
    cv.frame(x + 9, y + 3, 12, 24, c, 2)
    cv.rect(x + 11, y + 6, 8, 14, c)
    cv.disc(x + 15, y + 23, 1, c)


def _i_lock(cv, x, y, c):
    cv.rect(x + 6, y + 13, 18, 12, c)
    cv.ring(x + 15, y + 12, 6, c)
    cv.disc(x + 15, y + 18, 2, PAPER)
    cv.rect(x + 14, y + 18, 2, 4, PAPER)


def _i_chart(cv, x, y, c):
    cv.line(x + 5, y + 4, x + 5, y + 25, c, 2)
    cv.line(x + 5, y + 25, x + 26, y + 25, c, 2)
    cv.rect(x + 9, y + 16, 3, 9, c)
    cv.rect(x + 15, y + 11, 3, 14, c)
    cv.rect(x + 21, y + 6, 3, 19, c)


def _i_snow(cv, x, y, c):
    cv.line(x + 15, y + 4, x + 15, y + 26, c, 2)
    cv.line(x + 5, y + 9, x + 25, y + 21, c, 2)
    cv.line(x + 25, y + 9, x + 5, y + 21, c, 2)
    cv.line(x + 15, y + 4, x + 11, y + 8, c, 2)
    cv.line(x + 15, y + 4, x + 19, y + 8, c, 2)
    cv.line(x + 15, y + 26, x + 11, y + 22, c, 2)
    cv.line(x + 15, y + 26, x + 19, y + 22, c, 2)


def _i_crown(cv, x, y, c):
    cv.line(x + 5, y + 22, x + 5, y + 10, c, 2)
    cv.line(x + 5, y + 10, x + 11, y + 16, c, 2)
    cv.line(x + 11, y + 16, x + 15, y + 8, c, 2)
    cv.line(x + 15, y + 8, x + 19, y + 16, c, 2)
    cv.line(x + 19, y + 16, x + 25, y + 10, c, 2)
    cv.line(x + 25, y + 10, x + 25, y + 22, c, 2)
    cv.rect(x + 5, y + 22, 20, 3, c)
    cv.disc(x + 15, y + 19, 2, c)


def _i_bat(cv, x, y, c):
    cv.line(x + 8, y + 24, x + 18, y + 8, c, 3)
    cv.line(x + 18, y + 8, x + 22, y + 5, c, 3)
    cv.disc(x + 23, y + 22, 4, c)
    cv.ring(x + 23, y + 22, 4, c)


def _i_leaf(cv, x, y, c):
    cv.line(x + 7, y + 23, x + 20, y + 6, c, 2)
    cv.line(x + 20, y + 6, x + 24, y + 6, c, 2)
    cv.line(x + 24, y + 6, x + 24, y + 18, c, 2)
    cv.line(x + 24, y + 18, x + 12, y + 24, c, 2)
    cv.line(x + 8, y + 22, x + 20, y + 12, c)


def _i_pad(cv, x, y, c):
    cv.frame(x + 3, y + 10, 24, 11, c, 2)
    cv.rect(x + 7, y + 14, 2, 2, c)
    cv.rect(x + 6, y + 15, 4, 1, c)
    cv.disc(x + 21, y + 13, 1, c)
    cv.disc(x + 24, y + 16, 1, c)
    cv.disc(x + 19, y + 18, 1, c)


ICONS = {
    "vote": _i_vote, "flag": _i_flag, "ship": _i_ship, "bank": _i_bank,
    "cross": _i_cross, "tag": _i_tag, "plane": _i_plane, "storm": _i_storm,
    "balloon": _i_balloon, "gavel": _i_gavel, "scales": _i_scales,
    "ball": _i_ball, "cart": _i_cart, "trophy": _i_trophy,
    "shield": _i_shield, "flame": _i_flame, "dollar": _i_dollar,
    "alert": _i_alert, "virus": _i_virus, "syringe": _i_syringe,
    "boat": _i_boat, "anchor": _i_anchor, "rocket": _i_rocket,
    "satellite": _i_satellite, "chip": _i_chip, "waves": _i_waves,
    "building": _i_building, "phone": _i_phone, "lock": _i_lock,
    "chart": _i_chart, "snow": _i_snow, "crown": _i_crown, "bat": _i_bat,
    "leaf": _i_leaf, "pad": _i_pad,
}


def draw_icon(cv, name, x, y, colour):
    ICONS[name](cv, x, y, colour)


# ------------------------------------------------------------------ stories
# (region, UTC report time, headline, pictogram, wire source)
# Read on the wires on Saturday 28 November 2026 (WITA date).

LEAD = ("EUROPE", "18:05", "snow", "BBC",
        "Zelenskyy tells the BBC the US is not pushing Russia hard "
        "enough, as Kyiv braces for another punishing winter of war")

STORIES = [
    ("EUROPE", "19:40", "Spain's leaders make final pitch before Sunday snap election", "vote", "BBC"),
    ("EUROPE", "22:35", "Capsized diesel tanker to be towed away from Ibiza", "ship", "BBC"),
    ("EUROPE", "20:20", "EU leaders fail to bridge budget splits as talks stall", "bank", "BBC"),
    ("EUROPE", "16:45", "De Villepin returns at 73 to block Le Pen in France", "flag", "AP"),
    ("EUROPE", "00:05", "Sweden clinic reassesses ADHD and autism diagnoses", "cross", "BBC"),
    ("EUROPE", "01:12", "Poundland collapses into administration in Britain", "tag", "BBC"),
    ("N AMERICA", "03:45", "United Fidelity Bank shut in biggest US failure in 2 years", "bank", "REUTERS"),
    ("N AMERICA", "04:18", "Two American Airlines jets clip wings at Reagan airport", "plane", "BBC"),
    ("N AMERICA", "19:35", "Thanksgiving storm floods coasts, cuts power to 100,000s", "storm", "BBC"),
    ("N AMERICA", "21:45", "Macy's parade marches on Saturday after storm delay", "balloon", "BBC"),
    ("N AMERICA", "00:56", "Canada 'poison seller' Law apologises to victims' families", "gavel", "BBC"),
    ("N AMERICA", "20:10", "Canada top court upholds Quebec religious symbols ban", "scales", "BBC"),
    ("N AMERICA", "03:50", "Columbus stun Messi's Miami in MLS Cup playoff sweep", "ball", "REUTERS"),
    ("N AMERICA", "22:15", "Black Friday carts mix gifts with basics as prices bite", "cart", "AP"),
    ("CARIBBEAN", "00:40", "Jamaica rout Costa Rica 3-0 to reach Women's World Cup", "trophy", "REUTERS"),
    ("S AMERICA", "19:20", "Brazil rejects Macron claim its beef is 'doped'", "leaf", "BBC"),
    ("S AMERICA", "14:10", "Peru: Fujimori crime war tested in Callao's streets", "shield", "REUTERS"),
    ("S AMERICA", "13:25", "Argentina bars central bank from printing money", "dollar", "AFP"),
    ("MIDEAST", "01:55", "Israeli strike hits MSF clinic in Gaza, two guards killed", "cross", "AL JAZEERA"),
    ("MIDEAST", "20:15", "US disables another ship breaching Iran ports blockade", "ship", "AP"),
    ("MIDEAST", "17:20", "Lebanon PM: plan could keep UN peacekeepers past Dec 31", "shield", "AP"),
    ("MIDEAST", "12:40", "Pakistan and Turkiye pledge to shield Saudi from Houthis", "flag", "AP"),
    ("MIDEAST", "09:30", "Houthi attack on Jazan refinery kills Nepali worker", "flame", "AFP"),
    ("MIDEAST", "06:50", "Israel kills four in Gaza; Hamas chief's son survives", "alert", "AL JAZEERA"),
    ("AFRICA", "19:28", "Kenya cult leader convicted over 123 more deaths", "gavel", "BBC"),
    ("AFRICA", "08:20", "Niger gunmen kill 13 National Guard soldiers in attack", "shield", "AFP"),
    ("AFRICA", "10:45", "Uganda starts trial of experimental Ebola vaccine", "syringe", "AP"),
    ("AFRICA", "13:55", "Guinea-Bissau junta delays civilian rule until 2028", "flag", "BBC"),
    ("E ASIA", "00:30", "Taiwan votes in local elections as China watches", "vote", "REUTERS"),
    ("E ASIA", "23:50", "Hong Kong tower fire: a father's watch found in ashes", "flame", "BBC"),
    ("E ASIA", "07:45", "Seoul returns six North Koreans found on drifting boat", "anchor", "CNA"),
    ("E ASIA", "05:35", "Ferry hits dock in Hong Kong, 22 people injured", "boat", "CNA"),
    ("E ASIA", "04:40", "JAXA to recruit new astronauts from April", "rocket", "XINHUA"),
    ("E ASIA", "16:20", "Huawei guilty on 10 counts in US trade secrets trial", "chip", "SCMP"),
    ("S ASIA", "05:15", "Karachi building collapse toll rises to eight", "building", "AFP"),
    ("S ASIA", "11:35", "Hasina's planned return puts Bangladesh on edge", "crown", "BBC"),
    ("S ASIA", "15:05", "India busts cyber-fraud ring, rescues 164 foreigners", "phone", "BBC"),
    ("SE ASIA", "08:24", "Nvidia halts AI chip shipments to four SE Asian nations", "chip", "FT"),
    ("SE ASIA", "06:10", "AIS and Singtel back 2,500km subsea cable for region", "waves", "CNA"),
    ("SE ASIA", "02:30", "Thai PM Anutin joins ACMECS leaders summit in Vietnam", "flag", "CNA"),
    ("SE ASIA", "23:05", "Duterte ICC trial to open Nov 30, Philippines watches", "scales", "CNA"),
    ("OCEANIA", "10:15", "New Zealand coalition falls just short in final count", "vote", "AP"),
    ("OCEANIA", "01:50", "Australia drop spinner Lyon for New Zealand Tests", "bat", "BBC"),
    ("OCEANIA", "03:13", "India 59-3 replying to New Zealand's 356 in Christchurch", "ball", "REUTERS"),
    ("SPACE", "00:35", "NASA clears Cygnus cargo launch to space station Sunday", "rocket", "AP"),
    ("SPACE", "17:55", "Falcon 9 USSF-380 launch set for tonight at Vandenberg", "satellite", "NASA"),
    ("GLOBAL", "21:05", "Wall Street jumps to its best week in over a year", "chart", "AP"),
    ("GLOBAL", "01:30", "Gamers race to clone GTA 6 with AI and leaked files", "pad", "BBC"),
]

# ------------------------------------------------------------- world map
# Land is approximated by longitude and latitude boxes, rasterised as
# dots. Blocky up close, unmistakably a world map at reading size.

LAND_BOXES = [
    # North America
    (-168, -140, 65, 72), (-140, -95, 66, 82), (-125, -66, 44, 64),
    (-124, -95, 30, 44), (-95, -75, 30, 43), (-86, -77, 8, 18),
    (-118, -86, 15, 32), (-81, -75, 25, 30),
    # Greenland
    (-56, -24, 61, 76), (-50, -28, 76, 83),
    # South America
    (-79, -50, 4, 12), (-77, -38, -6, 4), (-73, -40, -20, -6),
    (-73, -54, -35, -20), (-74, -66, -50, -35),
    # Europe and Britain
    (-10, 30, 44, 57), (-6, 18, 57, 66), (6, 31, 58, 70),
    (28, 45, 42, 56), (-9, 3, 43, 49), (-5, 0, 50, 54), (-8, -5, 54, 59),
    (10, 20, 42, 46),
    # Africa
    (-17, 32, 16, 32), (-17, 44, 4, 16), (8, 42, -12, 4),
    (12, 36, -26, -12), (25, 33, -34, -26), (43, 50, -25, -13),
    # Middle East and Asia
    (35, 59, 13, 42), (44, 76, 24, 43), (60, 100, 42, 56),
    (75, 135, 50, 68), (100, 180, 58, 76), (135, 180, 42, 58),
    (68, 90, 21, 37), (72, 88, 8, 21), (90, 100, 21, 42),
    (95, 108, 6, 21), (100, 122, 21, 41), (122, 142, 30, 47),
    (127, 137, 34, 41), (130, 146, 32, 45),
    # South East Asian islands
    (95, 100, 2, 6), (99, 105, -4, 2), (105, 114, -8, -5),
    (109, 119, -3, 4), (119, 125, -2, 1), (131, 141, -4, -1),
    (141, 150, -6, -2),
    # Oceania
    (113, 122, -22, -12), (122, 137, -26, -12), (137, 150, -32, -20),
    (145, 150, -39, -34), (145, 148, -43, -40), (140, 146, -38, -32),
    (167, 173, -45, -39), (173, 178, -41, -37),
    # filler boxes so the dotted continents read as solid shapes
    (-130, -115, 55, 65), (-95, -80, 58, 70), (-70, -55, -2, 6),
    (15, 28, 40, 44), (-10, -6, 51, 55), (20, 32, 4, 16),
    (55, 75, 42, 52), (75, 90, 38, 48), (85, 110, 45, 55),
    (90, 105, 38, 48), (110, 140, 45, 58), (130, 160, 65, 72),
    (150, 162, 52, 62), (114, 120, -9, -7), (120, 131, -6, -1),
    (120, 122, 13, 18), (121, 123, 6, 10),
]

MAP_MARKERS = {
    "EUROPE": (12, 49), "N AMERICA": (-102, 40), "CARIBBEAN": (-74, 17),
    "S AMERICA": (-61, -14), "MIDEAST": (47, 29), "AFRICA": (19, 4),
    "E ASIA": (113, 33), "S ASIA": (79, 23), "SE ASIA": (103, 13),
    "OCEANIA": (134, -27),
}


def _land(lon, lat):
    for lo, hi, la, lb in LAND_BOXES:
        if lo <= lon <= hi and la <= lat <= lb:
            return True
    return False


def draw_map(cv, x0, y0, w, h):
    step = 5
    cols = w // step
    rows = h // step
    for r in range(rows):
        lat = 80 - (r + 0.5) * (140.0 / rows)
        for c in range(cols):
            lon = -180 + (c + 0.5) * (360.0 / cols)
            if _land(lon, lat):
                cx = x0 + c * step + step // 2
                cy = y0 + r * step + step // 2
                cv.rect(cx - 2, cy - 2, 4, 4, MAPDOT)
    for region, (lon, lat) in MAP_MARKERS.items():
        mx = x0 + int((lon + 180) / 360.0 * w)
        my = y0 + int((80 - lat) / 140.0 * h)
        cv.diamond(mx, my, 5, REGION_COLOURS[region])
        cv.diamond(mx, my, 2, WHITE)


def draw_legend(cv, x0, y, regions):
    cx = x0
    for region in regions:
        cv.rect(cx, y + 1, 9, 9, REGION_COLOURS[region])
        draw_text(cv, cx + 13, y + 2, region, 1, INK)
        cx += 13 + text_width(region, 1) + 14


def draw_timeline(cv, x0, y, w, stories):
    draw_text(cv, x0, y, "THE DAY IN UTC", 1, MUTED)
    ax0 = x0 + 96
    ax1 = x0 + w
    axis_y = y + 4
    cv.line(ax0, axis_y, ax1, axis_y, RULE, 1)
    for hour in range(0, 25, 4):
        tx = ax0 + (ax1 - ax0) * hour // 24
        cv.line(tx, axis_y - 3, tx, axis_y + 3, RULE, 1)
        label = "%02d" % hour
        draw_text(cv, tx - text_width(label, 1) // 2, axis_y + 8, label, 1, MUTED)
    for i, (region, when, _h, _i, _s) in enumerate(stories):
        hh = int(when[:2])
        mm = int(when[3:])
        tx = ax0 + (ax1 - ax0) * (hh * 60 + mm) // (24 * 60)
        ty = axis_y - 8 if i % 2 == 0 else axis_y + 14
        if i % 2 == 0:
            ty = axis_y - 9
        cv.disc(tx, ty, 2, REGION_COLOURS[region])


# ------------------------------------------------------------------ panels

def draw_panel(cv, x, y, w, h, story):
    region, when, headline, icon, source = story
    colour = REGION_COLOURS[region]
    cv.frame(x, y, w, h, RULE, 1)
    cv.rect(x, y, 4, h, colour)
    draw_text(cv, x + 9, y + 5, region, 1, colour)
    tlabel = when + "Z"
    draw_text(cv, x + w - 6 - text_width(tlabel, 1), y + 5, tlabel, 1, MUTED)
    cv.line(x + 8, y + 16, x + w - 6, y + 16, RULE, 1)
    draw_icon(cv, icon, x + 7, y + 24, INK)
    lines = wrap(headline.upper(), 19)
    ly = y + 21
    for line in lines[:6]:
        draw_text(cv, x + 42, ly, line, 1, INK)
        ly += 9
    draw_text(cv, x + 42, y + h - 11, source, 1, MUTED)


def draw_lead(cv, x, y, w, h):
    region, when, icon, source, headline = LEAD
    cv.rect(x, y, w, h, INK)
    draw_icon(cv, icon, x + 18, y + h // 2 - 15, PAPER)
    tag = "LEAD STORY - %s - %s UTC - %s" % (region, when, source)
    draw_text(cv, x + 62, y + 6, tag, 1, (200, 190, 160))
    lines = wrap(headline.upper(), 74)
    ly = y + 19
    for line in lines[:2]:
        draw_text(cv, x + 62, ly, line, 2, PAPER)
        ly += 15


def build_image():
    cv = Canvas(WIDTH, HEIGHT, PAPER)
    mx = 14
    # masthead
    draw_text(cv, mx, 14, "THE WORLD IN ONE DAY", 5, INK)
    date1 = "SATURDAY"
    date2 = "28 NOVEMBER 2026"
    draw_text(cv, WIDTH - mx - text_width(date1, 3), 12, date1, 3, INK)
    draw_text(cv, WIDTH - mx - text_width(date2, 2), 36, date2, 2,
              REGION_COLOURS["E ASIA"])
    draw_text(cv, mx, 56, "ONE PAGE - EVERY TIME ZONE - DRAWN IN CODE", 2, MUTED)
    total = len(STORIES) + 1
    regions = len({s[0] for s in STORIES} | {LEAD[0]})
    right = "%d STORIES - %d REGIONS" % (total, regions)
    draw_text(cv, WIDTH - mx - text_width(right, 2), 56, right, 2, INK)
    cv.line(mx, 78, WIDTH - mx, 78, RULE, 2)
    # map and legend
    draw_map(cv, mx, 84, WIDTH - 2 * mx, 104)
    ordered = ["EUROPE", "N AMERICA", "CARIBBEAN", "S AMERICA", "MIDEAST",
               "AFRICA", "S ASIA", "E ASIA", "SE ASIA", "OCEANIA",
               "SPACE", "GLOBAL"]
    draw_legend(cv, mx, 192, ordered)
    cv.line(mx, 206, WIDTH - mx, 206, RULE, 1)
    # timeline
    draw_timeline(cv, mx, 212, WIDTH - 2 * mx, STORIES + [LEAD_STORY_TUPLE])
    cv.line(mx, 236, WIDTH - mx, 236, RULE, 1)
    # lead banner
    draw_lead(cv, mx, 242, WIDTH - 2 * mx, 54)
    # story grid: 6 columns by 8 rows
    gx, gy = mx, 302
    gw, gh, gap = 161, 82, 6
    for i, story in enumerate(STORIES):
        col = i % 6
        row = i // 6
        draw_panel(cv, gx + col * (gw + gap), gy + row * (gh + gap),
                   gw, gh, story)
    # footer
    foot = ("SOURCES: REUTERS - AP - BBC - AL JAZEERA - XINHUA - CNA - AFP - "
            "SCMP - FT - NASA - STORIES AS REPORTED ON THIS DAY")
    draw_text(cv, (WIDTH - text_width(foot, 1)) // 2, 1006, foot, 1, MUTED)
    return cv


LEAD_STORY_TUPLE = (LEAD[0], LEAD[1], LEAD[4], LEAD[2], LEAD[3])


# --------------------------------------------------------------------- PNG

def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def encode_png(cv):
    raw = bytearray()
    stride = cv.w * 3
    for yy in range(cv.h):
        raw.append(0)
        raw += cv.px[yy * stride:(yy + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png(build_image()))
    print("wrote", path)


if __name__ == "__main__":
    main()
