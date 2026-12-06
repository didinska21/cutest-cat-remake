"""Draw a cozy kitten portrait using only Python's standard library.

All artwork is rasterized at twice the final resolution, box filtered, and
encoded as a deterministic RGB PNG. Set ENTRY_OUTPUT to choose its destination.
"""

import math
import os
from pathlib import Path
import struct
import zlib


SIZE = 1024
SCALE = 2
TAU = math.pi * 2.0


def rgb(value):
    """Read a six-digit palette color."""
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


CREAM = rgb("fff0d2")
CREAM_LIGHT = rgb("fff7e2")
FUR = rgb("f7a54d")
FUR_LIGHT = rgb("ffc278")
FUR_EDGE = rgb("ce874e")
STRIPE = rgb("df8a3e")
INK = rgb("674438")
PINK = rgb("e99ca5")


class Canvas:
    """An RGB canvas with scanline fills in logical, 1024-square coordinates."""

    def __init__(self):
        self.width = SIZE * SCALE
        self.height = SIZE * SCALE
        self.stride = self.width * 3
        self.pixels = bytearray(self.stride * self.height)
        self._rows = {}

    def _row(self, color):
        # The cache is only looked up by key; its iteration order is never used.
        if color not in self._rows:
            self._rows[color] = bytes(color) * self.width
        return self._rows[color]

    def _span(self, y, left, right, row):
        left = max(0, left)
        right = min(self.width, right)
        if left < right:
            start = y * self.stride + left * 3
            length = (right - left) * 3
            self.pixels[start:start + length] = row[:length]

    def gradient_background(self, top, bottom):
        denominator = self.height - 1
        for y in range(self.height):
            color = tuple(
                (a * (denominator - y) + b * y + denominator // 2)
                // denominator
                for a, b in zip(top, bottom)
            )
            start = y * self.stride
            self.pixels[start:start + self.stride] = bytes(color) * self.width

    def rect(self, x, y, width, height, color):
        left = math.ceil(x * SCALE - 0.5)
        right = math.ceil((x + width) * SCALE - 0.5)
        top = max(0, math.ceil(y * SCALE - 0.5))
        bottom = min(self.height, math.ceil((y + height) * SCALE - 0.5))
        row = self._row(color)
        for py in range(top, bottom):
            self._span(py, left, right, row)

    def ellipse(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        cx, cy, rx, ry = cx * SCALE, cy * SCALE, rx * SCALE, ry * SCALE
        top = max(0, math.ceil(cy - ry - 0.5))
        bottom = min(self.height, math.ceil(cy + ry - 0.5))
        row = self._row(color)
        for y in range(top, bottom):
            dy = (y + 0.5 - cy) / ry
            half = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self._span(y, math.ceil(cx - half - 0.5),
                       math.ceil(cx + half - 0.5), row)

    def circle(self, x, y, radius, color):
        self.ellipse(x, y, radius, radius, color)

    def rounded_rect(self, x, y, width, height, radius, color):
        radius = min(radius, width / 2, height / 2)
        if radius <= 0:
            self.rect(x, y, width, height, color)
            return
        x, y, width, height, radius = (
            v * SCALE for v in (x, y, width, height, radius)
        )
        top = max(0, math.ceil(y - 0.5))
        bottom = min(self.height, math.ceil(y + height - 0.5))
        row = self._row(color)
        for py in range(top, bottom):
            sample = py + 0.5
            distance = max(y + radius - sample,
                           sample - (y + height - radius), 0.0)
            inset = radius - math.sqrt(max(0.0, radius * radius
                                           - distance * distance))
            self._span(py, math.ceil(x + inset - 0.5),
                       math.ceil(x + width - inset - 0.5), row)

    def polygon(self, points, color):
        """Even-odd polygon fill with a sorted active edge table."""
        if len(points) < 3:
            return
        points = [(x * SCALE, y * SCALE) for x, y in points]
        edges = []
        for i, (x0, y0) in enumerate(points):
            x1, y1 = points[(i + 1) % len(points)]
            if y0 == y1:
                continue
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            first = max(0, math.ceil(y0 - 0.5))
            last = min(self.height, math.ceil(y1 - 0.5))
            if first < last:
                slope = (x1 - x0) / (y1 - y0)
                crossing = x0 + (first + 0.5 - y0) * slope
                edges.append((first, last, crossing, slope))
        if not edges:
            return
        edges.sort()
        active = []
        next_edge = 0
        row = self._row(color)
        for y in range(edges[0][0], max(edge[1] for edge in edges)):
            active = [edge for edge in active if y < edge[0]]
            while next_edge < len(edges) and edges[next_edge][0] == y:
                _, last, crossing, slope = edges[next_edge]
                active.append([last, crossing, slope])
                next_edge += 1
            crossings = sorted(edge[1] for edge in active)
            for i in range(0, len(crossings) - 1, 2):
                self._span(y, math.ceil(crossings[i] - 0.5),
                           math.ceil(crossings[i + 1] - 0.5), row)
            for edge in active:
                edge[1] += edge[2]

    def thick_polyline(self, points, width, color, closed=False):
        """Round-ended strokes made from filled quads and circular joins."""
        if not points or width <= 0:
            return
        radius = width / 2
        pairs = list(zip(points, points[1:]))
        if closed:
            pairs.append((points[-1], points[0]))
        for (x0, y0), (x1, y1) in pairs:
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            nx, ny = -dy * radius / length, dx * radius / length
            self.polygon(((x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                          (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)), color)
        for x, y in points:
            self.circle(x, y, radius, color)

    def soft_ellipse(self, cx, cy, rx, ry, color, opacity):
        """Small, smoothly fading alpha elements; opaque art uses row fills."""
        cx, cy, rx, ry = cx * SCALE, cy * SCALE, rx * SCALE, ry * SCALE
        top = max(0, math.ceil(cy - ry - 0.5))
        bottom = min(self.height, math.ceil(cy + ry - 0.5))
        pixels, stride = self.pixels, self.stride
        red, green, blue = color
        for y in range(top, bottom):
            dy = (y + 0.5 - cy) / ry
            available = 1.0 - dy * dy
            half = rx * math.sqrt(max(0.0, available))
            left = max(0, math.ceil(cx - half - 0.5))
            right = min(self.width, math.ceil(cx + half - 0.5))
            index = y * stride + left * 3
            for x in range(left, right):
                dx = (x + 0.5 - cx) / rx
                fade = max(0.0, available - dx * dx)
                alpha = int(opacity * fade * fade + 0.5)
                if alpha:
                    inverse = 255 - alpha
                    pixels[index] = (pixels[index] * inverse + red * alpha + 127) // 255
                    pixels[index + 1] = (pixels[index + 1] * inverse + green * alpha + 127) // 255
                    pixels[index + 2] = (pixels[index + 2] * inverse + blue * alpha + 127) // 255
                index += 3

    def downsample(self):
        """Average each exact 2-by-2 block, rounding to the nearest byte."""
        source = self.pixels
        output = bytearray(SIZE * SIZE * 3)
        target_stride = SIZE * 3
        for y in range(SIZE):
            top = y * 2 * self.stride
            bottom = top + self.stride
            destination = y * target_stride
            for x in range(SIZE):
                a, b = top + x * 6, bottom + x * 6
                for channel in range(3):
                    output[destination + channel] = (
                        source[a + channel] + source[a + channel + 3]
                        + source[b + channel] + source[b + channel + 3] + 2
                    ) // 4
                destination += 3
        return output


def bezier(p0, p1, p2, p3, steps=24):
    points = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        points.append((s**3 * p0[0] + 3 * s*s*t * p1[0]
                       + 3 * s*t*t * p2[0] + t**3 * p3[0],
                       s**3 * p0[1] + 3 * s*s*t * p1[1]
                       + 3 * s*t*t * p2[1] + t**3 * p3[1]))
    return points


def path(start, *segments):
    """Build a smooth shape from cubic triples or single straight endpoints."""
    points = [start]
    for segment in segments:
        if len(segment) == 2 and isinstance(segment[0], (int, float)):
            points.append(segment)
        else:
            points.extend(bezier(points[-1], *segment)[1:])
    return points


def shape(canvas, points, fill, outline=None, width=4):
    canvas.polygon(points, fill)
    if outline is not None:
        canvas.thick_polyline(points, width, outline, closed=True)


def curve(canvas, start, segments, width, color):
    canvas.thick_polyline(path(start, *segments), width, color)


def heart(canvas, cx, cy, size, color, tilt=0.0):
    points = path((0, 0.82),
                  ((-0.28, 0.55), (-1.02, 0.06), (-0.88, -0.46)),
                  ((-0.77, -0.99), (-0.19, -1.04), (0, -0.57)),
                  ((0.24, -1.04), (0.81, -0.97), (0.91, -0.45)),
                  ((1.01, 0.06), (0.29, 0.55), (0, 0.82)))
    cosine, sine = math.cos(tilt), math.sin(tilt)
    canvas.polygon([(cx + size * (x * cosine - y * sine),
                     cy + size * (x * sine + y * cosine))
                    for x, y in points], color)


def sparkle(canvas, x, y, radius, color):
    canvas.polygon(((x, y - radius), (x + radius * 0.24, y - radius * 0.24),
                    (x + radius * 0.70, y), (x + radius * 0.24, y + radius * 0.24),
                    (x, y + radius), (x - radius * 0.24, y + radius * 0.24),
                    (x - radius * 0.70, y), (x - radius * 0.24, y - radius * 0.24)),
                   color)


def draw_room(c):
    c.gradient_background(rgb("fff5e1"), rgb("f4c6ad"))

    # A softly lit, deep window recess.
    c.rounded_rect(107, 100, 566, 448, 43, rgb("e7bda0"))
    c.rounded_rect(102, 91, 566, 448, 43, rgb("fff9e9"))
    c.rounded_rect(120, 109, 530, 410, 29, rgb("b5d7df"))
    c.rounded_rect(126, 115, 518, 398, 24, rgb("cee7e9"))
    c.rounded_rect(132, 122, 506, 185, 18, rgb("c4e2e7"))

    c.soft_ellipse(533, 209, 91, 91, rgb("fff0b1"), 105)
    c.circle(533, 209, 46, rgb("f8d48a"))
    c.circle(531, 205, 40, rgb("ffe5a1"))
    c.ellipse(518, 190, 12, 7, rgb("fff0be"))
    for x, y, rx, ry in ((229, 236, 71, 19), (215, 223, 26, 23),
                          (246, 219, 29, 25), (282, 235, 29, 17),
                          (571, 367, 59, 16), (551, 356, 25, 22),
                          (584, 352, 27, 26), (614, 366, 22, 17)):
        c.ellipse(x, y, rx, ry, rgb("eff8f2"))
    c.rect(371, 112, 14, 402, rgb("fff8e6"))
    c.rect(126, 304, 518, 13, rgb("fff8e6"))
    c.rect(371, 112, 3, 402, rgb("e8d8bb"))
    c.rect(126, 314, 518, 3, rgb("e8d8bb"))
    c.rounded_rect(90, 521, 591, 22, 10, rgb("d6ab8d"))
    c.rounded_rect(84, 515, 602, 19, 9, rgb("fff2d8"))

    # The drapes gather at little peach ties.
    left = path((110, 100),
                ((137, 92), (176, 92), (204, 100)),
                ((201, 180), (181, 269), (158, 319)),
                ((156, 383), (167, 456), (178, 509)),
                ((150, 523), (117, 523), (95, 511)),
                ((107, 401), (105, 236), (110, 100)))
    shape(c, left, rgb("fff2d9"), rgb("ead3b5"), 2.5)
    curve(c, (137, 112), (((145, 181), (136, 263), (133, 310)),),
          5, rgb("f2dfc2"))
    curve(c, (182, 110), (((178, 190), (156, 280), (148, 312)),),
          4, rgb("f1ddbe"))
    curve(c, (132, 342), (((129, 395), (135, 468), (143, 506)),),
          4, rgb("f1ddbe"))
    c.rounded_rect(108, 314, 52, 14, 6, rgb("e8b897"))
    c.rounded_rect(109, 314, 50, 5, 2, rgb("f3c9a8"))
    right = [(770 - x, y) for x, y in left]
    shape(c, right, rgb("fff2d9"), rgb("ead3b5"), 2.5)
    curve(c, (635, 112), (((626, 188), (631, 264), (638, 310)),),
          5, rgb("f2dfc2"))
    curve(c, (591, 111), (((595, 185), (616, 279), (621, 312)),),
          4, rgb("f1ddbe"))
    c.rounded_rect(610, 314, 52, 14, 6, rgb("e8b897"))
    c.thick_polyline(((91, 91), (679, 91)), 8, rgb("d3a789"))
    c.circle(84, 91, 9, rgb("d3a789"))
    c.circle(686, 91, 9, rgb("d3a789"))

    # A small framed love note on the wall.
    c.thick_polyline(((799, 141), (849, 103), (900, 141)), 2, rgb("cba087"))
    c.circle(849, 104, 3, rgb("b78b72"))
    c.rounded_rect(782, 141, 139, 154, 15, rgb("e0b396"))
    c.rounded_rect(776, 135, 139, 154, 15, rgb("c89371"))
    c.rounded_rect(782, 140, 127, 143, 11, rgb("e7b98b"))
    c.rounded_rect(792, 150, 107, 123, 5, rgb("fff5df"))
    c.rounded_rect(799, 157, 93, 109, 3, rgb("f8e5ce"))
    heart(c, 846, 211, 29, rgb("db9290"), -0.10)
    heart(c, 840, 204, 8, rgb("efb5a7"), -0.10)
    c.circle(809, 167, 2, rgb("fff8e6"))
    c.circle(882, 257, 2, rgb("e2c6a7"))

    # Baseboard and broad wooden planks.
    c.rect(0, 753, 1024, 271, rgb("e7b48e"))
    c.rect(0, 738, 1024, 16, rgb("dfb18f"))
    c.rect(0, 736, 1024, 9, rgb("ffe1bc"))
    c.rect(0, 755, 1024, 3, rgb("d9a282"))
    for y in (813, 886, 974):
        c.rect(0, y, 1024, 2, rgb("dca681"))
        c.rect(0, y + 2, 1024, 2, rgb("edbe98"))
    for x, y, end in ((191, 758, 813), (777, 758, 813),
                       (73, 815, 886), (950, 815, 886),
                       (293, 888, 974), (721, 976, 1024)):
        c.rect(x, y, 2, end - y, rgb("dca681"))
    for x, y in ((36, 784), (908, 788), (32, 936), (882, 1001)):
        curve(c, (x, y), (((x + 34, y - 4), (x + 57, y + 3), (x + 86, y)),),
              1.5, rgb("dba480"))


def draw_rug(c):
    c.soft_ellipse(519, 888, 435, 116, rgb("aa745d"), 61)
    rings = ((423, 111, "bd7965"), (416, 106, "d6947c"),
             (405, 99, "edb599"), (393, 92, "bb7766"),
             (382, 86, "dd9b86"), (370, 79, "f1c4a5"),
             (358, 73, "cc8977"), (346, 67, "e8ac95"),
             (334, 61, "edb69b"))
    for rx, ry, color in rings:
        c.ellipse(520, 868, rx, ry, rgb(color))
    # Paired diagonal stitches suggest a woven braid around the oval.
    for rx, ry, count in ((410, 101, 116), (375, 82, 106), (351, 70, 100)):
        for i in range(count):
            angle = TAU * i / count
            x, y = 520 + rx * math.cos(angle), 868 + ry * math.sin(angle)
            tx, ty = -rx * math.sin(angle), ry * math.cos(angle)
            length = math.hypot(tx, ty)
            tx, ty = tx / length, ty / length
            nx, ny = ty, -tx
            a = (x - tx * 4 - nx * 2.6, y - ty * 4 - ny * 2.6)
            b = (x + nx * 0.5, y + ny * 0.5)
            d = (x + tx * 4 - nx * 2.6, y + ty * 4 - ny * 2.6)
            color = rgb("f5c8a7") if i % 2 == 0 else rgb("a96659")
            c.thick_polyline((a, b, d), 2.1, color)


def leaf(c, start, end, width, color, vein=True):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy * width / length, dx * width / length
    points = path(start,
                  ((start[0] + dx * 0.15 + nx, start[1] + dy * 0.15 + ny),
                   (start[0] + dx * 0.82 + nx, start[1] + dy * 0.82 + ny), end),
                  ((start[0] + dx * 0.82 - nx, start[1] + dy * 0.82 - ny),
                   (start[0] + dx * 0.15 - nx, start[1] + dy * 0.15 - ny), start))
    c.polygon(points, color)
    if vein:
        c.thick_polyline((start, (start[0] + dx * 0.77, start[1] + dy * 0.77)),
                         1.6, rgb("b7c18b"))


def draw_plant(c):
    c.soft_ellipse(131, 824, 62, 12, rgb("a27d61"), 60)
    curve(c, (132, 754), (((123, 693), (150, 641), (132, 589)),),
          5, rgb("7f9b75"))
    curve(c, (132, 747), (((111, 694), (89, 666), (77, 641)),),
          4, rgb("7f9b75"))
    curve(c, (138, 728), (((160, 690), (181, 665), (177, 631)),),
          4, rgb("7f9b75"))
    for start, end, width, color in (
            ((130, 674), (94, 620), 18, "91ab83"),
            ((135, 650), (164, 599), 18, "9db68a"),
            ((136, 618), (122, 574), 16, "a6bb90"),
            ((111, 698), (65, 669), 17, "9db68a"),
            ((151, 706), (199, 675), 18, "8ca77e"),
            ((172, 664), (194, 624), 15, "aec298")):
        leaf(c, start, end, width, rgb(color))
    shape(c, path((85, 750), (177, 750), (164, 810),
                  ((148, 826), (113, 826), (98, 810)), (85, 750)),
          rgb("d28b70"), rgb("b77c65"), 3)
    shape(c, path((90, 753), (173, 753), (161, 806),
                  ((147, 817), (116, 817), (103, 806)), (90, 753)),
          rgb("e4a084"))
    c.rounded_rect(80, 741, 102, 20, 7, rgb("be8069"))
    c.rounded_rect(81, 739, 100, 15, 6, rgb("efb296"))
    heart(c, 132, 787, 13, rgb("f9d0b4"))


def draw_tail(c):
    points = path((452, 819),
                  ((383, 844), (285, 844), (265, 784)),
                  ((243, 723), (269, 676), (305, 688)),
                  ((340, 697), (333, 735), (311, 741)))
    c.thick_polyline(points, 87, FUR_EDGE)
    c.thick_polyline(points, 78, FUR)
    # Each stripe follows a short portion of the tail's own centerline.
    for first, last in ((12, 15), (23, 26), (32, 35), (45, 48), (57, 60)):
        left, right = [], []
        for i in range(first, last + 1):
            x, y = points[i]
            p, q = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
            dx, dy = q[0] - p[0], q[1] - p[1]
            length = math.hypot(dx, dy)
            nx, ny = -dy * 37 / length, dx * 37 / length
            left.append((x + nx, y + ny))
            right.append((x - nx, y - ny))
        c.polygon(left + right[::-1], STRIPE)
    curve(c, (378, 829), (((333, 836), (289, 818), (280, 791)),),
          4, FUR_LIGHT)
    c.ellipse(310, 739, 21, 16, FUR_LIGHT)


def draw_body(c):
    c.soft_ellipse(487, 866, 212, 42, rgb("98644e"), 96)
    draw_tail(c)
    c.ellipse(504, 728, 163, 161, FUR_EDGE)
    c.ellipse(503, 724, 158, 157, FUR)
    c.ellipse(484, 699, 136, 123, FUR_LIGHT)
    # Small flank stripes peek out around the soft cream bib.
    for points in (
            path((355, 708), ((377, 706), (400, 719), (405, 732)),
                 ((385, 734), (367, 728), (351, 720))),
            path((350, 749), ((373, 744), (398, 757), (403, 769)),
                 ((381, 773), (362, 768), (349, 761))),
            path((631, 722), ((608, 721), (589, 736), (585, 748)),
                 ((605, 749), (626, 741), (643, 734))),
            path((648, 761), ((622, 756), (603, 772), (599, 784)),
                 ((619, 785), (639, 778), (653, 771)))):
        c.polygon(points, STRIPE)
    c.ellipse(503, 759, 113, 112, CREAM)
    c.ellipse(495, 750, 99, 101, rgb("fff3d8"))
    c.polygon(((424, 661), (445, 645), (456, 670), (475, 652),
               (486, 675), (507, 655), (520, 677), (548, 655),
               (567, 680), (551, 715), (444, 712)), CREAM)

    # The grounded foreleg and two squishy feet.
    leg = path((414, 695), (((400, 740), (398, 791), (410, 841))))
    c.thick_polyline(leg, 74, FUR_EDGE)
    c.thick_polyline(leg, 66, CREAM)
    curve(c, (397, 728), (((393, 765), (397, 803), (405, 825)),),
          8, rgb("f8dfb8"))
    c.ellipse(578, 847, 60, 37, FUR_EDGE)
    c.ellipse(578, 844, 57, 34, CREAM)
    c.ellipse(415, 855, 58, 36, FUR_EDGE)
    c.ellipse(415, 852, 55, 33, CREAM_LIGHT)
    c.ellipse(575, 837, 42, 20, CREAM_LIGHT)
    for x, y in ((400, 860), (422, 861), (564, 853), (585, 853)):
        curve(c, (x, y - 4), (((x - 2, y + 1), (x - 2, y + 6), (x, y + 9)),),
              2.7, rgb("d8b38b"))

    # Red ribbon collar, mostly tucked under the cheeks.
    collar = path((385, 635),
                  ((441, 655), (549, 657), (603, 636)), (593, 667),
                  ((537, 690), (443, 689), (397, 667)), (385, 635))
    shape(c, collar, rgb("d77165"), rgb("b45d50"), 3)
    curve(c, (403, 661), (((451, 677), (539, 678), (585, 661)),),
          3, rgb("ed9680"))


def yarn_thread():
    return path((823, 779),
                ((807, 739), (768, 763), (775, 719)),
                ((782, 680), (843, 700), (853, 652)),
                ((861, 612), (811, 603), (806, 566)),
                ((802, 537), (832, 515), (806, 489)),
                ((788, 471), (756, 485), (757, 508)))


def draw_raised_paw(c):
    arm = path((618, 699),
               ((667, 690), (694, 642), (707, 595)),
               ((713, 578), (724, 567), (738, 558)))
    c.thick_polyline(arm, 83, FUR_EDGE)
    c.thick_polyline(arm, 75, FUR_LIGHT)
    curve(c, (630, 692), (((673, 669), (686, 624), (706, 587)),),
          38, CREAM)
    paw = path((694, 574),
               ((690, 551), (694, 534), (704, 524)),
               ((694, 506), (700, 488), (713, 489)),
               ((724, 488), (727, 500), (731, 512)),
               ((727, 490), (737, 479), (750, 483)),
               ((763, 487), (762, 503), (759, 516)),
               ((771, 500), (786, 501), (789, 513)),
               ((791, 525), (779, 538), (775, 547)),
               ((786, 561), (773, 586), (753, 596)),
               ((731, 608), (707, 595), (694, 574)))
    shape(c, paw, CREAM_LIGHT, FUR_EDGE, 3.5)
    c.ellipse(741, 557, 20, 18, rgb("edafb0"))
    c.ellipse(740, 560, 17, 14, rgb("e99ca5"))
    c.ellipse(712, 521, 8, 10, PINK)
    c.ellipse(743, 513, 8, 10, PINK)
    c.ellipse(770, 532, 7, 9, PINK)
    c.ellipse(735, 551, 5, 3, rgb("f8c5bf"))
    # The yarn disappears into the space between two little toes.
    curve(c, (759, 493), (((755, 499), (756, 505), (757, 510)),),
          4, rgb("c87f91"))


def draw_ears(c):
    ear = path((304, 381),
               ((281, 347), (271, 282), (273, 239)),
               ((273, 219), (281, 210), (296, 222)),
               ((337, 251), (364, 285), (387, 324)), (304, 381))
    shape(c, ear, FUR, FUR_EDGE, 4.5)
    inner = path((302, 337),
                 ((291, 313), (287, 269), (289, 245)),
                 ((313, 261), (339, 291), (354, 320)),
                 ((332, 318), (314, 324), (302, 337)))
    shape(c, inner, rgb("eba39d"), rgb("e19485"), 2)
    c.polygon(((286, 280), (302, 292), (292, 300), (310, 310), (298, 315)),
              rgb("ffe8c4"))
    ear2 = path((583, 326),
                ((613, 282), (651, 244), (672, 236)),
                ((687, 229), (695, 238), (692, 256)),
                ((690, 305), (678, 350), (652, 383)), (583, 326))
    shape(c, ear2, FUR, FUR_EDGE, 4.5)
    inner2 = path((617, 324),
                  ((635, 294), (657, 270), (676, 256)),
                  ((676, 283), (665, 318), (654, 337)),
                  ((641, 329), (630, 325), (617, 324)))
    shape(c, inner2, rgb("eba39d"), rgb("e19485"), 2)
    c.polygon(((682, 288), (666, 300), (675, 307), (657, 315), (669, 322)),
              rgb("ffe8c4"))


def draw_eye(c, x, y):
    c.ellipse(x, y + 3, 54, 69, rgb("f4d9ac"))
    c.ellipse(x, y, 51, 67, rgb("674232"))
    c.ellipse(x, y - 1, 48, 64, rgb("513228"))
    c.ellipse(x, y + 20, 42, 43, rgb("8f5936"))
    c.ellipse(x, y + 34, 30, 23, rgb("b58148"))
    c.ellipse(x + 3, y - 10, 33, 48, rgb("35252a"))
    c.ellipse(x - 13, y - 26, 19, 22, rgb("fffdf2"))
    c.circle(x + 18, y + 4, 9, rgb("fffaf0"))
    c.circle(x - 21, y + 28, 4.5, rgb("ffe6bb"))
    curve(c, (x - 34, y - 48),
          (((x - 28, y - 59), (x - 8, y - 67), (x + 7, y - 64)),),
          4.5, rgb("62402f"))


def draw_head(c):
    draw_ears(c)
    head = path((491, 292),
                ((389, 283), (310, 326), (287, 399)),
                ((274, 434), (273, 471), (278, 495)),
                (265, 510), (281, 516),
                ((273, 532), (273, 543), (281, 550)),
                (267, 560), (288, 565),
                ((312, 623), (395, 658), (489, 658)),
                ((590, 658), (675, 625), (700, 567)),
                (721, 561), (705, 549),
                ((713, 532), (714, 521), (703, 510)),
                (717, 498), (703, 491),
                ((707, 458), (703, 421), (690, 390)),
                ((662, 325), (590, 284), (491, 292)))
    shape(c, head, CREAM, FUR_EDGE, 4.5)
    # Apricot patches hug the silhouette, leaving a broad cream face.
    cap_left = path((289, 415),
                    ((291, 363), (339, 317), (404, 303)),
                    ((438, 295), (471, 294), (489, 296)),
                    ((481, 324), (470, 350), (443, 361)),
                    ((419, 373), (398, 362), (371, 372)),
                    ((337, 382), (323, 416), (289, 415)))
    c.polygon(cap_left, FUR_LIGHT)
    cap_right = path((546, 297),
                     ((610, 305), (668, 341), (691, 403)),
                     ((664, 411), (642, 382), (615, 369)),
                     ((592, 357), (565, 372), (550, 346)),
                     ((540, 329), (539, 312), (546, 297)))
    c.polygon(cap_right, FUR_LIGHT)
    # The central tabby marks taper into the forehead.
    for points in (
            path((447, 298), ((445, 318), (451, 343), (463, 355)),
                 ((471, 361), (474, 356), (469, 347)),
                 ((462, 329), (464, 312), (467, 296))),
            path((483, 296), ((481, 318), (483, 348), (490, 365)),
                 ((494, 372), (502, 365), (502, 355)),
                 ((500, 334), (501, 312), (504, 295))),
            path((521, 296), ((522, 318), (519, 340), (514, 351)),
                 ((511, 361), (518, 362), (524, 354)),
                 ((537, 337), (541, 315), (540, 298)))):
        c.polygon(points, STRIPE)

    cheek = path((283, 447),
                 ((307, 444), (326, 465), (329, 496)),
                 ((330, 524), (312, 546), (288, 549)),
                 (282, 534), (290, 517), (279, 507), (286, 493), (283, 447))
    c.polygon(cheek, rgb("ffca86"))
    c.polygon([(982 - x, y) for x, y in cheek], rgb("ffca86"))
    for mirror in (False, True):
        for start_y, end_y in ((459, 474), (491, 501), (522, 525)):
            points = path((283, start_y),
                          ((298, start_y), (313, end_y - 2), (320, end_y + 5)),
                          ((307, end_y + 8), (294, end_y + 5), (282, start_y + 12)))
            if mirror:
                points = [(982 - x, y) for x, y in points]
            else:
                points = [(320 - (320 - x) * 0.75, y) for x, y in points]
            c.polygon(points, STRIPE)

    # Two restrained brow marks give the kitten an eager expression.
    curve(c, (367, 400), (((380, 390), (394, 389), (408, 394)),),
          5, rgb("d69a60"))
    curve(c, (563, 394), (((578, 388), (594, 390), (606, 400)),),
          5, rgb("d69a60"))
    draw_eye(c, 401, 480)
    draw_eye(c, 576, 480)

    c.soft_ellipse(343, 555, 48, 29, rgb("e99193"), 125)
    c.soft_ellipse(636, 555, 48, 29, rgb("e99193"), 125)
    c.soft_ellipse(345, 553, 29, 17, rgb("f29a9e"), 65)
    c.soft_ellipse(634, 553, 29, 17, rgb("f29a9e"), 65)
    c.ellipse(459, 565, 47, 33, CREAM_LIGHT)
    c.ellipse(520, 565, 47, 33, CREAM_LIGHT)
    c.ellipse(490, 616, 48, 17, rgb("fff6df"))

    nose = path((479, 534),
                ((483, 531), (496, 531), (501, 534)),
                ((505, 537), (494, 547), (490, 549)),
                ((485, 547), (474, 538), (479, 534)))
    shape(c, nose, rgb("df8a91"), rgb("c17b7c"), 1.7)
    c.ellipse(486, 536, 5, 2.2, rgb("ffd2c5"))
    c.thick_polyline(((490, 549), (490, 558)), 3, INK)
    curve(c, (490, 557), (((482, 573), (463, 574), (456, 561)),), 3.5, INK)
    curve(c, (490, 557), (((499, 573), (517, 574), (524, 561)),), 3.5, INK)
    for x, y in ((439, 551), (446, 564), (535, 551), (529, 564)):
        c.circle(x, y, 1.9, rgb("d7ab83"))

    # Fine, sweeping whiskers, separated from the eye outlines.
    whisker_color = rgb("8c6653")
    for start, control1, control2, end in (
            ((332, 551), (310, 541), (280, 535), (250, 534)),
            ((329, 566), (302, 565), (275, 567), (248, 573)),
            ((336, 579), (309, 585), (286, 595), (268, 607)),
            ((647, 551), (670, 541), (693, 538), (717, 540)),
            ((650, 566), (676, 565), (694, 569), (715, 576)),
            ((644, 580), (665, 586), (682, 595), (696, 605))):
        curve(c, start, ((control1, control2, end),), 2.6, whisker_color)


def draw_bell(c):
    c.circle(490, 668, 8, rgb("bc8644"))
    c.circle(490, 668, 4.5, rgb("f9d27f"))
    c.circle(490, 691, 25, rgb("b9823d"))
    c.circle(490, 689, 22, rgb("efbc5b"))
    c.circle(487, 684, 17, rgb("ffda7a"))
    c.ellipse(481, 678, 6, 4, rgb("fff0b1"))
    curve(c, (472, 692), (((481, 696), (499, 696), (508, 692)),),
          2, rgb("d99b43"))
    c.circle(490, 698, 4, rgb("986638"))
    c.thick_polyline(((490, 699), (490, 708)), 2.4, rgb("986638"))


def draw_yarn_ball(c):
    cx, cy, radius = 828, 840, 73
    c.soft_ellipse(833, 904, 90, 21, rgb("98644e"), 86)
    c.circle(cx, cy, radius + 3, rgb("ba7180"))
    c.circle(cx, cy - 1, radius, rgb("e69aa8"))
    c.ellipse(cx - 13, cy - 19, 52, 48, rgb("efacb7"))

    def winding(normal, offsets, dark, light):
        # Project latitude circles on a sphere, retaining only the front half.
        length = math.sqrt(sum(v * v for v in normal))
        nx, ny, nz = (v / length for v in normal)
        planar = math.hypot(nx, ny)
        ux, uy = -ny / planar, nx / planar
        vx, vy, vz = -nz * uy, nz * ux, nx * uy - ny * ux
        for offset in offsets:
            ring_radius = math.sqrt(1.0 - offset * offset)
            runs, current = [], []
            for step in range(181):
                t = TAU * step / 180
                a, b = ring_radius * math.cos(t), ring_radius * math.sin(t)
                x = offset * nx + a * ux + b * vx
                y = offset * ny + a * uy + b * vy
                z = offset * nz + b * vz
                if z >= 0:
                    current.append((cx + (radius - 2) * x,
                                    cy + (radius - 2) * y))
                elif current:
                    runs.append(current)
                    current = []
            if current:
                runs.append(current)
            # Join a visible arc that crosses the angular sampling seam.
            if len(runs) > 1 and runs[0][0] == runs[-1][-1]:
                runs[0] = runs[-1][:-1] + runs[0]
                runs.pop()
            for run in runs:
                c.thick_polyline(run, 4.5, dark)
                c.thick_polyline([(x - 0.6, y - 1.0) for x, y in run], 1.6, light)

    winding((0.72, -0.48, 0.50), (-0.80, -0.57, -0.32, -0.06, 0.20, 0.46, 0.70, 0.88),
            rgb("c47b8d"), rgb("f9c4ca"))
    winding((0.48, 0.76, 0.45), (-0.72, -0.48, -0.23, 0.03),
            rgb("ca8091"), rgb("fbd0d2"))
    c.soft_ellipse(805, 809, 31, 24, rgb("fff3e8"), 40)
    # A tiny loose end resting on the rug.
    curve(c, (879, 889),
          (((908, 893), (903, 921), (875, 924)),
           ((855, 927), (857, 911), (873, 914))),
          4.5, rgb("c47b8d"))
    curve(c, (879, 888),
          (((908, 892), (903, 920), (875, 923)),
           ((855, 926), (857, 910), (873, 913))),
          1.5, rgb("f5bcc2"))


def draw_decorations(c):
    for x, y, size, color, tilt in (
            (724, 186, 18, "e8aaa1", 0.20),
            (794, 365, 25, "e89d9d", -0.23),
            (222, 425, 15, "e9ad9f", -0.24),
            (890, 476, 13, "e8b099", 0.20),
            (191, 552, 11, "eaa79b", -0.20)):
        heart(c, x, y, size, rgb(color), tilt)
    for x, y, radius, color in (
            (228, 148, 13, "fff8e6"), (731, 300, 15, "fff9de"),
            (899, 363, 13, "fff7dc"), (208, 338, 10, "fff9e8"),
            (176, 480, 11, "fff4d5"), (862, 582, 16, "fff5d1"),
            (201, 697, 12, "fff0cc"), (929, 728, 12, "fff3ce"),
            (688, 784, 10, "fff2d3")):
        sparkle(c, x, y, radius, rgb(color))
    for x, y, radius in ((744, 234, 3), (767, 392, 3), (875, 391, 2.5),
                         (217, 470, 2.5), (902, 620, 3), (919, 688, 2.5),
                         (195, 387, 3), (719, 752, 2.5)):
        c.circle(x, y, radius, rgb("fff2d7"))


def encode_png(width, height, pixels):
    """Encode RGB scanlines with PNG Sub filtering and fixed zlib settings."""
    stride = width * 3
    scanlines = bytearray(height * (stride + 1))
    for y in range(height):
        source = y * stride
        target = y * (stride + 1)
        scanlines[target] = 1  # Sub filter: byte differences from the left pixel.
        scanlines[target + 1:target + 4] = pixels[source:source + 3]
        for x in range(3, stride):
            scanlines[target + 1 + x] = (pixels[source + x]
                                         - pixels[source + x - 3]) & 255

    def chunk(kind, data):
        checksum = zlib.crc32(data, zlib.crc32(kind)) & 0xffffffff
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(scanlines, 9)) + chunk(b"IEND", b""))


def main():
    canvas = Canvas()
    draw_room(canvas)
    draw_rug(canvas)
    draw_plant(canvas)
    draw_decorations(canvas)
    strand = yarn_thread()
    canvas.thick_polyline(strand, 5, rgb("c68090"))
    canvas.thick_polyline([(x - 0.7, y - 0.5) for x, y in strand],
                          1.8, rgb("f8c5c7"))
    draw_body(canvas)
    draw_raised_paw(canvas)
    draw_head(canvas)
    draw_bell(canvas)
    draw_yarn_ball(canvas)
    output = Path(os.environ.get("ENTRY_OUTPUT", "/output/entry.png"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(encode_png(SIZE, SIZE, canvas.downsample()))
    print(output)


if __name__ == "__main__":
    main()
