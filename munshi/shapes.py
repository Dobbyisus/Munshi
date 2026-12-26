"""Turn shapes into points that the mouse can follow.

The model describes a mouse movement as SVG, a common way to write down lines and shapes. Models
are good at that, and poor at working out every point of a circle themselves.
"""

import math
import re
import xml.etree.ElementTree as xml

SMOOTH = 24  # straight pieces in a circle. A curve in a path gets half as many


def lines(svg):
    """Return every line as a list of points. A line with one point is a click there."""
    svg = re.sub(r"^.*?<svg[^>]*>|</svg>.*$", "", svg.strip(), flags=re.S)
    if "<" not in svg:
        return [line for line in path(svg) if line]  # only the path itself, such as "M 10 10 L 50 10"
    if "<!" in svg:
        raise ValueError("only shapes are allowed")
    try:
        shapes = xml.fromstring(f"<svg>{svg}</svg>").iter()
    except xml.ParseError as error:
        raise ValueError(f"the shapes could not be read ({error})") from error
    return [line for shape in shapes for line in outline(shape) if line]


def outline(shape):
    """The lines of one shape, each as a list of points."""
    def get(name):
        return float(re.sub(r"[^\d.eE+-]", "", shape.get(name, "0")) or 0)

    kind = shape.tag.split("}")[-1]
    if kind == "line":
        return [[(get("x1"), get("y1")), (get("x2"), get("y2"))]]
    if kind == "rect":
        x, y, right, bottom = get("x"), get("y"), get("x") + get("width"), get("y") + get("height")
        return [[(x, y), (right, y), (right, bottom), (x, bottom), (x, y)]]
    if kind in ("circle", "ellipse"):
        wide, high = (get("r"), get("r")) if kind == "circle" else (get("rx"), get("ry"))
        turns = [2 * math.pi * n / SMOOTH for n in range(SMOOTH + 1)]
        return [[(get("cx") + wide * math.cos(t), get("cy") + high * math.sin(t)) for t in turns]]
    if kind in ("polyline", "polygon"):
        numbers = [float(n) for n in re.findall(r"-?\d+\.?\d*", shape.get("points", ""))]
        points = list(zip(numbers[::2], numbers[1::2]))
        return [points + points[:1] if kind == "polygon" else points]
    if kind == "path":
        return path(shape.get("d", ""))
    if kind in ("svg", "g"):
        return []  # only a wrapper
    raise ValueError(f"a {kind} can't be drawn. Use lines, rectangles, circles, polygons and paths")


NUMBERS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}  # each letter needs


def path(steps):
    """The lines of an SVG path, such as "M 10 10 L 50 10 Q 60 10 60 20 Z". A small letter counts
    from where the pen is, and a capital one from the corner."""
    lines, line, x, y, bend = [], [], 0, 0, None  # bend is the last corner of a curve before this one
    for letter, rest in re.findall(r"([A-Za-z])([^A-Za-z]*)", steps):
        kind, numbers = letter.upper(), [float(n) for n in re.findall(r"-?\d*\.?\d+", rest)]
        size = NUMBERS.get(kind)
        if size is None or (size and (not numbers or len(numbers) % size)):
            raise ValueError(f"this part of a path could not be read: {letter}{rest}")
        if kind == "Z":
            if line:
                line.append(line[0])
                x, y = line[0]
            continue
        for start in range(0, len(numbers), size):
            part = numbers[start : start + size]
            from_x, from_y = (x, y) if letter.islower() else (0, 0)
            if kind == "H":
                corners = [(part[0] + from_x, y)]
            elif kind == "V":
                corners = [(x, part[0] + from_y)]
            else:
                ends = part[5:] if kind == "A" else part
                corners = [(a + from_x, b + from_y) for a, b in zip(ends[::2], ends[1::2])]
            if kind in "ST":  # goes on smoothly from the curve before
                corners = [(2 * x - bend[0], 2 * y - bend[1]) if bend else (x, y), *corners]
            if kind == "M" and start == 0:
                line = []  # lift the pen
                lines.append(line)
            if kind == "A":
                line += arc((x, y), *part[:5], corners[0])
            else:
                line += curve([(x, y), *corners]) if kind in "CSQT" else corners
            x, y = corners[-1]
            bend = corners[-2] if kind in "CSQT" else None
    return lines


def arc(start, wide, high, tilt, long_way, clockwise, end):
    """Points along a part of an ellipse. These are the steps in the SVG standard, appendix B.2.4."""
    wide, high, tilt = abs(wide), abs(high), math.radians(tilt)
    if not wide or not high or start == end:
        return [end]
    cos, sin = math.cos(tilt), math.sin(tilt)
    half_x, half_y = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    x, y = cos * half_x + sin * half_y, cos * half_y - sin * half_x
    grow = max(1, math.sqrt((x / wide) ** 2 + (y / high) ** 2))  # when it is too small to reach
    wide, high = wide * grow, high * grow
    below = (wide * y) ** 2 + (high * x) ** 2
    factor = math.sqrt(max(0, (wide * high) ** 2 - below) / below) * (-1 if bool(long_way) == bool(clockwise) else 1)
    mid_x, mid_y = factor * wide * y / high, -factor * high * x / wide
    first = math.atan2((y - mid_y) / high, (x - mid_x) / wide)
    turn = math.atan2((-y - mid_y) / high, (-x - mid_x) / wide) - first
    if clockwise and turn < 0:
        turn += 2 * math.pi
    elif not clockwise and turn > 0:
        turn -= 2 * math.pi
    centre_x = cos * mid_x - sin * mid_y + (start[0] + end[0]) / 2
    centre_y = sin * mid_x + cos * mid_y + (start[1] + end[1]) / 2
    points = []
    for n in range(1, SMOOTH + 1):
        a, b = wide * math.cos(first + turn * n / SMOOTH), high * math.sin(first + turn * n / SMOOTH)
        points.append((centre_x + cos * a - sin * b, centre_y + sin * a + cos * b))
    return points


def curve(corners):
    """Points along a curve, found by going part of the way between its corners, again and again."""
    points = []
    for n in range(1, SMOOTH // 2 + 1):
        t, left = n / (SMOOTH // 2), corners
        while len(left) > 1:
            left = [(a + (c - a) * t, b + (d - b) * t) for (a, b), (c, d) in zip(left, left[1:])]
        points += left
    return points
