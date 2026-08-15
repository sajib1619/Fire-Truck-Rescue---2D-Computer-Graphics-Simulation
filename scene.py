"""Builds and holds every object at its world_x, per zone, and runs the sequence."""

import random

from objects import Bird, Building, Car, Fire, Ground, Person, Road, RoadLight, Sky, Tree, Truck
from utils import BUILDING_BASE_Y, GROUND_Y, SIDEWALK_Y, VIEW_HEIGHT, VIEW_WIDTH, WORLD_WIDTH


POLE_SPACING = 340
POLE_OFFSET = 90



class Scene:
    def __init__(self):
        self.build()

    # ------------------------------------------------------------ build ----
    def build(self):
        self.sky = Sky()
        self.ground = Ground()
        self.road = Road()
        self.truck = Truck(screen_x=250)

        # Zone 1 (0-1000): fire station
        self.station = Building(180, 380, 260, kind="station", label="FIRE STATION")
        # Zone 2 (1000-2000): safe building
        self.safe = Building(1300, 340, 320, kind="normal", lit_windows=True)
        # Zone 3 (2000-3000): burning building
        self.burning = Building(2450, 360, 300, kind="burning", lit_windows=False)

        self.buildings = [self.station, self.safe, self.burning]

        self.fire = Fire(self.burning.world_x + self.burning.width / 2,
                         BUILDING_BASE_Y + self.burning.height - 40,
                         spread=self.burning.width * 0.8)

        self.trees = [Tree(x, s) for x, s in
                      ((640, 1.0), (960, 0.9), (1180, 0.95), (1700, 1.05),
                       (1980, 0.9), (2260, 1.0), (2860, 0.95))]

        self.lights = self._place_lights()

        self.cars = [
            Car(1150, (0.20, 0.42, 0.75)),
            Car(1720, (0.85, 0.72, 0.20)),
            Car(2050, (0.30, 0.55, 0.35), speed=0.6),
        ]

        random.seed(11)
        self.birds = [Bird(random.uniform(0, WORLD_WIDTH),
                           random.uniform(400, VIEW_HEIGHT - 40),
                           random.uniform(0.6, 1.6),
                           random.randint(8, 13)) for _ in range(7)]

        self.people = []
        self.spawn_timer = 0
        self._spawn_initial_pedestrians()

        self.arrived = False
        self.spray_timer = 0
        self.status = "Press RIGHT ARROW (or UP to go faster) to reach the fire"

    def _place_lights(self):
        """Evenly spaced sidewalk poles across the whole world.

        Poles are never skipped -- they are drawn after the buildings, so a
        pole standing in front of a house simply overlaps it in the
        foreground, which is what a real street looks like.
        """
        lights = []
        x = POLE_OFFSET
        while x < WORLD_WIDTH:
            lights.append(RoadLight(x))
            x += POLE_SPACING
        return lights


    def reset(self):
        self.build()

    # ------------------------------------------------------------ people ---
    def _spawn_initial_pedestrians(self):
        """Nobody escapes yet -- only two onlookers stand beside the house.

        The residents come running out of the door the moment the truck
        arrives (see `_evacuate`).
        """
        rnd = random.Random(5)
        for i in range(2):
            wx = self.burning.world_x + self.burning.width + rnd.uniform(70, 170)
            self.people.append(Person(wx, self.burning.world_x + self.burning.width + 40,
                                      speed=rnd.uniform(0.7, 1.0),
                                      phase=rnd.uniform(0, 6),
                                      mode="walk", scale=rnd.uniform(0.92, 1.02)))

    def _evacuate(self, camera):
        """On arrival: people burst out of the door and run off the left edge."""
        rnd = random.Random(23)
        door = self.burning.door_world_x
        escape_x = camera.x - 160          # well past the left edge of the screen
        for i in range(4):
            self.people.append(Person(door + rnd.uniform(-25, 25),
                                      escape_x - i * 30,
                                      speed=rnd.uniform(2.6, 3.4),
                                      phase=rnd.uniform(0, 6),
                                      mode="run",
                                      look_back=(i == 1),
                                      scale=rnd.uniform(0.88, 1.04)))

    def _update_people(self, camera, dt=1.0):
        for p in self.people:
            p.update(dt)
        # Runners are removed once they are fully off the left of the screen.
        self.people = [p for p in self.people if p.world_x - camera.x > -150]

    # ----------------------------------------------------------- update ----
    def update(self, camera, dt=1.0):
        self.truck.update(camera.moving)
        self.fire.update()
        self.sky.update()
        for t in self.trees:
            t.update()
        for b in self.buildings:
            b.update()
        for group in (self.birds, self.cars):
            for obj in group:
                obj.update()
        self._update_people(camera, dt)


        if camera.arrived:
            if not self.arrived:
                self.arrived = True
                self.truck.spraying = True
                self._evacuate(camera)
                self.status = "People escaping -- pouring water..."
            self.spray_timer += dt
            if self.spray_timer > 60:
                self.fire.intensity = max(0.0, self.fire.intensity - 0.008 * dt)
            if self.fire.intensity <= 0.01:
                self.truck.spraying = False
                self.burning.scorched = True
                self.status = "Fire Extinguished!"
        elif camera.x > 20:
            self.status = "Driving... UP/DOWN = boost, N = night, R = reset"


    # ------------------------------------------------------------- draw ----
    def draw(self, cam_x, palette):
        self.sky.draw(cam_x, palette)
        for bird in self.birds:
            bird.draw(cam_x, palette)
        self.ground.draw(cam_x, palette)
        self.road.draw(cam_x, palette)

        for tree in self.trees:
            tree.draw(cam_x, palette)
        for building in self.buildings:
            building.draw(cam_x, palette)

        # Flickering fire light spill on wall, road and nearby people.
        near = [p.head_pos(cam_x) for p in self.people
                if abs(p.world_x - self.fire.world_x) < 420]
        self.fire.draw_light_spill(cam_x, palette, near)
        self.fire.draw(cam_x, palette)

        for person in self.people:
            person.draw(cam_x, palette)
        for car in self.cars:
            car.draw(cam_x, palette)
        for light in self.lights:
            light.draw(cam_x, palette)

        self.truck.draw(cam_x, palette)
        target_x = self.burning.world_x + 60 - cam_x
        self.truck.draw_water(target_x, BUILDING_BASE_Y + self.burning.height - 60, palette)
