"""Hand-written rasterization algorithms (DDA, Bresenham, Midpoint Circle) + helpers.

Every line and every circle in this project is computed here and emitted with
glVertex2f inside a GL_POINTS batch -- no GL_LINES / GL_LINE_LOOP shortcuts.
Built-in primitives (GL_TRIANGLE_FAN) are used only to fill solid areas.
"""

import math

from OpenGL.GL import (
    GL_BLEND,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_POINTS,
    GL_SRC_ALPHA,
    GL_TRIANGLE_FAN,
    glBegin,
    glBlendFunc,
    glColor3f,
    glColor4f,
    glDisable,
    glEnable,
    glEnd,
    glPointSize,
    glVertex2f,
)


# --------------------------------------------------------------- helpers ---
def set_color(color):
    if len(color) == 4:
        glColor4f(*color)
    else:
        glColor3f(*color)


def blend_on():
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)


def blend_off():
    glDisable(GL_BLEND)


def with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


# ---------------------------------------------------------------- DDA -------
def draw_line_dda(x0, y0, x1, y1, color=None, size=2.0):
    """Digital Differential Analyzer line drawing."""
    if color is not None:
        set_color(color)
    glPointSize(size)

    dx = x1 - x0
    dy = y1 - y0
    steps = int(max(abs(dx), abs(dy)))
    if steps == 0:
        glBegin(GL_POINTS)
        glVertex2f(x0, y0)
        glEnd()
        return

    x_inc = dx / steps
    y_inc = dy / steps

    x, y = float(x0), float(y0)
    glBegin(GL_POINTS)
    for _ in range(steps + 1):
        glVertex2f(round(x), round(y))
        x += x_inc
        y += y_inc
    glEnd()


def draw_dashed_dda(x0, y0, x1, y1, dash=40, gap=30, color=None, size=3.0):
    """Dashed line built from repeated DDA segments (road centerline)."""
    length = math.hypot(x1 - x0, y1 - y0)
    if length == 0:
        return
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    travelled = 0.0
    while travelled < length:
        seg = min(dash, length - travelled)
        ax, ay = x0 + ux * travelled, y0 + uy * travelled
        bx, by = x0 + ux * (travelled + seg), y0 + uy * (travelled + seg)
        draw_line_dda(ax, ay, bx, by, color=color, size=size)
        travelled += dash + gap


def draw_polyline_dda(points, color=None, size=2.0):
    for i in range(len(points) - 1):
        draw_line_dda(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], color, size)


# ----------------------------------------------------------- Bresenham -----
def draw_line_bresenham(x0, y0, x1, y1, color=None, size=2.0):
    """Bresenham's integer line algorithm (all octants)."""
    if color is not None:
        set_color(color)
    glPointSize(size)

    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x1 >= x0 else -1
    sy = 1 if y1 >= y0 else -1
    err = dx - dy

    glBegin(GL_POINTS)
    while True:
        glVertex2f(x0, y0)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    glEnd()


def draw_rect_bresenham(x, y, w, h, color=None, size=2.0):
    """Rectangle outline drawn with four Bresenham edges."""
    draw_line_bresenham(x, y, x + w, y, color, size)
    draw_line_bresenham(x + w, y, x + w, y + h, color, size)
    draw_line_bresenham(x + w, y + h, x, y + h, color, size)
    draw_line_bresenham(x, y + h, x, y, color, size)


def draw_polyline_bresenham(points, color=None, size=2.0):
    """Curved shapes (lamp arms, terminators) as chains of short Bresenham segments."""
    for i in range(len(points) - 1):
        draw_line_bresenham(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1], color, size)


def draw_curve_bresenham(x0, y0, cx, cy, x1, y1, color=None, size=2.0, segments=10):
    """Quadratic Bezier approximated by short Bresenham segments."""
    pts = []
    for i in range(segments + 1):
        t = i / segments
        mt = 1 - t
        pts.append((mt * mt * x0 + 2 * mt * t * cx + t * t * x1,
                    mt * mt * y0 + 2 * mt * t * cy + t * t * y1))
    draw_polyline_bresenham(pts, color, size)


# ------------------------------------------------------ Midpoint circle ----
def draw_circle_midpoint(xc, yc, r, color=None, size=2.0):
    """Midpoint (Bresenham) circle algorithm with 8-way symmetry."""
    if color is not None:
        set_color(color)
    glPointSize(size)

    xc_i, yc_i, r = int(round(xc)), int(round(yc)), int(round(r))
    if r <= 0:
        return

    x, y = 0, r
    p = 1 - r

    glBegin(GL_POINTS)
    while x <= y:
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            glVertex2f(xc_i + sx * x, yc_i + sy * y)
            glVertex2f(xc_i + sx * y, yc_i + sy * x)
        x += 1
        if p < 0:
            p += 2 * x + 1
        else:
            y -= 1
            p += 2 * (x - y) + 1
    glEnd()


def draw_arc_midpoint(xc, yc, r, a0, a1, color=None, size=2.0):
    """Arc of a midpoint circle: generate the octant points, keep those in [a0,a1]."""
    if color is not None:
        set_color(color)
    glPointSize(size)

    xc_i, yc_i, r = int(round(xc)), int(round(yc)), int(round(r))
    if r <= 0:
        return

    x, y = 0, r
    p = 1 - r
    glBegin(GL_POINTS)
    while x <= y:
        for px, py in ((x, y), (y, x), (-x, y), (-y, x),
                       (x, -y), (y, -x), (-x, -y), (-y, -x)):
            ang = math.atan2(py, px) % (2 * math.pi)
            lo, hi = a0 % (2 * math.pi), a1 % (2 * math.pi)
            inside = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
            if inside:
                glVertex2f(xc_i + px, yc_i + py)
        x += 1
        if p < 0:
            p += 2 * x + 1
        else:
            y -= 1
            p += 2 * (x - y) + 1
    glEnd()


def draw_disc_midpoint(xc, yc, r, color=None, step=2, size=2.0):
    """Filled disc = concentric midpoint circles (still the manual algorithm)."""
    radius = int(round(r))
    while radius > 0:
        draw_circle_midpoint(xc, yc, radius, color, size)
        radius -= step


def _soft_glow(xc, yc, r, color, alpha, layers=5):
    """Smooth radial falloff built from a few blended filled discs.

    Replaces the old concentric-outline glow, which drew dozens of visible
    rings over the scene. Cleaner and far less busy.
    """
    if r <= 0 or alpha <= 0:
        return
    blend_on()
    for i in range(layers, 0, -1):
        t = i / layers
        rr = r * t
        a = alpha * (1.0 - t) ** 1.5 + alpha * 0.12
        pts = [(xc, yc)]
        segs = 20
        for k in range(segs + 1):
            ang = 2 * math.pi * k / segs
            pts.append((xc + math.cos(ang) * rr, yc + math.sin(ang) * rr))
        fill_polygon(pts, with_alpha(color, min(a, 1.0)))
    blend_off()


def draw_glow_rings(xc, yc, rings, color, size=3.0):
    """Kept for API compatibility -- now renders one soft halo, not many rings."""
    if not rings:
        return
    r = max(x[0] for x in rings)
    a = max(x[1] for x in rings)
    _soft_glow(xc, yc, r, color, a * 1.1)


def draw_glow_disc(xc, yc, r, color, alpha, step=3, size=3.0):
    _soft_glow(xc, yc, r, color, alpha)


# ------------------------------------------------------------ area fills ---
def fill_polygon(points, color=None):
    """Built-in primitive fill (used for solid bodies, per the spec)."""
    if color is not None:
        set_color(color)
    glBegin(GL_TRIANGLE_FAN)
    for px, py in points:
        glVertex2f(px, py)
    glEnd()


def fill_rect(x, y, w, h, color=None):
    fill_polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color)


def fill_gradient_rect(x, y, w, h, bottom_color, top_color, bands=12):
    """Vertical gradient made of solid bands (fills only, no lines)."""
    for i in range(bands):
        t0 = i / bands
        col = tuple(bottom_color[k] + (top_color[k] - bottom_color[k]) * t0 for k in range(3))
        fill_rect(x, y + h * t0, w, h / bands + 1, col)


def fill_disc(xc, yc, r, color=None, segments=24):
    pts = [(xc, yc)]
    for i in range(segments + 1):
        a = 2 * math.pi * i / segments
        pts.append((xc + math.cos(a) * r, yc + math.sin(a) * r))
    fill_polygon(pts, color)


def fill_cone(apex_x, apex_y, base_lx, base_ly, base_rx, base_ry, color, alpha):
    """Soft blended light cone (headlights, lamp spill)."""
    blend_on()
    fill_polygon([(apex_x, apex_y), (base_lx, base_ly), (base_rx, base_ry)],
                 with_alpha(color, alpha))
    blend_off()
