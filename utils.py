"""Small helpers: constants, easing, pseudo-noise, random flicker."""

import math
import random


WORLD_WIDTH = 3000
VIEW_WIDTH = 1000
VIEW_HEIGHT = 600
GROUND_Y = 90          # top of the sidewalk / base of buildings
ROAD_TOP = 150
ROAD_BOTTOM = 40
SIDEWALK_Y = ROAD_TOP + 4   # where people and poles stand
BUILDING_BASE_Y = SIDEWALK_Y + 34   # buildings sit behind the sidewalk, off the road


# keep a value in range
def clamp(value, low, high):
    return max(low, min(high, value))

# blend two numbers
def lerp(a, b, t):
    return a + (b - a) * t

# blend two colors
def lerp_color(a, b, t):
    return tuple(lerp(a[k], b[k], t) for k in range(3))


def ease_out(t):
    """Smooth deceleration curve for scroll easing."""
    t = clamp(t, 0.0, 1.0)
    return 1 - (1 - t) * (1 - t)


def ease_in_out(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def flicker(base, amount):
    """Random jitter around a base value (fire flames, droplets)."""
    return base + random.uniform(-amount, amount)


def noise1(x):
    """Cheap deterministic 1D noise in [0,1) -- used for speckle/sway."""
    v = math.sin(x * 12.9898) * 43758.5453
    return v - math.floor(v)


def sway(x, t, amount=1.0):
    """Slow deterministic sway offset (trees, foliage)."""
    return math.sin(t * 0.9 + x * 0.013) * amount


def jitter_color(color, amount=0.06):
    return tuple(clamp(c + random.uniform(-amount, amount), 0.0, 1.0) for c in color[:3])
