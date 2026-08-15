# 🚒 Fire Truck Rescue — 2D Computer Graphics Simulation

A scenario-based 2D graphics simulation built with **Python + PyOpenGL**, where you drive a fire truck across a scrolling city to reach and extinguish a burning building — while residents evacuate and the scene shifts between day and night lighting.

Every line, circle, and curve in this project is rendered using **hand-implemented rasterization algorithms** (DDA, Bresenham, Midpoint Circle) rather than OpenGL's built-in primitives. Built-in `GL_TRIANGLE_FAN` fills are used only for solid area fills, as required by the project spec.

---

## Preview

- Drive a fire truck through three zones: **Fire Station → Safe Building → Burning Building**
- Watch pedestrians react, cars pass by, birds fly overhead, and street lamps light up at night
- Toggle **day/night mode** with a single keypress — every object reacts via a shared color palette
- Extinguish the fire with an animated water jet and watch residents evacuate to safety

---

## Controls

| Key | Action |
|---|---|
| `→` | Drive forward |
| `←` | Reverse |
| `↑` | Drive forward (fast) |
| `↓` | Reverse (fast) |
| `N` | Toggle night mode |
| `R` | Reset scenario |
| `Esc` | Quit |

---

## Requirements

- Python 3.8+
- [PyOpenGL](https://pypi.org/project/PyOpenGL/) and PyOpenGL-accelerate
- FreeGLUT (system dependency for the `OpenGL.GLUT` bindings)

### Install

```bash
pip install PyOpenGL PyOpenGL_accelerate
```

**Linux (Ubuntu/Debian)** — install FreeGLUT if `glutInit` fails:
```bash
sudo apt-get install freeglut3-dev
```

**Windows / macOS** — PyOpenGL typically bundles what's needed; if GLUT functions fail to load, install `freeglut` via your platform's package manager (e.g. `brew install freeglut` on macOS).

### Run

```bash
python main.py
```

---

## Project Structure

```
firetruck_project/
├── main.py         # Entry point: GLUT window, input handling, game loop
├── scene.py         # Builds the world, places all objects, drives scenario logic
├── camera.py         # Horizontal scroll/camera position, clamped & time-based
├── objects.py         # All drawable scene actors (Truck, Fire, Person, Building, ...)
├── algorithms.py         # Hand-written DDA / Bresenham / Midpoint Circle rasterizers
├── lighting.py         # DAY / NIGHT color palettes (data-driven lighting)
└── utils.py         # Shared constants and small math helpers
```

### How it fits together

```
utils.py  →  algorithms.py  →  lighting.py  →  objects.py  →  scene.py  →  camera.py  →  main.py
   (constants)   (pixel drawing)   (color data)   (actors)     (world)      (scroll)     (glue)
```

Each file only depends on the ones before it in this chain, so it's also the recommended reading order for understanding the codebase.

---

## Architecture Overview

### World space vs. screen space
The world is **3000px wide**, the visible viewport is **1000px wide**. Every object stores a fixed `world_x` position. At draw time, each object computes its screen position as:

```python
screen_x = world_x - camera.x
```

Objects fully outside the viewport are skipped early (simple frustum culling), keeping the frame rate stable even with a wide world full of buildings, trees, and pedestrians.

### Data-driven day/night lighting
`lighting.py` defines two dictionaries, `DAY` and `NIGHT`, sharing the exact same keys (`road`, `window_lit`, `headlight_alpha`, `celestial_pos`, etc.). No object contains day/night branching logic — every `draw()` method simply reads colors from whichever palette is currently active:

```python
palette = apply_lighting_mode(night_mode)
scene.draw(camera.x, palette)
```

Pressing `N` swaps the palette in `main.py`; every object across the entire scene updates instantly.

### Update / draw pattern
Every drawable object in `objects.py` follows the same contract:

```python
class SceneObject:
    def update(self, dt=1.0):
        ...  # advance animation state only, no drawing

    def draw(self, cam_x, palette):
        ...  # cull if off-screen, then render using algorithms.py primitives
```

`scene.py` calls `update()` on every object once per frame, then `draw()` on every object in back-to-front order (sky → road → buildings → fire → people → vehicles → truck → water) for correct visual layering.

### Hand-rolled rasterization
Per the project constraint, no line or circle is drawn using OpenGL's built-in `GL_LINES` / `glutSolidSphere`-style shortcuts. Instead, `algorithms.py` implements:

- **DDA** — used for water jets, lane markings, limb strokes
- **Bresenham** — used for nearly all outlines, edges, and structural lines
- **Midpoint Circle** — used for wheels, heads, stars, and craters

Filled areas (bodies, windows, flames, terrain) use `GL_TRIANGLE_FAN`, the one built-in shortcut the spec permits for solid fills — never for outlines.

### Scenario / game logic
`scene.py` tracks the story state:

1. Truck drives from the fire station toward the burning building.
2. On arrival (`camera.arrived`), pedestrians burst out of the burning building's door and run off-screen.
3. The truck begins spraying water; `Fire.intensity` gradually drops.
4. Once intensity reaches zero, the building is marked "scorched" and the HUD displays **"Fire Extinguished!"**

---

## Key Modules at a Glance

| File | Responsibility |
|---|---|
| `utils.py` | Constants (`WORLD_WIDTH`, `VIEW_WIDTH`, ...) and math helpers (`clamp`, `lerp_color`, `flicker`, `sway`, ...) |
| `algorithms.py` | Raw pixel-level drawing primitives (lines, circles, curves, fills, glow effects) |
| `lighting.py` | `DAY` / `NIGHT` palette dictionaries and the mode switcher |
| `objects.py` | All scene actors: `Road`, `Ground`, `Building`, `Fire`, `Person`, `Bird`, `Car`, `RoadLight`, `Tree`, `Sky`, `Truck` |
| `scene.py` | Builds the world, places objects, updates game/story state, orchestrates drawing |
| `camera.py` | Time-based horizontal scroll position, clamped to world bounds |
| `main.py` | GLUT window setup, input callbacks, the main render/update loop |

---

## Notes on Design Choices

- **Delta-time movement** — camera and animation speeds are scaled by real elapsed time (`dt`), so the truck moves at a consistent real-world speed regardless of frame rate (night mode is heavier to render than day mode).
- **Deterministic randomness** — buildings, trees, and pedestrians seed their own `random.Random` instances so their appearance stays fixed across frames instead of flickering.
- **Screen-space HUD** — the fire-direction indicator badge (`draw_fire_indicator`) is drawn independently of the scrolling world, directly in `main.py`, since it's a fixed UI overlay rather than a scene object.

---

## License

This project was built as a Computer Graphics coursework assignment. Feel free to fork and adapt for learning purposes.
