#!/usr/bin/env python3
"""Melody in Frame: render the SYMPHONY Prelude "Your Melody" card.

Pure Python standard library. Draws a 1024x1024 PNG showing the eight
notes of Prelude Pass No. 451 on a treble staff and writes it to
$MAKEFUN_OUTPUT_DIR/entry.png (falling back to ./output/entry.png).
The render is fully deterministic: no clocks, no randomness, no
network, no third-party packages.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- data

MELODY_NO = 451

# (note name, diatonic step, beats). Diatonic step counts natural-note
# positions with C4 = 28, so each step is one letter name upward and a
# staff line or space is exactly one step.
NOTES = [
    ("D5", 36, 1.0),
    ("C4", 28, 0.5),
    ("G4", 32, 1.0),
    ("E5", 37, 0.5),
    ("E5", 37, 1.0),
    ("A5", 40, 0.5),
    ("A5", 40, 0.5),
    ("A5", 40, 0.5),
]

SIZE = 1024

INK = (24, 30, 46)          # noteheads, stems, staff on the panel
PANEL = (247, 242, 231)     # warm cream panel
PANEL_EDGE = (196, 178, 138)
PAPER_TEXT = (32, 40, 58)
MUTED_ON_PANEL = (110, 104, 90)
GOLD = (222, 178, 84)
GOLD_DIM = (168, 134, 62)
CREAM = (244, 239, 226)
MUTED_ON_BG = (158, 168, 196)
BG_TOP = (22, 32, 58)
BG_BOTTOM = (8, 12, 24)

# ------------------------------------------------------- PNG encoding


def png_bytes(width, height, rgb):
    """Encode an RGB byte buffer (row major, no padding) as PNG."""
    def chunk(tag, payload):
        out = struct.pack(">I", len(payload)) + tag + payload
        out += struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        return out

    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ------------------------------------------------------------ canvas


class Canvas:
    """A tiny RGB raster canvas with just the primitives we need."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h and alpha > 0.0:
            i = (y * self.w + x) * 3
            if alpha >= 1.0:
                self.px[i:i + 3] = bytes(color)
            else:
                inv = 1.0 - alpha
                self.px[i] = int(self.px[i] * inv + color[0] * alpha)
                self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha)
                self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha)

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.w, int(x1))
        y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def fill_rounded_rect(self, x0, y0, x1, y1, radius, color):
        for y in range(int(y0), int(y1)):
            dx = 0.0
            if y < y0 + radius:
                dy = y0 + radius - y
                dx = radius - math.sqrt(max(0.0, radius * radius - dy * dy))
            elif y >= y1 - radius:
                dy = y - (y1 - radius)
                dx = radius - math.sqrt(max(0.0, radius * radius - dy * dy))
            self.fill_rect(x0 + dx, y, x1 - dx, y + 1, color)

    def stroke_rect(self, x0, y0, x1, y1, width, color):
        self.fill_rect(x0, y0, x1, y0 + width, color)
        self.fill_rect(x0, y1 - width, x1, y1, color)
        self.fill_rect(x0, y0, x0 + width, y1, color)
        self.fill_rect(x1 - width, y0, x1, y1, color)

    def fill_polygon(self, points, color, ss=2):
        """Fill a polygon with the nonzero winding rule.

        Coverage is estimated on an ss x ss subpixel grid per pixel,
        which softens edges without any external imaging library.
        """
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x_lo = max(0, int(math.floor(min(xs))))
        x_hi = min(self.w - 1, int(math.ceil(max(xs))))
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.h - 1, int(math.ceil(max(ys))))
        edges = []
        n = len(points)
        for i in range(n):
            ax, ay = points[i]
            bx, by = points[(i + 1) % n]
            if ay != by:
                edges.append((ax, ay, bx, by))
        if not edges:
            return
        for py in range(y_lo, y_hi + 1):
            for px in range(x_lo, x_hi + 1):
                inside = 0
                for sy in range(ss):
                    fy = py + (sy + 0.5) / ss
                    for sx in range(ss):
                        fx = px + (sx + 0.5) / ss
                        if _winding(edges, fx, fy) != 0:
                            inside += 1
                if inside:
                    self.blend(px, py, color, inside / (ss * ss))

    def fill_ellipse(self, cx, cy, rx, ry, angle_deg, color, ss=2):
        th = math.radians(angle_deg)
        ca, sa = math.cos(th), math.sin(th)
        reach = max(rx, ry) + 1.0
        x_lo = max(0, int(cx - reach))
        x_hi = min(self.w - 1, int(cx + reach))
        y_lo = max(0, int(cy - reach))
        y_hi = min(self.h - 1, int(cy + reach))
        for py in range(y_lo, y_hi + 1):
            for px in range(x_lo, x_hi + 1):
                inside = 0
                for sy in range(ss):
                    dy = py + (sy + 0.5) / ss - cy
                    for sx in range(ss):
                        dx = px + (sx + 0.5) / ss - cx
                        u = (dx * ca + dy * sa) / rx
                        v = (-dx * sa + dy * ca) / ry
                        if u * u + v * v <= 1.0:
                            inside += 1
                if inside:
                    self.blend(px, py, color, inside / (ss * ss))

    def thick_line(self, x0, y0, x1, y1, width, color):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            return
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.fill_polygon(
            [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)


def _winding(edges, fx, fy):
    """Winding number of a point against a set of directed edges."""
    wind = 0
    for ax, ay, bx, by in edges:
        if ay <= fy:
            if by > fy and _is_left(ax, ay, bx, by, fx, fy) > 0:
                wind += 1
        else:
            if by <= fy and _is_left(ax, ay, bx, by, fx, fy) < 0:
                wind -= 1
    return wind


def _is_left(ax, ay, bx, by, px, py):
    return (bx - ax) * (py - ay) - (px - ax) * (by - ay)


# ------------------------------------------------- TrueType rendering
#
# A small, self-contained TrueType outline loader. It reads the cmap,
# glyf, loca, hmtx, head and maxp tables, flattens quadratic outlines
# into polygons and rasterises them with the nonzero winding rule on a
# supersampled grid, so text is anti-aliased without any imaging
# library. Only what this card needs, nothing more.


def _u16(buf, off):
    return struct.unpack_from(">H", buf, off)[0]


def _i16(buf, off):
    return struct.unpack_from(">h", buf, off)[0]


def _u32(buf, off):
    return struct.unpack_from(">I", buf, off)[0]


class Font:
    def __init__(self, path):
        with open(path, "rb") as fh:
            self.data = fh.read()
        buf = self.data
        num_tables = _u16(buf, 4)
        self.tables = {}
        for i in range(num_tables):
            off = 12 + i * 16
            tag = buf[off:off + 4].decode("latin-1")
            self.tables[tag] = (_u32(buf, off + 8), _u32(buf, off + 12))
        head = self.tables["head"][0]
        self.units_per_em = _u16(buf, head + 18)
        self.loc_format = _i16(buf, head + 50)
        maxp = self.tables["maxp"][0]
        self.num_glyphs = _u16(buf, maxp + 4)
        hhea = self.tables["hhea"][0]
        self.num_hmtx = _u16(buf, hhea + 34)
        self._cmap = self._read_cmap()
        self._glyph_cache = {}
        self._advance_cache = {}

    # -- cmap -------------------------------------------------------

    def _read_cmap(self):
        buf = self.data
        off = self.tables["cmap"][0]
        count = _u16(buf, off + 2)
        fmt12 = None
        fmt4 = None
        for i in range(count):
            sub = off + _u32(buf, off + 4 + i * 8 + 4)
            fmt = _u16(buf, sub)
            if fmt == 12 and fmt12 is None:
                fmt12 = sub
            elif fmt == 4 and fmt4 is None:
                fmt4 = sub
        if fmt12 is not None:
            return ("fmt12", fmt12)
        return ("fmt4", fmt4)

    def glyph_id(self, codepoint):
        buf = self.data
        kind, sub = self._cmap
        if kind == "fmt12":
            groups = _u32(buf, sub + 12)
            lo, hi = 0, groups - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                goff = sub + 16 + mid * 12
                start, end, base = struct.unpack_from(">III", buf, goff)
                if codepoint < start:
                    hi = mid - 1
                elif codepoint > end:
                    lo = mid + 1
                else:
                    return base + (codepoint - start)
            return 0
        # format 4
        seg_count = _u16(buf, sub + 6) // 2
        end_base = sub + 14
        start_base = end_base + 2 * seg_count + 2
        delta_base = start_base + 2 * seg_count
        range_base = delta_base + 2 * seg_count
        for i in range(seg_count):
            end_code = _u16(buf, end_base + 2 * i)
            if codepoint > end_code:
                continue
            start_code = _u16(buf, start_base + 2 * i)
            if codepoint < start_code:
                return 0
            delta = _i16(buf, delta_base + 2 * i)
            range_off = _u16(buf, range_base + 2 * i)
            if range_off == 0:
                return (codepoint + delta) & 0xFFFF
            glyph_index_off = (range_base + 2 * i + range_off
                               + 2 * (codepoint - start_code))
            gid = _u16(buf, glyph_index_off)
            if gid:
                gid = (gid + delta) & 0xFFFF
            return gid
        return 0

    # -- advances ---------------------------------------------------

    def advance(self, gid):
        if gid in self._advance_cache:
            return self._advance_cache[gid]
        buf = self.data
        off = self.tables["hmtx"][0]
        if gid < self.num_hmtx:
            adv = _u16(buf, off + 4 * gid)
        else:
            adv = _u16(buf, off + 4 * (self.num_hmtx - 1))
        self._advance_cache[gid] = adv
        return adv

    # -- outlines ---------------------------------------------------

    def _glyph_offset(self, gid):
        buf = self.data
        off = self.tables["loca"][0]
        if self.loc_format == 0:
            return _u16(buf, off + 2 * gid) * 2
        return _u32(buf, off + 4 * gid)

    def outline(self, gid, depth=0):
        """Return a glyph's outline as a list of contours of points."""
        if gid in self._glyph_cache:
            return self._glyph_cache[gid]
        buf = self.data
        start = self._glyph_offset(gid)
        end = self._glyph_offset(gid + 1)
        if start == end or depth > 4:
            self._glyph_cache[gid] = []
            return []
        goff = self.tables["glyf"][0] + start
        contours = _i16(buf, goff)
        if contours >= 0:
            result = self._simple_outline(goff, contours)
        else:
            result = self._composite_outline(goff, depth)
        self._glyph_cache[gid] = result
        return result

    def _simple_outline(self, goff, contours):
        buf = self.data
        end_pts = [_u16(buf, goff + 10 + 2 * i) for i in range(contours)]
        total = end_pts[-1] + 1 if end_pts else 0
        pos = goff + 10 + 2 * contours
        instr_len = _u16(buf, pos)
        pos += 2 + instr_len
        flags = []
        while len(flags) < total:
            flag = buf[pos]
            pos += 1
            flags.append(flag)
            if flag & 0x08:
                repeat = buf[pos]
                pos += 1
                flags.extend([flag] * repeat)
        xs = []
        x = 0
        for flag in flags:
            if flag & 0x02:
                step = buf[pos]
                pos += 1
                x += step if flag & 0x10 else -step
            elif not (flag & 0x10):
                x += _i16(buf, pos)
                pos += 2
            xs.append(x)
        ys = []
        y = 0
        for flag in flags:
            if flag & 0x04:
                step = buf[pos]
                pos += 1
                y += step if flag & 0x20 else -step
            elif not (flag & 0x20):
                y += _i16(buf, pos)
                pos += 2
            ys.append(y)
        points = [(xs[i], ys[i], bool(flags[i] & 0x01))
                  for i in range(total)]
        result = []
        first = 0
        for end_pt in end_pts:
            result.append(_flatten_contour(points[first:end_pt + 1]))
            first = end_pt + 1
        return result

    def _composite_outline(self, goff, depth):
        buf = self.data
        pos = goff + 10
        result = []
        while True:
            flags, comp_gid = struct.unpack_from(">HH", buf, pos)
            pos += 4
            if flags & 0x0001:
                arg1, arg2 = struct.unpack_from(">hh", buf, pos)
                pos += 4
            else:
                arg1 = struct.unpack_from(">b", buf, pos)[0]
                arg2 = struct.unpack_from(">b", buf, pos + 1)[0]
                pos += 2
            dx, dy = (arg1, arg2) if flags & 0x0002 else (0, 0)
            scale_x = scale_y = 1.0
            if flags & 0x0008:
                scale_x = scale_y = _i16(buf, pos) / 16384.0
                pos += 2
            elif flags & 0x0040:
                scale_x = _i16(buf, pos) / 16384.0
                scale_y = _i16(buf, pos + 2) / 16384.0
                pos += 4
            elif flags & 0x0080:
                pos += 8  # 2x2 matrix: rare in text faces; skip values
            for contour in self.outline(comp_gid, depth + 1):
                moved = [(x * scale_x + dx, y * scale_y + dy)
                         for (x, y) in contour]
                result.append(moved)
            if not (flags & 0x0020):
                break
        return result


def _flatten_contour(points):
    """Turn one TrueType contour into a polygon of plain points."""
    if not points:
        return []
    seq = list(points)
    # Choose a starting on-curve point, synthesising one if needed.
    if seq[0][2]:
        start = seq[0]
        rest = seq[1:]
    elif seq[-1][2]:
        start = seq[-1]
        rest = seq[:-1]
    else:
        start = ((seq[0][0] + seq[-1][0]) / 2.0,
                 (seq[0][1] + seq[-1][1]) / 2.0, True)
        rest = seq
    polygon = [(start[0], start[1])]
    queue = list(rest) + [start]
    i = 0
    while i < len(queue):
        px, py, on = queue[i]
        if on:
            polygon.append((px, py))
            i += 1
        else:
            qx, qy, _ = queue[(i + 1) % len(queue)]
            cx, cy = polygon[-1]
            steps = 8
            for s in range(1, steps + 1):
                t = s / steps
                mt = 1.0 - t
                bx = mt * mt * cx + 2 * mt * t * px + t * t * qx
                by = mt * mt * cy + 2 * mt * t * py + t * t * qy
                polygon.append((bx, by))
            i += 1
    return polygon


def _rasterise(contours, scale, ss=3):
    """Rasterise scaled contours to a coverage grid.

    Returns (grid, width, height, min_x, min_y) where grid rows hold
    alpha values 0..1 and the origin is the glyph's bounding box.
    """
    flat = []
    edges = []
    min_x = min_y = float("inf")
    max_x = max_y = float("-inf")
    for contour in contours:
        pts = [(x * scale, y * scale) for (x, y) in contour]
        flat.append(pts)
        for (x, y) in pts:
            min_x = min(min_x, x)
            max_x = max(max_x, x)
            min_y = min(min_y, y)
            max_y = max(max_y, y)
        for i in range(len(pts)):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % len(pts)]
            if ay != by:
                edges.append((ax, ay, bx, by))
    if not flat or not edges:
        return None
    x0 = int(math.floor(min_x))
    y0 = int(math.floor(min_y))
    width = int(math.ceil(max_x)) - x0
    height = int(math.ceil(max_y)) - y0
    grid = [[0.0] * width for _ in range(height)]
    for gy in range(height):
        for gx in range(width):
            hits = 0
            for sy in range(ss):
                fy = y0 + gy + (sy + 0.5) / ss
                for sx in range(ss):
                    fx = x0 + gx + (sx + 0.5) / ss
                    if _winding(edges, fx, fy) != 0:
                        hits += 1
            grid[gy][gx] = hits / (ss * ss)
    return grid, width, height, x0, y0


class TextRenderer:
    def __init__(self, font):
        self.font = font
        self._cache = {}

    def _glyph_tile(self, ch, size_px):
        key = (ch, size_px)
        if key in self._cache:
            return self._cache[key]
        gid = self.font.glyph_id(ord(ch))
        scale = size_px / self.font.units_per_em
        tile = None
        if gid:
            contours = self.font.outline(gid)
            if contours:
                ss = 3 if size_px <= 40 else 2
                tile = _rasterise(contours, scale, ss=ss)
        advance = self.font.advance(gid) * scale
        entry = (tile, advance)
        self._cache[key] = entry
        return entry

    def text_width(self, text, size_px, tracking=0.0):
        total = 0.0
        for ch in text:
            _, adv = self._glyph_tile(ch, size_px)
            total += adv + tracking
        return total - tracking if text else 0.0

    def draw(self, canvas, x, y_baseline, text, size_px, color,
             tracking=0.0):
        pen = float(x)
        for ch in text:
            tile, adv = self._glyph_tile(ch, size_px)
            if tile is not None:
                grid, w, h, gx, gy = tile
                # Font y grows upward; canvas y grows downward, so
                # grid row 0 (the glyph's lowest band) lands lowest.
                top = y_baseline - gy - h
                for row in range(h):
                    for col in range(w):
                        alpha = grid[h - 1 - row][col]
                        if alpha:
                            canvas.blend(int(pen) + gx + col,
                                         int(top) + row, color, alpha)
            pen += adv + tracking
        return pen


# ------------------------------------------------------------ the card

STAFF_LEFT = 118
STAFF_RIGHT = 918
STAFF_STEP_PX = 16                    # one diatonic step, in pixels
STAFF_BOTTOM_STEP = 30                # E4, the lowest staff line
STAFF_BOTTOM_Y = 596                  # canvas y of the E4 line


def note_y(step):
    return STAFF_BOTTOM_Y - (step - STAFF_BOTTOM_STEP) * STAFF_STEP_PX


def _bezier(p0, p1, p2, samples=14):
    pts = []
    for i in range(samples + 1):
        t = i / samples
        mt = 1.0 - t
        pts.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                    mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))
    return pts


def _stroke_path(canvas, pts, width, color):
    for i in range(len(pts) - 1):
        canvas.thick_line(pts[i][0], pts[i][1],
                          pts[i + 1][0], pts[i + 1][1], width, color)


def draw_background(canvas):
    for y in range(SIZE):
        t = y / (SIZE - 1)
        color = tuple(int(BG_TOP[c] + (BG_BOTTOM[c] - BG_TOP[c]) * t)
                      for c in range(3))
        canvas.fill_rect(0, y, SIZE, y + 1, color)
    # A faint scatter of stars, from a fixed seed so runs agree.
    state = 451 * 7919 + 17
    for _ in range(110):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        x = 36 + state % 952
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        y = 36 + state % 952
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        gold = state % 4 == 0
        tint = (232, 200, 130) if gold else (196, 208, 236)
        canvas.blend(x, y, tint, 0.5)
        canvas.blend(x + 1, y, tint, 0.28)
        canvas.blend(x, y + 1, tint, 0.28)
    canvas.stroke_rect(26, 26, SIZE - 26, SIZE - 26, 3, GOLD_DIM)
    canvas.stroke_rect(38, 38, SIZE - 38, SIZE - 38, 1,
                       (104, 88, 48))


def draw_centered(renderer, canvas, y_baseline, text, size, color,
                  tracking=0.0):
    width = renderer.text_width(text, size, tracking)
    renderer.draw(canvas, (SIZE - width) / 2.0, y_baseline, text,
                  size, color, tracking)


def draw_header(bold, canvas):
    draw_centered(bold, canvas, 116, "SYMPHONY · PRELUDE", 30, GOLD,
                  tracking=10.0)
    draw_centered(bold, canvas, 226, "Your Melody", 96, CREAM)
    canvas.fill_rect(SIZE // 2 - 92, 254, SIZE // 2 + 92, 256, GOLD_DIM)
    diamond = [(SIZE // 2, 246), (SIZE // 2 + 9, 255),
               (SIZE // 2, 264), (SIZE // 2 - 9, 255)]
    canvas.fill_polygon(diamond, GOLD)
    draw_centered(bold, canvas, 330, "Melody No. 451", 62, GOLD)


def draw_panel(canvas):
    canvas.fill_rounded_rect(63, 380, 967, 764, 26, (52, 44, 24))
    canvas.fill_rounded_rect(60, 372, 964, 756, 26, PANEL_EDGE)
    canvas.fill_rounded_rect(64, 376, 960, 752, 22, PANEL)


def draw_staff(canvas):
    for i in range(5):
        y = STAFF_BOTTOM_Y - i * 2 * STAFF_STEP_PX
        canvas.fill_rect(STAFF_LEFT, y - 1, STAFF_RIGHT, y + 2, INK)
    canvas.fill_rect(STAFF_LEFT, note_y(38) - 1, STAFF_LEFT + 4,
                     STAFF_BOTTOM_Y + 2, INK)
    canvas.fill_rect(STAFF_RIGHT - 4, note_y(38) - 1, STAFF_RIGHT,
                     STAFF_BOTTOM_Y + 2, INK)
    canvas.fill_rect(STAFF_RIGHT - 11, note_y(38) - 1, STAFF_RIGHT - 7,
                     STAFF_BOTTOM_Y + 2, INK)


def draw_clef(canvas):
    """A stylised treble clef drawn from bezier strokes."""
    # Downward sweep of the stem, curling in at the top.
    sweep = _bezier((168, 424), (124, 478), (141, 578))
    _stroke_path(canvas, sweep, 7, INK)
    # Spiral wrapped around the G line (second line from the bottom).
    gy = note_y(32)
    ring = []
    for i in range(25):
        a = -math.pi / 2 + (i / 24.0) * 2.25 * math.pi
        ring.append((150 + 19 * math.cos(a), gy + 19 * math.sin(a)))
    _stroke_path(canvas, ring, 7, INK)
    canvas.fill_ellipse(150, gy, 6, 6, 0, INK)
    # Tail dropping below the staff with a small hook.
    tail = _bezier((141, 578), (136, 632), (158, 654))
    _stroke_path(canvas, tail, 6, INK)
    hook = _bezier((158, 654), (170, 640), (164, 626))
    _stroke_path(canvas, hook, 5, INK)


def _flag(canvas, stem_x, stem_end_y, stem_up):
    """One eighth-note flag at the end of a stem."""
    if stem_up:
        outer = _bezier((stem_x + 2, stem_end_y),
                        (stem_x + 34, stem_end_y + 14),
                        (stem_x + 8, stem_end_y + 52))
        inner = _bezier((stem_x + 8, stem_end_y + 52),
                        (stem_x + 26, stem_end_y + 22),
                        (stem_x + 2, stem_end_y + 30))
    else:
        outer = _bezier((stem_x - 2, stem_end_y),
                        (stem_x - 34, stem_end_y - 14),
                        (stem_x - 8, stem_end_y - 52))
        inner = _bezier((stem_x - 8, stem_end_y - 52),
                        (stem_x - 26, stem_end_y - 22),
                        (stem_x - 2, stem_end_y - 30))
    canvas.fill_polygon(outer + inner, INK)


def draw_notes(canvas):
    first_x = 236
    gap = 93
    stem_len = 96
    xs = [first_x + i * gap for i in range(len(NOTES))]
    # Ledger lines first, so heads sit on top of them.
    for (name, step, beats), cx in zip(NOTES, xs):
        for s in range(28, 42, 2):
            if (s < 30 and s >= step) or (s > 38 and s <= step):
                y = note_y(s)
                canvas.fill_rect(cx - 27, y - 1, cx + 27, y + 2, INK)
    stem_info = []
    for (name, step, beats), cx in zip(NOTES, xs):
        cy = note_y(step)
        stem_up = step < 34
        if stem_up:
            sx = cx + 15
            canvas.fill_rect(sx - 2, cy - stem_len, sx + 2, cy + 2, INK)
            end_y = cy - stem_len
        else:
            sx = cx - 15
            canvas.fill_rect(sx - 2, cy - 2, sx + 2, cy + stem_len, INK)
            end_y = cy + stem_len
        stem_info.append((sx, end_y, stem_up))
        canvas.fill_ellipse(cx, cy, 17, 12, -16, INK)
    # The three closing A5 eighths share one beam; the two earlier
    # eighths stand alone and carry flags.
    beam = [i for i, (_, _, b) in enumerate(NOTES)
            if b == 0.5 and i >= 5]
    for i, (_, _, beats) in enumerate(NOTES):
        if beats == 0.5 and i not in beam:
            sx, end_y, stem_up = stem_info[i]
            _flag(canvas, sx, end_y, stem_up)
    if beam:
        x_from = stem_info[beam[0]][0] - 3
        x_to = stem_info[beam[-1]][0] + 3
        y_beam = stem_info[beam[0]][1]
        canvas.fill_polygon(
            [(x_from, y_beam - 12), (x_to, y_beam - 12),
             (x_to, y_beam + 1), (x_from, y_beam + 1)], INK)
    return xs


def draw_labels(bold, regular, canvas, xs):
    for (name, step, beats), cx in zip(NOTES, xs):
        label = name
        w = bold.text_width(label, 30)
        bold.draw(canvas, cx - w / 2.0, 694, label, 30, PAPER_TEXT)
        dur = "1 beat" if beats == 1.0 else "½ beat"
        w = regular.text_width(dur, 23)
        regular.draw(canvas, cx - w / 2.0, 728, dur, 23,
                     MUTED_ON_PANEL)


def draw_footer(regular, bold, canvas):
    seq = " · ".join(name for name, _, _ in NOTES)
    draw_centered(regular, canvas, 830, seq, 34, CREAM)
    canvas.fill_rect(SIZE // 2 - 60, 856, SIZE // 2 + 60, 858, GOLD_DIM)
    draw_centered(regular, canvas, 902,
                  "Prelude Pass No. 451 · BNB Chain", 24, MUTED_ON_BG)
    draw_centered(regular, canvas, 938,
                  "Eight notes, drawn exactly as registered", 24,
                  MUTED_ON_BG)


def render():
    here = os.path.dirname(os.path.abspath(__file__))
    regular = TextRenderer(Font(os.path.join(here, "fonts",
                                             "DejaVuSans.ttf")))
    bold = TextRenderer(Font(os.path.join(here, "fonts",
                                          "DejaVuSans-Bold.ttf")))
    canvas = Canvas(SIZE, SIZE)
    draw_background(canvas)
    draw_header(bold, canvas)
    draw_panel(canvas)
    draw_staff(canvas)
    draw_clef(canvas)
    xs = draw_notes(canvas)
    draw_labels(bold, regular, canvas, xs)
    draw_footer(regular, bold, canvas)
    return png_bytes(SIZE, SIZE, canvas.px)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if not os.path.isdir(out_dir):
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, "entry.png")
    with open(target, "wb") as fh:
        fh.write(render())
    print("wrote", target)


if __name__ == "__main__":
    main()
