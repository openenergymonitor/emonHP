#!/usr/bin/env python3
"""Add connection callouts to the top plan-view render of the emonHP PCB.

Usage: ./annotate.py <top.png> <out.png>

Callout positions are given in PCB coordinates (mm, as in emonHP.kicad_pcb)
and mapped onto the render by locating the board edges in the image, so the
script keeps working if the render size changes. If a connector is moved on
the PCB, update its coordinates below.

Requires Pillow (pip install pillow).
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont, features

# Board outline (Edge.Cuts) in PCB coordinates, mm
BOARD_X0, BOARD_X1 = 105.0, 190.0
BOARD_Y0, BOARD_Y1 = 62.0, 150.0

# Colours
BG = (255, 255, 255)
TEXT = (36, 41, 47)
MUTED = (87, 96, 106)
LINE = (36, 41, 47)
PILL = {
    "gnd": (52, 58, 64),
    "3v3": (207, 34, 46),
    "sig": (9, 105, 218),
    "mbus": (188, 76, 0),
    "rs485": (130, 80, 223),
    "nc": (175, 184, 193),
    "pwr": (26, 127, 55),
}
RED = (220, 38, 38)
GREEN = (22, 163, 74)
YELLOW = (234, 179, 8)

# Terminal blocks (left edge): x, y of pin 1 in mm; pin 1 is the top pin.
# Each pin is (colour, pill label, description); the title goes on pin 1's row.
TERMINALS = [
    {
        "title": "Input 1 · DHW status",
        "pin1": (108.0, 68.5),
        "pins": [("gnd", "GND", ""),
                 ("sig", "SIG", "Pi GPIO27 (pin 13)"),
                 ("3v3", "3V3", "")],
    },
    {
        "title": "Input 2 · OneWire DS18B20",
        "pin1": (108.0, 81.5),
        "pins": [("gnd", "GND", ""),
                 ("sig", "SIG", "Pi GPIO22 (pin 15)"),
                 ("3v3", "3V3", "")],
    },
    {
        "title": "Input 3 · OneWire DS18B20",
        "pin1": (108.0, 94.5),
        "pins": [("gnd", "GND", ""),
                 ("sig", "SIG", "Pi GPIO0 (pin 27)"),
                 ("3v3", "3V3", "")],
    },
    {
        "title": "M-Bus · heat meter",
        "pin1": (108.0, 107.5),
        "pins": [("nc", "n/c", ""),
                 ("mbus", "MBus +", "Pi UART5 · GPIO12/13"),
                 ("mbus", "MBus -", "")],
    },
    {
        "title": "RS-485 · Modbus",
        "pin1": (108.0, 120.5),
        "pins": [("rs485", "A", ""),
                 ("rs485", "B", "Pi UART3 · GPIO4/5/7"),
                 ("gnd", "GND", "")],
    },
]
TERMINAL_PITCH = 3.5

# USB-C (left edge, below the terminal blocks)
USB = {
    "target": (108.5, 140.5),
    "title": "USB-C · power in",
    "lines": ["Power only, no USB data", "Also powers the Raspberry Pi"],
}

# Right-hand callouts: target (mm), title, lines. A line may be a
# (colour, text) tuple to draw a coloured LED dot before the text.
RIGHT = [
    {"target": (189.4, 71.0), "title": "PWR LED",
     "lines": [(RED, "Red: power on"),
               (GREEN, "Green: STM32 firmware status")]},
    {"target": (189.4, 77.0), "title": "MBus LED",
     "lines": [(GREEN, "Green: M-Bus power enabled"),
               (YELLOW, "Yellow: M-Bus power disabled"),
               (RED, "Flashing red: M-Bus overcurrent")]},
    {"target": (174.0, 78.5), "title": "RESET button",
     "lines": ["Resets the STM32"]},
    {"target": (176.0, 87.5), "title": "SWD header",
     "lines": ["STM32 programming (10-pin)"]},
    {"target": (163.6, 104.6), "title": "OLED header · I²C",
     "lines": ["GND · 3V3 · SCL · SDA"]},
    {"target": (173.25, 109.75), "title": "Push button",
     "lines": ["Pi GPIO17 (pin 11)"]},
    {"target": (181.69, 121.18), "title": "Raspberry Pi header",
     "lines": ["Pin 1 here · Pi 4 or 5 only", "See GPIO table"]},
    {"target": (176.0, 136.0), "title": "RFM69CW radio",
     "lines": ["SPI0 to the Pi"]},
    {"target": (190.5, 141.0), "title": "SMA · radio antenna",
     "lines": []},
]


def font(bold, size):
    names = (["NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"]
             if bold else
             ["NotoSans-Regular.ttf", "DejaVuSans.ttf", "Arial.ttf"])
    dirs = ["/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/dejavu",
            "/Library/Fonts", "/System/Library/Fonts/Supplemental",
            "C:/Windows/Fonts"]
    for d in dirs:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def board_mapping(img):
    """Find the board edges in the render; return a mm -> pixel function.

    Connectors overhang the left and right edges, so the left/right edges
    are measured on a row near the top of the board, clear of them.
    """
    a = img.getchannel("A")
    w, h = img.size

    def extent(pixels):
        idx = [i for i, v in enumerate(pixels) if v > 128]
        return idx[0], idx[-1]

    top, bottom = extent([a.getpixel((w // 2, y)) for y in range(h)])
    left, right = extent([a.getpixel((x, top + 20)) for x in range(w)])
    sx = (right - left + 1) / (BOARD_X1 - BOARD_X0)
    sy = (bottom - top + 1) / (BOARD_Y1 - BOARD_Y0)

    def to_px(x, y):
        return (left + (x - BOARD_X0) * sx, top + (y - BOARD_Y0) * sy)

    return to_px, sx


def text_w(draw, s, f):
    return draw.textlength(s, font=f)


def halo_line(draw, pts, width):
    draw.line(pts, fill=BG, width=width + 6, joint="curve")
    draw.line(pts, fill=LINE, width=width, joint="curve")


def target_dot(draw, x, y, r):
    draw.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=BG)
    draw.ellipse((x - r, y - r, x + r, y + r), fill=LINE)


def pill(draw, x_right, cy, label, colour, f, pad_x, h):
    """Draw a rounded label ending at x_right, centred on cy; return its left x."""
    w = text_w(draw, label, f) + 2 * pad_x
    box = (x_right - w, cy - h / 2, x_right, cy + h / 2)
    draw.rounded_rectangle(box, radius=h / 2, fill=colour)
    draw.text((x_right - w / 2, cy), label, font=f, fill=(255, 255, 255), anchor="mm")
    return x_right - w


def main(src, dst):
    render = Image.open(src).convert("RGBA")
    to_px, scale = board_mapping(render)

    # Drop the faint raytraced shadow halo around the board, then crop the
    # render to its contents (board plus overhanging parts)
    alpha = render.getchannel("A").point(
        lambda v: max(0, min(255, (v - 150) * 255 // 105)))
    render.putalpha(alpha)
    bbox = alpha.getbbox()
    render = render.crop(bbox)
    rw, rh = render.size

    # Sizes scale with the render so the layout holds at any resolution
    k = scale / 13.14
    f_title = font(True, round(30 * k))
    f_body = font(False, round(28 * k))
    f_pill = font(True, round(22 * k))
    pill_h = round(34 * k)
    pill_pad = round(12 * k)
    lw = max(2, round(3 * k))
    dot_r = round(7 * k)

    margin_l = round(560 * k)
    margin_r = round(560 * k)
    margin_v = round(40 * k)
    canvas = Image.new("RGB", (margin_l + rw + margin_r, rh + 2 * margin_v), BG)
    canvas.paste(render, (margin_l, margin_v), render)
    d = ImageDraw.Draw(canvas)

    def P(x, y):
        px, py = to_px(x, y)
        return px - bbox[0] + margin_l, py - bbox[1] + margin_v

    content_right = margin_l + rw     # right edge of the SMA overhang
    gap = round(24 * k)

    # --- Left: terminal blocks, one row per pin, level with the pin
    col_r = margin_l - gap        # right edge of the pills
    for blk in TERMINALS:
        x1, y1 = blk["pin1"]
        rows = []
        for i, (kind, label, desc) in enumerate(blk["pins"]):
            tx, ty = P(x1, y1 + i * TERMINAL_PITCH)
            rows.append((tx, ty))
            halo_line(d, [(col_r, ty), (tx, ty)], lw)
            target_dot(d, tx, ty, dot_r)
            left = pill(d, col_r, ty, label, PILL[kind], f_pill, pill_pad, pill_h)
            text, f = (blk["title"], f_title) if i == 0 else (desc, f_body)
            if text:
                d.text((left - round(12 * k), ty), text, font=f, fill=TEXT, anchor="rm")

    # --- Left: USB-C
    tx, ty = P(*USB["target"])
    halo_line(d, [(col_r, ty), (tx, ty)], lw)
    target_dot(d, tx, ty, dot_r)
    left = pill(d, col_r, ty, "5V", PILL["pwr"], f_pill, pill_pad, pill_h)
    d.text((left - round(12 * k), ty), USB["title"], font=f_title, fill=TEXT, anchor="rm")
    for i, line in enumerate(USB["lines"]):
        d.text((col_r, ty + (i + 1) * round(38 * k)), line,
               font=f_body, fill=TEXT, anchor="rm")

    # --- Right: stacked callouts, each as close to its target's height as
    # the ones above it allow
    elbow_x = content_right + round(24 * k)
    col_l = elbow_x + round(50 * k)
    line_h = round(36 * k)
    title_h = round(40 * k)
    spacing = round(22 * k)
    y = margin_v
    for c in RIGHT:
        tx, ty = P(*c["target"])
        h = title_h + line_h * len(c["lines"])
        top = max(y, ty - title_h / 2)
        y = top + h + spacing
        anchor_y = top + title_h / 2
        halo_line(d, [(col_l - round(12 * k), anchor_y),
                      (elbow_x, anchor_y),
                      (tx, ty)], lw)
        target_dot(d, tx, ty, dot_r)
        d.text((col_l, anchor_y), c["title"], font=f_title, fill=TEXT, anchor="lm")
        for i, line in enumerate(c["lines"]):
            ly = anchor_y + title_h / 2 + line_h * i + line_h / 2
            x = col_l
            if isinstance(line, tuple):
                colour, line = line
                r = round(9 * k)
                d.ellipse((x, ly - r, x + 2 * r, ly + r), fill=colour)
                x += 2 * r + round(10 * k)
            d.text((x, ly), line, font=f_body, fill=TEXT, anchor="lm")

    # Save as a 256-colour PNG: well under half the size, text stays sharp
    method = (Image.Quantize.LIBIMAGEQUANT if features.check("libimagequant")
              else Image.Quantize.MEDIANCUT)
    canvas.quantize(256, method=method).save(dst, optimize=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
