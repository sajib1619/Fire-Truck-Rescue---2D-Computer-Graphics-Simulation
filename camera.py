"""Camera / scrolling logic with clamping.

Movement is time-based (delta-time scaled), so the truck travels at exactly the
same real-world speed in day mode and in the heavier-to-render night mode.
"""

from utils import VIEW_WIDTH, WORLD_WIDTH, clamp


class Camera:
    def __init__(self, speed=6.0, boost=11.0):
        self.x = 0.0
        self.speed = speed          # normal speed, pixels per 1/60 s
        self.boost = boost          # fast speed (UP / DOWN arrows)
        self.max_x = WORLD_WIDTH - VIEW_WIDTH   # stops exactly at the fire
        self.moving = 0             # -1 back, 0 idle, +1 forward
        self.fast = False

    def scroll(self, direction, fast=False):
        """direction: +1 drives forward, -1 reverses. fast: boosted speed."""
        self.moving = direction
        self.fast = fast

    def stop(self):
        self.moving = 0
        self.fast = False

    @property
    def current_speed(self):
        return self.boost if self.fast else self.speed

    def update(self, dt=1.0):
        """dt is in 60 fps frame units (1.0 == one 16.7 ms frame)."""
        if self.moving:
            step = self.current_speed * self.moving * dt
            self.x = clamp(self.x + step, 0.0, self.max_x)

    @property
    def arrived(self):
        return self.x >= self.max_x - 0.5

    def reset(self):
        self.x = 0.0
        self.moving = 0
        self.fast = False
