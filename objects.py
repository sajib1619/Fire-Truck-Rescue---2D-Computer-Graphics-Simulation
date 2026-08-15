"""Scene objects. Each exposes draw(cam_x, palette) and (optionally) update()."""

import math
import random

from algorithms import (
    blend_off,
    blend_on,
    draw_arc_midpoint,
    draw_circle_midpoint,
    draw_curve_bresenham,
    draw_dashed_dda,
    draw_glow_disc,
    draw_glow_rings,
    draw_line_bresenham,
    draw_line_dda,
    draw_polyline_bresenham,
    draw_rect_bresenham,
    fill_cone,
    fill_disc,
    fill_gradient_rect,
    fill_polygon,
    fill_rect,
    with_alpha,
)
from utils import (
    BUILDING_BASE_Y,
    GROUND_Y,
    ROAD_BOTTOM,
    ROAD_TOP,
    SIDEWALK_Y,
    VIEW_HEIGHT,
    VIEW_WIDTH,
    WORLD_WIDTH,
    clamp,
    flicker,
    lerp_color,
    noise1,
    sway,
)


# ================================================================== Road ====
class Road:
    """Asphalt strip (built-in fills) + DDA lane markings + speckle texture."""

    def __init__(self):
        random.seed(23)
        self.speckle = [(random.uniform(0, WORLD_WIDTH),
                         random.uniform(ROAD_BOTTOM + 4, ROAD_TOP - 6),
                         random.uniform(0.8, 1.6)) for _ in range(90)]

    def draw(self, cam_x, palette):
        fill_rect(0, ROAD_BOTTOM, VIEW_WIDTH, ROAD_TOP - ROAD_BOTTOM, palette["road"])
        fill_rect(0, ROAD_TOP, VIEW_WIDTH, GROUND_Y - ROAD_TOP + 20, palette["sidewalk"])

        # Asphalt speckle (midpoint dots), only what is on screen.
        for wx, wy, r in self.speckle:
            x = wx - cam_x
            if -4 < x < VIEW_WIDTH + 4:
                draw_circle_midpoint(x, wy, r, palette["road_speckle"], 1.0)

        # DDA lane markings in world space, with slight wear.
        y = (ROAD_BOTTOM + ROAD_TOP) / 2
        start = -(cam_x % 70)
        x = start
        i = 0
        while x < VIEW_WIDTH:
            wear = 0.55 + 0.45 * noise1((cam_x + x) * 0.01 + i)
            col = lerp_color(palette["road"], palette["lane"], wear)
            draw_line_dda(x, y, x + 40, y, col, size=3.0)
            x += 70
            i += 1

        # Kerb: dark edge + bright highlight just above it (Bresenham).
        draw_line_bresenham(0, ROAD_TOP, VIEW_WIDTH, ROAD_TOP, palette["outline"], 2.0)
        draw_line_bresenham(0, ROAD_TOP + 3, VIEW_WIDTH, ROAD_TOP + 3,
                            palette["kerb_highlight"], 1.5)
        draw_line_bresenham(0, ROAD_BOTTOM, VIEW_WIDTH, ROAD_BOTTOM, palette["outline"], 1.5)


class Ground:
    def draw(self, cam_x, palette):
        fill_rect(0, 0, VIEW_WIDTH, ROAD_BOTTOM, palette["ground"])
        # Grass plot behind the sidewalk where the buildings stand.
        fill_rect(0, SIDEWALK_Y + 18, VIEW_WIDTH, BUILDING_BASE_Y - SIDEWALK_Y - 18 + 4,
                  palette["ground"])


# ============================================================== Building ====
class Building:
    """Rectangular building: Bresenham outlines, panel detail, framed windows."""

    def __init__(self, world_x, width, height, kind="normal", label=None, lit_windows=True):
        self.world_x = world_x
        self.width = width
        self.height = height
        self.kind = kind            # "station" | "normal" | "burning"
        self.label = label
        self.lit_windows = lit_windows
        self.scorched = False
        self.scorch_t = 0.0         # 0 -> 1 gradient after extinguish
        random.seed(int(world_x))
        self.window_seed = [random.random() for _ in range(64)]

    def update(self):
        if self.scorched and self.scorch_t < 1.0:
            self.scorch_t = min(1.0, self.scorch_t + 0.02)

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x
        if x + self.width < -60 or x > VIEW_WIDTH + 60:
            return
        y = BUILDING_BASE_Y

        base_wall = palette["wall"] if self.kind != "station" else palette["wall_alt"]
        wall = lerp_color(base_wall, (0.20, 0.18, 0.18), self.scorch_t)
        # Wall with a subtle vertical gradient (darker at the base).
        fill_gradient_rect(x, y, self.width, self.height,
                           lerp_color(wall, (0.0, 0.0, 0.0), 0.18), wall, bands=10)
        draw_rect_bresenham(x, y, self.width, self.height, palette["outline"], 2.0)

        # Panel / brick detailing (Bresenham).
        detail = lerp_color(palette["wall_detail"], (0.16, 0.14, 0.14), self.scorch_t)
        rows = int(self.height // 80)
        for r in range(1, rows + 1):
            ly = y + r * 80
            if ly < y + self.height - 6:
                draw_line_bresenham(x + 2, ly, x + self.width - 2, ly, detail, 1.0)

        # Roof + ledge shadow.
        roof = lerp_color(palette["roof"], (0.16, 0.11, 0.11), self.scorch_t)
        fill_polygon(
            [(x - 12, y + self.height), (x + self.width + 12, y + self.height),
             (x + self.width * 0.5, y + self.height + 55)], roof)
        draw_line_bresenham(x - 12, y + self.height, x + self.width * 0.5,
                            y + self.height + 55, palette["outline"], 2.0)
        draw_line_bresenham(x + self.width + 12, y + self.height, x + self.width * 0.5,
                            y + self.height + 55, palette["outline"], 2.0)
        fill_rect(x - 4, y + self.height - 8, self.width + 8, 8, palette["ledge_shadow"])
        draw_line_bresenham(x - 4, y + self.height - 8, x + self.width + 4,
                            y + self.height - 8, palette["outline"], 1.5)

        # Windows with frames + sills.
        cols = max(2, int(self.width // 70))
        wrows = max(2, int(self.height // 80))
        pad_x = self.width / (cols + 1)
        pad_y = self.height / (wrows + 1)
        ww, wh = 38, 44
        for c in range(cols):
            for r in range(wrows):
                wx = x + pad_x * (c + 1) - ww / 2
                wy = y + pad_y * (r + 1) - wh / 2 + 20
                seed = self.window_seed[(c * 7 + r * 3) % len(self.window_seed)]
                if self.scorched:
                    col = lerp_color(palette["window"], (0.10, 0.09, 0.09), self.scorch_t)
                elif palette["stars"] and self.lit_windows and seed > 0.38:
                    col = palette["window_lit"]
                else:
                    col = palette["window"]
                fill_rect(wx, wy, ww, wh, col)
                draw_rect_bresenham(wx - 3, wy - 3, ww + 6, wh + 6, palette["window_frame"], 2.0)
                draw_rect_bresenham(wx, wy, ww, wh, palette["outline"], 1.5)
                draw_line_bresenham(wx + ww / 2, wy, wx + ww / 2, wy + wh, palette["outline"], 1.0)
                # Sill
                fill_rect(wx - 5, wy - 7, ww + 10, 5, palette["ledge_shadow"])
                draw_line_bresenham(wx - 5, wy - 7, wx + ww + 5, wy - 7, palette["outline"], 1.0)
                if col is palette["window_lit"]:
                    draw_glow_disc(wx + ww / 2, wy + wh / 2, 26,
                                   palette["window_lit"], 0.10)

        # Door
        dw, dh = 52, 78
        dx = x + self.width / 2 - dw / 2
        fill_rect(dx, y, dw, dh, (0.30, 0.20, 0.14))
        draw_rect_bresenham(dx, y, dw, dh, palette["outline"], 2.0)
        draw_line_bresenham(dx + dw / 2, y, dx + dw / 2, y + dh, palette["outline"], 1.5)
        draw_circle_midpoint(dx + dw / 2 - 8, y + dh / 2, 3, palette["lamp"], 1.5)

        if self.kind == "station":
            sw, sh = 190, 42
            sx = x + self.width / 2 - sw / 2
            sy = y + dh + 16
            fill_rect(sx, sy, sw, sh, (0.75, 0.15, 0.12))
            draw_rect_bresenham(sx, sy, sw, sh, palette["outline"], 2.0)
            cx, cy = sx + sw / 2, sy + sh / 2
            draw_line_bresenham(cx - 14, cy, cx + 14, cy, (1.0, 1.0, 1.0), 3.0)
            draw_line_bresenham(cx, cy - 14, cx, cy + 14, (1.0, 1.0, 1.0), 3.0)

    @property
    def door_world_x(self):
        return self.world_x + self.width / 2


# ================================================================== Fire ====
class Fire:
    """Layered flames (white core / orange body / dark tip), embers, smoke, spill."""

    def __init__(self, world_x, base_y, spread=110):
        self.world_x = world_x
        self.base_y = base_y
        self.spread = spread
        self.intensity = 1.0            # 1.0 burning -> 0.0 extinguished
        self.t = 0.0
        self.smoke = [
            [random.uniform(-spread / 2, spread / 2), random.uniform(0, 180),
             random.uniform(0.3, 0.9)] for _ in range(9)
        ]
        self.embers = [
            [random.uniform(-spread / 2, spread / 2), random.uniform(0, 200),
             random.uniform(0.8, 2.2), random.uniform(1.2, 2.4)] for _ in range(10)
        ]
        self.steam = []

    @property
    def spill_strength(self):
        return self.intensity

    def update(self):
        self.t += 0.05
        for s in self.smoke:
            s[1] += 1.2 + s[2]
            if s[1] > 260:
                s[1] = 0
                s[0] = random.uniform(-self.spread / 2, self.spread / 2)
        for e in self.embers:
            e[1] += e[2]
            e[0] += math.sin(self.t + e[1] * 0.05) * 0.6
            if e[1] > 220:
                e[1] = 0
                e[0] = random.uniform(-self.spread / 2, self.spread / 2)
        # Steam puffs appear as the fire dies.
        if 0.02 < self.intensity < 0.6 and random.random() < 0.25:
            self.steam.append([random.uniform(-self.spread / 2, self.spread / 2), 0.0,
                               random.uniform(0.8, 1.6)])
        for p in self.steam:
            p[1] += p[2]
        self.steam = [p for p in self.steam if p[1] < 190][:40]

    def draw_light_spill(self, cam_x, palette, targets):
        """Flickering orange light on wall / road / nearby people."""
        if self.intensity <= 0.02:
            return
        x = self.world_x - cam_x
        if x < -300 or x > VIEW_WIDTH + 300:
            return
        pulse = 0.75 + 0.25 * math.sin(self.t * 3.1) + flicker(0, 0.08)
        alpha = palette["fire_spill_alpha"] * self.intensity * clamp(pulse, 0.3, 1.3)
        col = palette["fire_spill"]
        # Single soft wash on the wall, and a wide low pool on the street.
        draw_glow_disc(x, self.base_y, 230, col, alpha * 0.9)
        draw_glow_disc(x, ROAD_TOP - 14, 260, col, alpha * 0.5)

    def draw(self, cam_x, palette):
        if self.intensity <= 0.01 and not self.steam:
            return
        x = self.world_x - cam_x
        if x < -260 or x > VIEW_WIDTH + 260:
            return

        blend_on()
        for ox, oy, sp in self.smoke:
            alpha = max(0.0, (1 - oy / 260) * 0.35) * max(self.intensity, 0.35)
            r = 16 + oy * 0.16
            sc = palette["smoke"]
            fill_polygon(
                [(x + ox - r, self.base_y + 120 + oy), (x + ox + r, self.base_y + 120 + oy),
                 (x + ox, self.base_y + 150 + oy + r)], with_alpha(sc, alpha))
        for ox, oy, sp in self.steam:
            a = max(0.0, (1 - oy / 190)) * 0.30
            fill_disc(x + ox, self.base_y + 40 + oy, 10 + oy * 0.12,
                      with_alpha(palette["steam"], a), 12)
        blend_off()

        if self.intensity > 0.01:
            # Flames: three layers -> dark tip, orange body, white-hot core.
            for i in range(8):
                ox = flicker(math.sin(i * 1.7 + self.t) * self.spread * 0.42, 6)
                oy = flicker(30 + (i % 5) * 26, 8)
                base_r = flicker(30 - (i % 5) * 3.5, 3) * self.intensity
                if base_r <= 1:
                    continue
                fill_disc(x + ox, self.base_y + oy + base_r * 0.9, base_r * 0.7,
                          (0.72, 0.22, 0.07), 14)                                 # dark tip
                fill_disc(x + ox, self.base_y + oy, base_r, (1.0, 0.48, 0.12), 16)  # body
                fill_disc(x + ox, self.base_y + oy - base_r * 0.3, base_r * 0.45,
                          (1.0, 0.90, 0.58), 14)                                  # core
            # Embers
            blend_on()
            for ox, oy, sp, r in self.embers:
                a = max(0.0, 1 - oy / 220) * 0.85 * self.intensity
                draw_circle_midpoint(x + ox, self.base_y + 40 + oy, r,
                                     with_alpha(palette["ember"], a), 2.5)
            blend_off()


# ================================================================ Person ====
SHIRTS = [(0.85, 0.30, 0.25), (0.22, 0.42, 0.75), (0.95, 0.78, 0.30),
          (0.30, 0.62, 0.42), (0.80, 0.80, 0.85), (0.55, 0.32, 0.68)]
TROUSERS = [(0.20, 0.22, 0.32), (0.32, 0.28, 0.24), (0.15, 0.30, 0.40), (0.28, 0.28, 0.30)]
SKINS = [(0.95, 0.78, 0.62), (0.80, 0.60, 0.44), (0.62, 0.44, 0.32), (0.90, 0.72, 0.56)]


class Person:
    """Proportioned pedestrian: head, neck, tapered torso, jointed limbs, shoes."""

    def __init__(self, world_x, target_x, speed=1.6, phase=0.0, mode="run",
                 look_back=False, scale=1.0):
        self.world_x = world_x
        self.target_x = target_x
        self.speed = speed
        self.phase = phase
        self.mode = mode                 # "run" (panic) | "walk"
        self.look_back = look_back
        self.look_timer = 0.0
        self.scale = scale
        rnd = random.Random(int(world_x * 7.3) + int(phase * 100))
        self.shirt = rnd.choice(SHIRTS)
        self.trousers = rnd.choice(TROUSERS)
        self.skin = rnd.choice(SKINS)
        self.dir = -1 if target_x < world_x else 1

    @property
    def alive(self):
        """Despawn once well past the target."""
        return abs(self.world_x - self.target_x) > 1 or self.mode == "walk"

    def update(self, dt=1.0):
        pausing = False
        if self.look_back:
            self.look_timer += dt
            pausing = 60 < self.look_timer < 130
        at_target = abs(self.world_x - self.target_x) < 0.6
        if not pausing and not at_target:
            step = self.speed * (1.0 if self.mode == "run" else 0.55) * dt
            if self.dir < 0:
                self.world_x = max(self.target_x, self.world_x - step)
            else:
                self.world_x = min(self.target_x, self.world_x + step)
            self.phase += (0.34 if self.mode == "run" else 0.16) * dt


    def head_pos(self, cam_x):
        return (self.world_x - cam_x, SIDEWALK_Y + 46 * self.scale)

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x
        if x < -50 or x > VIEW_WIDTH + 50:
            return

        s = self.scale * 0.65               # ~65% of the old stick figure height
        shade = palette["skin_shade"]
        skin = tuple(c * shade for c in self.skin)
        shirt = tuple(c * shade for c in self.shirt)
        trousers = tuple(c * shade for c in self.trousers)
        line = palette["outline"]

        ground = SIDEWALK_Y
        hip = ground + 46 * s
        shoulder = ground + 82 * s
        head_r = 8 * s
        head_y = shoulder + 12 * s + head_r

        running = self.mode == "run"
        pausing = self.look_back and 60 < self.look_timer < 150
        lean = (7 * s if running else 2 * s) * self.dir
        if pausing:
            lean = -2 * s * self.dir
        swing_amp = (18 if running else 8) * s
        swing = 0.0 if pausing else math.sin(self.phase) * swing_amp
        bob = 0.0 if pausing else abs(math.sin(self.phase)) * (3 * s if running else 1.2 * s)

        hx = x + lean                                    # head/shoulder x
        head_y += bob
        sh_y = shoulder + bob
        hip_y = hip + bob * 0.5

        # Head + face direction dot
        face = -self.dir if pausing else self.dir
        fill_disc(hx, head_y, head_r, skin, 20)
        draw_circle_midpoint(hx, head_y, head_r, line, 1.5)
        draw_circle_midpoint(hx + face * head_r * 0.45, head_y + head_r * 0.15, 1.2, line, 2.0)
        # Neck
        draw_line_bresenham(hx, head_y - head_r, x + lean * 0.6, sh_y, skin, 2.5 * s + 1)

        # Tapered torso (fill + Bresenham outline)
        tw_top = 11 * s
        tw_bot = 8 * s
        torso = [(x + lean - tw_top, sh_y), (x + lean + tw_top, sh_y),
                 (x + tw_bot, hip_y), (x - tw_bot, hip_y)]
        fill_polygon(torso, shirt)
        draw_polyline_bresenham(torso + [torso[0]], line, 1.5)

        # Arms with elbows (DDA)
        arm_up = 26 * s
        for side, sgn in ((0, 1), (1, -1)):
            sx = x + lean + sgn * tw_top * 0.8
            if running:
                elbow_y = sh_y - 6 * s + sgn * swing * 0.5
                hand_y = sh_y + arm_up * 0.6 + sgn * swing * 0.4   # arms raised
                elbow_x = sx + sgn * 12 * s
                hand_x = sx + sgn * 6 * s + swing * 0.5
            else:
                elbow_y = sh_y - 16 * s
                hand_y = hip_y + 2 * s
                elbow_x = sx + sgn * 7 * s + swing * 0.3
                hand_x = sx + sgn * 5 * s + swing * 0.6
            draw_line_dda(sx, sh_y - 2 * s, elbow_x, elbow_y, skin, 2.5)
            draw_line_dda(elbow_x, elbow_y, hand_x, hand_y, skin, 2.5)
            draw_circle_midpoint(hand_x, hand_y, 2.0 * s + 1, skin, 2.0)

        # Legs with knees + shoes
        stride = swing
        for sgn in (1, -1):
            leg_swing = stride * sgn
            knee_x = x + leg_swing * 0.55
            knee_y = ground + 24 * s
            foot_x = x + leg_swing
            foot_y = ground + (abs(leg_swing) * 0.25 if running else 0)
            draw_line_dda(x, hip_y, knee_x, knee_y, trousers, 3.0)
            draw_line_dda(knee_x, knee_y, foot_x, foot_y, trousers, 3.0)
            # Shoe segment
            draw_line_bresenham(foot_x - 2 * s, foot_y, foot_x + self.dir * 8 * s, foot_y,
                                (0.12, 0.12, 0.14), 3.0)


# ================================================================== Bird ====
class Bird:
    def __init__(self, world_x, y, speed, size):
        self.world_x = world_x
        self.y = y
        self.speed = speed
        self.size = size
        self.phase = random.uniform(0, 6)

    def update(self):
        self.world_x -= self.speed
        self.phase += 0.15
        if self.world_x < -100:
            self.world_x = WORLD_WIDTH + 100

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x * 0.5
        if x < -30 or x > VIEW_WIDTH + 30:
            return
        flap = math.sin(self.phase) * self.size * 0.5
        col = palette["outline"]
        draw_line_dda(x - self.size, self.y + flap, x, self.y, col, 2.0)
        draw_line_dda(x, self.y, x + self.size, self.y + flap, col, 2.0)


# =================================================================== Car ====
class Car:
    def __init__(self, world_x, color, speed=0.9):
        self.world_x = world_x
        self.color = color
        self.speed = speed
        self.wheel_phase = 0.0

    def update(self):
        self.world_x += self.speed
        self.wheel_phase += 0.2
        if self.world_x > WORLD_WIDTH + 150:
            self.world_x = -150

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x
        if x < -160 or x > VIEW_WIDTH + 160:
            return
        y = ROAD_BOTTOM + 22
        fill_polygon([(x, y), (x + 90, y), (x + 76, y + 26), (x + 14, y + 26)], self.color)
        fill_rect(x + 10, y + 26, 52, 22, self.color)
        draw_rect_bresenham(x + 10, y + 26, 52, 22, palette["outline"], 1.5)
        fill_rect(x + 16, y + 30, 40, 15, palette["window"])
        draw_line_bresenham(x, y, x + 90, y, palette["outline"], 1.5)
        for wx in (x + 22, x + 68):
            fill_disc(wx, y - 2, 12, (0.12, 0.12, 0.13), 20)
            draw_circle_midpoint(wx, y - 2, 12, (0.8, 0.8, 0.85), 1.5)
            for k in range(3):
                a = self.wheel_phase + k * 2 * math.pi / 3
                draw_line_bresenham(wx, y - 2, wx + math.cos(a) * 9, y - 2 + math.sin(a) * 9,
                                    (0.62, 0.62, 0.66), 1.0)

        # Night lights only.
        if palette["headlight_alpha"] > 0:
            hx, hy = x + 92, y + 12
            fill_cone(hx, hy, hx + 120, hy + 26, hx + 120, hy - 18,
                      palette["headlight"], palette["headlight_alpha"] * 0.7)
            draw_glow_rings(hx, hy, ((16, 0.10), (11, 0.18), (6, 0.35)),
                            palette["headlight"], 3.0)
            fill_disc(hx, hy, 4, palette["headlight"], 20)
            draw_glow_rings(x - 2, hy, ((12, 0.10), (7, 0.20)), palette["taillight"], 3.0)
            fill_disc(x - 2, hy, 3, palette["taillight"], 20)
        else:
            draw_circle_midpoint(x + 92, y + 12, 4, palette["headlight"], 1.5)
            draw_circle_midpoint(x - 2, y + 12, 4, palette["taillight"], 1.5)


# ============================================================= RoadLight ====
class RoadLight:
    """Tapered pole, base plate, curved Bresenham arm, lamp housing + night glow."""

    def __init__(self, world_x, height=170):
        self.world_x = world_x
        self.height = height

    def lamp_world_pos(self):
        return (self.world_x + 40, SIDEWALK_Y + self.height - 4)

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x
        if x < -80 or x > VIEW_WIDTH + 80:
            return
        base = SIDEWALK_Y
        body = palette["lamp_body"]

        # Base plate
        fill_polygon([(x - 11, base), (x + 11, base), (x + 8, base + 12), (x - 8, base + 12)], body)
        draw_polyline_bresenham([(x - 11, base), (x + 11, base), (x + 8, base + 12),
                                 (x - 8, base + 12), (x - 11, base)], palette["outline"], 1.5)

        # Tapered post: two Bresenham edges + fill between
        top = base + self.height
        fill_polygon([(x - 5, base + 12), (x + 5, base + 12), (x + 2.5, top), (x - 2.5, top)], body)
        draw_line_bresenham(x - 5, base + 12, x - 2.5, top, palette["outline"], 1.5)
        draw_line_bresenham(x + 5, base + 12, x + 2.5, top, palette["outline"], 1.5)

        # Curved arm from short Bresenham segments
        lamp_x, lamp_y = x + 40, top - 4
        draw_curve_bresenham(x, top, x + 22, top + 20, lamp_x, lamp_y, body, 3.0, segments=8)
        draw_curve_bresenham(x, top - 4, x + 22, top + 15, lamp_x, lamp_y - 4,
                             palette["outline"], 1.0, segments=8)

        # Lamp housing + bulb
        fill_polygon([(lamp_x - 14, lamp_y), (lamp_x + 14, lamp_y),
                      (lamp_x + 9, lamp_y + 11), (lamp_x - 9, lamp_y + 11)], body)
        draw_polyline_bresenham([(lamp_x - 14, lamp_y), (lamp_x + 14, lamp_y),
                                 (lamp_x + 9, lamp_y + 11), (lamp_x - 9, lamp_y + 11),
                                 (lamp_x - 14, lamp_y)], palette["outline"], 1.5)
        fill_disc(lamp_x, lamp_y - 3, 6, palette["lamp"], 20)

        if palette["lamp_glow"]:
            g = palette["lamp_glow"]
            draw_glow_disc(lamp_x, lamp_y - 3, 34, g, 0.22)
            # Soft downward cone onto the road
            fill_cone(lamp_x, lamp_y - 6, lamp_x - 66, ROAD_TOP - 30,
                      lamp_x + 66, ROAD_TOP - 30, g, palette["lamp_cone_alpha"] * 0.8)
            # One gentle pool on the asphalt
            draw_glow_disc(lamp_x, ROAD_TOP - 24, 70, g, 0.08)


# ================================================================== Tree ====
class Tree:
    def __init__(self, world_x, scale=1.0):
        self.world_x = world_x
        self.scale = scale
        self.t = random.uniform(0, 6)

    def update(self):
        self.t += 0.02

    def draw(self, cam_x, palette):
        x = self.world_x - cam_x
        if x < -120 or x > VIEW_WIDTH + 120:
            return
        y = BUILDING_BASE_Y          # same baseline as the houses
        g = self.scale * 1.55               # trees are noticeably taller now
        h = 70 * g
        tw = 9 * g                          # trunk half-width
        s = sway(self.world_x, self.t, 3.0)
        fill_rect(x - tw, y, tw * 2, h, palette["trunk"])
        draw_rect_bresenham(x - tw, y, tw * 2, h, palette["outline"], 1.5)
        draw_line_bresenham(x, y + h * 0.5, x + 14 * g, y + h * 0.85,
                            palette["trunk"], 2.0)
        draw_line_bresenham(x, y + h * 0.68, x - 13 * g, y + h * 0.95,
                            palette["trunk"], 2.0)

        clusters = ((0, h + 26 * g, 30, 0), (-24 * g, h + 8 * g, 22, 1),
                    (24 * g, h + 12 * g, 24, 1), (-10 * g, h + 38 * g, 18, 0),
                    (14 * g, h + 34 * g, 17, 1))
        for ox, oy, r, alt in clusters:
            col = palette["tree_alt"] if alt else palette["tree"]
            rr = r * g
            cx = x + ox + s * (0.4 + oy / (h * 3))
            fill_disc(cx, y + oy, rr, col, 22)
            fill_disc(cx - rr * 0.18, y + oy + rr * 0.18, rr * 0.6,
                      palette["tree_alt"] if not alt else palette["tree"], 18)



# =================================================================== Sky ====
class Sky:
    """Multi-band gradient, horizon glow, detailed sun / moon, stars."""

    def __init__(self):
        random.seed(7)
        self.stars = [(random.uniform(0, VIEW_WIDTH), random.uniform(260, VIEW_HEIGHT - 10),
                       random.uniform(0.8, 1.8), random.uniform(0, 6)) for _ in range(110)]
        self.craters = [(random.uniform(-0.55, 0.55), random.uniform(-0.55, 0.55),
                         random.uniform(0.10, 0.22)) for _ in range(7)]
        self.t = 0.0

    def update(self):
        self.t += 0.03

    def draw(self, cam_x, palette):
        bands = palette["sky_bands"]
        h = VIEW_HEIGHT - GROUND_Y
        n = len(bands) - 1
        steps = 30
        for i in range(steps):
            t = i / (steps - 1)
            seg = min(int(t * n), n - 1)
            local = t * n - seg
            col = lerp_color(bands[seg], bands[seg + 1], local)
            fill_rect(0, GROUND_Y + h * i / steps, VIEW_WIDTH, h / steps + 1, col)

        cx, cy = palette["celestial_pos"]

        # Warm sky tint / glow gradient behind the celestial body
        glow = palette["celestial_glow"]
        blend_on()
        for r, a in ((190, 0.05), (150, 0.07), (110, 0.10), (78, 0.14)):
            fill_disc(cx, cy, r, with_alpha(glow, a), 26)
        # Horizon haze band
        for i in range(6):
            fill_rect(0, GROUND_Y + i * 9, VIEW_WIDTH, 10,
                      with_alpha(palette["horizon_glow"],
                                 palette["horizon_glow_alpha"] * (1 - i / 6) * 0.5))
        blend_off()

        if palette["stars"]:
            for sx, sy, r, ph in self.stars:
                tw = 0.55 + 0.45 * abs(math.sin(self.t * 1.7 + ph))
                draw_glow_rings(sx, sy, ((r + 1.5, 0.15 * tw),), (1.0, 1.0, 0.95), 2.0)
                draw_circle_midpoint(sx, sy, r, (1.0, 1.0, 0.95 * tw), 2.0)

            # ---- Moon: disc + craters + halo + terminator ----
            R = 40
            fill_disc(cx, cy, R, palette["celestial"], 20)
            for ox, oy, cr in self.craters:
                fill_disc(cx + ox * R, cy + oy * R, cr * R, (0.78, 0.79, 0.78), 20)
                draw_circle_midpoint(cx + ox * R, cy + oy * R, cr * R, (0.70, 0.71, 0.71), 1.5)
            # Terminator shading arcs (sphere read)
            blend_on()
            for k in range(7):
                draw_arc_midpoint(cx + 5 + k * 1.2, cy, R - k * 1.6, 3.6, 2.9,
                                  (0.35, 0.37, 0.45, 0.10), 2.0)
            blend_off()
            draw_glow_rings(cx, cy, ((72, 0.05), (60, 0.08), (50, 0.12), (44, 0.18)),
                            palette["celestial_glow"], 3.0)
            draw_circle_midpoint(cx, cy, R, (0.85, 0.86, 0.88), 2.0)
        else:
            # ---- Sun: core + graded corona rings ----
            R = 38
            fill_disc(cx, cy, R, palette["celestial"], 20)
            fill_disc(cx, cy, R * 0.6, (1.0, 0.98, 0.80), 20)
            rings = []
            for k in range(10):
                rings.append((R + 6 + k * 8, 0.26 * (1 - k / 10)))
            draw_glow_rings(cx, cy, rings, palette["celestial_glow"], 3.0)
            # Rays as short Bresenham strokes
            blend_on()
            for k in range(16):
                a = self.t * 0.2 + k * math.pi / 8
                r0, r1 = R + 12, R + 30 + 8 * math.sin(self.t + k)
                draw_line_bresenham(cx + math.cos(a) * r0, cy + math.sin(a) * r0,
                                    cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                                    with_alpha(palette["celestial_glow"], 0.18), 2.0)
            blend_off()


# ================================================================= Truck ====
class Truck:
    """Fire truck: polygon body, midpoint-circle wheels, DDA water jet, night lights."""

    def __init__(self, screen_x=250):
        self.screen_x = screen_x
        self.wheel_phase = 0.0
        self.spraying = False
        self.jet_phase = 0.0
        self.beacon_phase = 0.0
        self.splashes = []

    def update(self, moving):
        if moving:
            self.wheel_phase += 0.25
        self.beacon_phase += 0.08
        if self.spraying:
            self.jet_phase += 0.3
            self.splashes.append([0.0, random.uniform(-1.5, 1.5), random.uniform(2.0, 4.5)])
        for s in self.splashes:
            s[0] += 1
            s[1] -= 0.18
        self.splashes = [s for s in self.splashes if s[0] < 40][:70]

    @property
    def nozzle(self):
        return (self.screen_x + 60, ROAD_BOTTOM + 26 + 92)

    def draw(self, cam_x, palette):
        x = self.screen_x
        y = ROAD_BOTTOM + 26
        red = (0.78, 0.13, 0.11)
        dark = palette["outline"]

        # Beacon glow tinting the asphalt (night mostly)
        beacon_red = int(self.beacon_phase * 2) % 2 == 0
        beacon_col = (1.0, 0.25, 0.22) if beacon_red else (0.35, 0.45, 1.0)
        a = palette["beacon_alpha"]
        draw_glow_disc(x + 90, y + 86, 60, beacon_col, a * 0.8, step=6, size=4.0)
        draw_glow_disc(x + 60, ROAD_TOP - 30, 150, beacon_col, a * 0.5, step=10, size=5.0)

        # Chassis + cabin
        fill_rect(x - 90, y, 150, 52, red)
        fill_rect(x + 60, y, 62, 74, red)
        fill_gradient_rect(x - 90, y, 150, 20, (0.55, 0.09, 0.08), red, bands=5)
        draw_rect_bresenham(x - 90, y, 150, 52, dark, 2.0)
        draw_rect_bresenham(x + 60, y, 62, 74, dark, 2.0)
        # Body trim stripe
        draw_line_bresenham(x - 88, y + 28, x + 58, y + 28, (0.95, 0.92, 0.85), 3.0)

        # Cabin window
        fill_rect(x + 72, y + 34, 38, 28, palette["window"])
        draw_rect_bresenham(x + 72, y + 34, 38, 28, dark, 1.5)

        # Tank + ladder
        fill_rect(x - 82, y + 52, 130, 16, (0.86, 0.86, 0.88))
        draw_rect_bresenham(x - 82, y + 52, 130, 16, dark, 1.5)
        for i in range(7):
            lx = x - 78 + i * 20
            draw_line_bresenham(lx, y + 54, lx, y + 66, dark, 1.5)

        # Beacon bar
        fill_rect(x + 78, y + 78, 26, 10, (0.2, 0.2, 0.22))
        draw_rect_bresenham(x + 78, y + 78, 26, 10, dark, 1.5)
        fill_disc(x + 90, y + 86, 7, beacon_col, 20)
        draw_glow_rings(x + 90, y + 86, ((24, 0.10), (16, 0.18), (10, 0.30)), beacon_col, 3.0)

        # Wheels
        for wx in (x - 56, x + 26, x + 92):
            fill_disc(wx, y - 4, 20, (0.12, 0.12, 0.13), 20)
            draw_circle_midpoint(wx, y - 4, 20, (0.85, 0.85, 0.88), 2.0)
            for k in range(4):
                ang = self.wheel_phase + k * math.pi / 2
                draw_line_bresenham(wx, y - 4, wx + math.cos(ang) * 15,
                                    y - 4 + math.sin(ang) * 15, (0.70, 0.70, 0.74), 1.5)

        # Twin headlights + cone, red rear lights
        for hy in (y + 20, y + 34):
            if palette["headlight_alpha"] > 0:
                fill_cone(x + 126, hy, x + 250, hy + 42, x + 250, hy - 34,
                          palette["headlight"], palette["headlight_alpha"])
                draw_glow_rings(x + 126, hy, ((26, 0.10), (18, 0.18), (10, 0.34)),
                                palette["headlight"], 3.0)
            fill_disc(x + 126, hy, 6, palette["headlight"], 14)
            draw_circle_midpoint(x + 126, hy, 7, palette["outline"], 1.5)
        for ry in (y + 16, y + 38):
            fill_disc(x - 88, ry, 4, palette["taillight"], 20)
            if palette["headlight_alpha"] > 0:
                draw_glow_rings(x - 88, ry, ((16, 0.10), (9, 0.20)), palette["taillight"], 3.0)

    def draw_water(self, target_screen_x, target_y, palette):
        """Animated DDA jet + spray fan, droplets and wall splash."""
        if not self.spraying:
            return
        nx, ny = self.nozzle
        # Hose nozzle
        draw_line_bresenham(nx - 14, ny - 8, nx + 6, ny, (0.75, 0.75, 0.80), 4.0)

        water = (0.55, 0.80, 0.98)
        # Thick arced jet: several parallel DDA polylines
        segs = 16
        for off in (-4, -1.5, 1.5, 4):
            prev = None
            for i in range(segs + 1):
                t = i / segs
                px = nx + (target_screen_x - nx) * t
                py = ny + (target_y - ny) * t + math.sin(t * math.pi) * 46 + off
                py += math.sin(self.jet_phase + t * 6) * 3
                if prev:
                    draw_line_dda(prev[0], prev[1], px, py, water, 3.0 if abs(off) < 2 else 2.0)
                prev = (px, py)

        # Spray fan at impact
        blend_on()
        for k in range(9):
            ang = math.pi * (0.25 + 0.5 * k / 8) + math.pi / 2
            r = 26 + 14 * math.sin(self.jet_phase + k)
            draw_line_dda(target_screen_x, target_y,
                          target_screen_x + math.cos(ang) * r,
                          target_y + math.sin(ang) * r, (0.70, 0.88, 1.0, 0.55), 2.0)
        blend_off()
        draw_glow_disc(target_screen_x, target_y, 30, water, 0.18, step=4, size=3.0)

        # Bouncing droplets off the wall
        for age, vy, r in self.splashes:
            t = age / 40
            dx = target_screen_x - 40 * t
            dy = target_y - 90 * t * t + vy * age * 0.8
            draw_circle_midpoint(dx, dy, r * (1 - t * 0.5), water, 2.0)


# ======================================================== HUD indicator =====
def draw_fire_indicator(t, active=True, extinguished=False):
    """Corner warning badge: 'the fire is over there, to the right'.

    Drawn in screen space (call after the world is drawn). Pulses while the
    fire is burning and turns into a calm green badge once it is out.
    """
    px, py = VIEW_WIDTH - 178, VIEW_HEIGHT - 108
    w, h = 158, 74
    pulse = 0.5 + 0.5 * math.sin(t * 4.0)

    if extinguished:
        accent = (0.30, 0.85, 0.50)
        glow_a = 0.16
    else:
        accent = (1.0, 0.42 + 0.18 * pulse, 0.12)
        glow_a = 0.12 + 0.16 * pulse

    blend_on()
    # Panel
    fill_polygon([(px, py), (px + w, py), (px + w, py + h), (px, py + h)],
                 with_alpha((0.05, 0.05, 0.08), 0.55))
    draw_polyline_bresenham([(px, py), (px + w, py), (px + w, py + h),
                             (px, py + h), (px, py)], accent, 2.0)
    draw_glow_disc(px + w * 0.5, py + h * 0.5, 92, accent, glow_a * 0.5)

    # Warning triangle
    tx, ty = px + 30, py + 22
    fill_polygon([(tx - 17, ty), (tx + 17, ty), (tx, ty + 31)], accent)
    draw_polyline_bresenham([(tx - 17, ty), (tx + 17, ty), (tx, ty + 31),
                             (tx - 17, ty)], (0.08, 0.08, 0.10), 1.5)
    if not extinguished:
        fill_rect(tx - 2, ty + 9, 4, 12, (0.08, 0.08, 0.10))
        fill_rect(tx - 2, ty + 4, 4, 4, (0.08, 0.08, 0.10))

    # Right-pointing arrow (direction of the fire)
    ax = px + 72
    ay = py + h * 0.5
    reach = 0.0 if extinguished else 6 * pulse
    for i in range(3):
        ox = ax + i * 17 + reach
        a = 1.0 - i * 0.28
        fill_polygon([(ox, ay - 12), (ox + 14, ay), (ox, ay + 12)],
                     with_alpha(accent, a))
    blend_off()
    return px, py, w, h
