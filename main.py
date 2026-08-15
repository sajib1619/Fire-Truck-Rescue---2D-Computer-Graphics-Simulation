"""Fire Truck Rescue -- Scenario-Based 2D Graphics Simulation (Python + PyOpenGL).

Run:  python main.py     (from inside the firetruck_project folder)

Controls:
  Right Arrow : drive forward (world scrolls left)
  Left Arrow  : reverse
  Up Arrow    : drive forward FAST
  Down Arrow  : reverse FAST
  N           : toggle night mode
  R           : reset scenario
  Esc         : quit
"""

import sys
import time

from OpenGL.GL import (
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_MODELVIEW,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_PROJECTION,
    GL_SRC_ALPHA,
    glBlendFunc,
    glClear,
    glClearColor,
    glColor3f,
    glEnable,
    glLoadIdentity,
    glMatrixMode,
    glRasterPos2f,
    glViewport,
)
from OpenGL.GLU import gluOrtho2D
from OpenGL.GLUT import (
    GLUT_BITMAP_9_BY_15,
    GLUT_BITMAP_HELVETICA_18,
    GLUT_DOUBLE,
    GLUT_KEY_DOWN,
    GLUT_KEY_LEFT,
    GLUT_KEY_RIGHT,
    GLUT_KEY_UP,
    GLUT_RGB,
    glutBitmapCharacter,
    glutCreateWindow,
    glutDisplayFunc,
    glutIdleFunc,
    glutInit,
    glutInitDisplayMode,
    glutInitWindowPosition,
    glutInitWindowSize,
    glutKeyboardFunc,
    glutMainLoop,
    glutPostRedisplay,
    glutReshapeFunc,
    glutSpecialFunc,
    glutSpecialUpFunc,
    glutSwapBuffers,
    glutTimerFunc,
)

from camera import Camera
from objects import draw_fire_indicator
from lighting import apply_lighting_mode
from scene import Scene
from utils import VIEW_HEIGHT, VIEW_WIDTH

camera = Camera(speed=6.0)
scene = Scene()
night_mode = False
palette = apply_lighting_mode(night_mode)
_last_time = time.perf_counter()
_hud_t = 0.0


# ------------------------------------------------------------------ text ----
def draw_text(x, y, text, font=GLUT_BITMAP_9_BY_15, color=(1, 1, 1)):
    glColor3f(*color)
    glRasterPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))


# --------------------------------------------------------------- display ----
def display():
    glClear(GL_COLOR_BUFFER_BIT)
    glLoadIdentity()

    scene.draw(camera.x, palette)

    txt = palette["text"]
    draw_text(20, VIEW_HEIGHT - 30, "FIRE TRUCK RESCUE", GLUT_BITMAP_HELVETICA_18, txt)
    draw_text(20, VIEW_HEIGHT - 52,
              "RIGHT/LEFT = drive   UP/DOWN = drive fast   N = night   R = reset   Esc = quit",
              GLUT_BITMAP_9_BY_15, txt)
    draw_text(20, VIEW_HEIGHT - 74, "Progress: %d%%" % int(camera.x / max(camera.max_x, 1) * 100), GLUT_BITMAP_9_BY_15, txt)

    if scene.status == "Fire Extinguished!":
        draw_text(VIEW_WIDTH / 2 - 90, VIEW_HEIGHT - 120, "FIRE EXTINGUISHED!",
                  GLUT_BITMAP_HELVETICA_18, (0.35, 0.95, 0.55))
    else:
        draw_text(VIEW_WIDTH / 2 - 150, VIEW_HEIGHT - 120, scene.status,
                  GLUT_BITMAP_HELVETICA_18, txt)

    out = scene.fire.intensity <= 0.01
    px, py, w, h = draw_fire_indicator(_hud_t, active=True, extinguished=out)
    if out:
        draw_text(px + 74, py + 12, "ALL CLEAR", GLUT_BITMAP_9_BY_15, (0.35, 0.95, 0.55))
    else:
        draw_text(px + 78, py + 12, "FIRE AHEAD", GLUT_BITMAP_9_BY_15, (1.0, 0.55, 0.25))

    glutSwapBuffers()


def animate(_value):
    """Delta-time stepping: identical real-world speed in day and night mode."""
    global _last_time, _hud_t
    now = time.perf_counter()
    elapsed = now - _last_time
    _last_time = now
    # dt in 60 fps frame units, clamped so a hitch never teleports the truck.
    dt = max(0.2, min(3.0, elapsed / (1.0 / 60.0)))
    _hud_t += elapsed

    camera.update(dt)
    scene.update(camera, dt)
    glutPostRedisplay()
    glutTimerFunc(16, animate, 0)


# ---------------------------------------------------------------- input ----
def special_down(key, _x, _y):
    if key == GLUT_KEY_RIGHT:
        camera.scroll(1)
    elif key == GLUT_KEY_LEFT:
        camera.scroll(-1)
    elif key == GLUT_KEY_UP:            # boosted forward
        camera.scroll(1, fast=True)
    elif key == GLUT_KEY_DOWN:          # boosted reverse
        camera.scroll(-1, fast=True)


def special_up(_key, _x, _y):
    camera.stop()


def keyboard(key, _x, _y):
    global night_mode, palette
    ch = key.decode("utf-8", "ignore").lower() if isinstance(key, bytes) else str(key).lower()
    if ch == "n":
        night_mode = not night_mode
        palette = apply_lighting_mode(night_mode)
    elif ch == "r":
        camera.reset()
        scene.reset()
    elif key == b"\x1b":
        sys.exit(0)


def reshape(w, h):
    glViewport(0, 0, max(w, 1), max(h, 1))
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluOrtho2D(0, VIEW_WIDTH, 0, VIEW_HEIGHT)
    glMatrixMode(GL_MODELVIEW)


def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB)
    glutInitWindowSize(VIEW_WIDTH, VIEW_HEIGHT)
    glutInitWindowPosition(80, 60)
    glutCreateWindow(b"Fire Truck Rescue - CG Lab Project")

    glClearColor(0.0, 0.0, 0.0, 1.0)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    reshape(VIEW_WIDTH, VIEW_HEIGHT)

    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutSpecialFunc(special_down)
    glutSpecialUpFunc(special_up)
    glutKeyboardFunc(keyboard)
    global _last_time
    _last_time = time.perf_counter()
    glutTimerFunc(16, animate, 0)
    glutMainLoop()


if __name__ == "__main__":
    main()
