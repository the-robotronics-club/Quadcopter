"""Draw line plots and text in the style of a MATLAB figure. No ROS."""

import math

from PIL import ImageFont

FIGURE, AXES, INK = (240, 240, 240), (255, 255, 255), (38, 38, 38)
GRID, MUTED, EDGE = (223, 223, 223), (110, 110, 110), (170, 170, 170)
# MATLAB's default line colours.
BLUE, ORANGE = (0, 114, 189), (217, 83, 25)
FONT = '/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf'


def font(size, bold=False):
    """Load a Helvetica lookalike, falling back to the built-in font."""
    try:
        return ImageFont.truetype(FONT.format('Bold' if bold else 'Regular'), int(size))
    except OSError:
        return ImageFont.load_default()


def shorten(draw, text, face, width):
    """Cut text that would run past width pixels."""
    if draw.textlength(text, font=face) <= width:
        return text
    while text and draw.textlength(text + '...', font=face) > width:
        text = text[:-1]
    return text + '...'


def nice_step(span, count):
    """Return a round tick spacing giving at most about count ticks."""
    raw = max(span, 1e-9) / count
    power = 10.0 ** math.floor(math.log10(raw))
    return next(m * power for m in (1, 2, 5, 10) if m * power >= raw * 0.999)


def ticks(low, high, count):
    """Return round tick values within low..high."""
    step = nice_step(high - low, count)
    first = math.ceil(low / step - 1e-6)
    return [i * step for i in range(first, math.floor(high / step + 1e-6) + 1)]


def line_plot(draw, box, title, unit, samples, span, floor, rgb):
    """
    Plot (time, value) samples over the last span seconds inside a pixel box.

    The vertical axis starts at zero and covers at least floor.
    """
    x0, y0, x1, y1 = box
    small = font(11)
    draw.text(((x0 + x1) / 2, y0 - 5), title, font=font(13, True), fill=INK, anchor='ms')
    draw.rectangle(box, fill=AXES)
    end = max(samples[-1][0] if samples else 0.0, span)
    top = max([floor] + [v for t, v in samples if t >= end - span]) * 1.1
    for value in ticks(end - span, end, 6):
        x = x0 + (x1 - x0) * (value - end + span) / span
        draw.line((x, y0, x, y1), fill=GRID)
        draw.line((x, y1, x, y1 - 4), fill=INK)
        draw.text((x, y1 + 3), f'{value:g}', font=small, fill=INK, anchor='ma')
    for value in ticks(0.0, top, 4):
        y = y1 - (y1 - y0) * value / top
        draw.line((x0, y, x1, y), fill=GRID)
        draw.line((x0, y, x0 + 4, y), fill=INK)
        draw.text((x0 - 5, y), f'{value:g}', font=small, fill=INK, anchor='rm')
    points = [(x0 + (x1 - x0) * (t - end + span) / span,
               y1 - (y1 - y0) * min(max(v, 0.0), top) / top)
              for t, v in samples if t >= end - span]
    if len(points) > 1:
        draw.line(points, fill=rgb, width=2, joint='curve')
    draw.rectangle(box, outline=INK)
    draw.text((x1, y0 - 5), unit, font=small, fill=MUTED, anchor='rs')
