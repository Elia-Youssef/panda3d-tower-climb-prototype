"""3D Tower Climb Prototype - Panda3D.

Run with:  python main.py

A self-contained, asset-free 3D tower-climbing prototype. A box/capsule player climbs
a single fixed vertical tower of spiraling ledges around a central column, jumping from
ledge to ledge up to a marked goal platform at the top. A third-person camera follows
behind and above the player and pitches up as the climb gets higher so the next ledge
stays in view.

  * Reaching the goal platform ends the run in victory (win message + elapsed time +
    restart prompt).
  * Falling below the fall-threshold height ends the run immediately in failure (shows
    the highest ledge reached + restart prompt).
  * The current ledge "X / N" and an elapsed timer are shown on screen at all times.
  * R restarts at any time (including from either end state).

All visuals are built from directly constructed Panda3D Geom boxes with solid vertex
colors. No external models, textures, audio, or fonts are loaded.

Controls:
    W / A / S / D   move (relative to the camera direction)
    Space           jump
    R               restart the climb (any time)
    Escape          quit

Tested with Panda3D 1.10.16 on Python 3.x.
"""

import math
import os
import sys

from panda3d.core import (
    loadPrcFile,
    loadPrcFileData,
    Filename,
    ClockObject,
    Vec3,
    Point3,
    GeomVertexFormat,
    GeomVertexData,
    GeomVertexWriter,
    Geom,
    GeomTriangles,
    GeomNode,
    TextNode,
    AntialiasAttrib,
)

# Load the optional window configuration before ShowBase starts (resolved relative
# to this file so `python main.py` works from any working directory).
_HERE = os.path.dirname(os.path.abspath(__file__))
_PRC = os.path.join(_HERE, "Config.prc")
if os.path.exists(_PRC):
    loadPrcFile(Filename.fromOsSpecific(_PRC))

from direct.showbase.ShowBase import ShowBase
from direct.gui.OnscreenText import OnscreenText

# =============================================================================
# TUNABLE CONSTANTS
# Every ledge position, the goal position, the fall threshold, and all gameplay
# constants (move speed, jump height, gravity, camera offsets) live here, BEFORE the
# geometry helpers and the TowerClimb class that use them, so values can be tuned
# without touching the gameplay logic.
# =============================================================================

# -- Window ----------------------------------------------------------------
WINDOW_TITLE = "3D Tower Climb Prototype"
WIN_SIZE = (1280, 720)
BACKGROUND_COLOR = (0.05, 0.06, 0.12, 1.0)  # deep night sky (tower floats in space)

# -- Solid colors (r, g, b, a); no textures anywhere ------------------------
COLOR_COLUMN = (0.26, 0.28, 0.36, 1.0)  # central column (slate)
COLOR_START = (0.93, 0.78, 0.26, 1.0)  # start platform (gold)
COLOR_GOAL = (0.93, 0.20, 0.22, 1.0)  # goal platform (red)
COLOR_GOAL_MARKER = (1.00, 0.90, 0.25, 1.0)  # goal marker pole (bright yellow)
COLOR_PLAYER_BODY = (0.18, 0.62, 1.00, 1.0)  # player (blue)
COLOR_PLAYER_HEAD = (0.55, 0.82, 1.00, 1.0)
COLOR_PLAYER_FACE = (0.97, 0.97, 0.40, 1.0)  # small front marker (shows facing)
LEDGE_PALETTE = [  # climb ledges cycle through these
    (0.30, 0.72, 0.52, 1.0),
    (0.36, 0.55, 0.86, 1.0),
    (0.78, 0.46, 0.80, 1.0),
    (0.86, 0.56, 0.30, 1.0),
    (0.42, 0.74, 0.78, 1.0),
    (0.74, 0.44, 0.46, 1.0),
]

# -- Tower shape -----------------------------------------------------------
# The tower is a spiral of ledges around a central column. Ledge i sits at angle
# (ANGLE_OFFSET + i * LEDGE_ANGLE_STEP) on a circle of radius SPIRAL_RADIUS, raised by
# i * LEDGE_RISE. Index 0 is the (larger) start platform at the bottom; index
# NUM_LEDGES is the (larger, marked) goal platform at the top.
NUM_LEDGES = 12  # number of climb ledges (>= 10, with margin)
SPIRAL_RADIUS = 7.0  # horizontal distance of each ledge from the column axis
LEDGE_ANGLE_STEP = 55.0  # degrees turned per ledge around the column
ANGLE_OFFSET = 90.0  # angle of the start platform (degrees)
LEDGE_RISE = 2.0  # vertical gain per ledge
BASE_Z = 0.0  # top surface height of the start platform
LEDGE_HALF = 2.2  # half-extent (x and y) of a climb ledge top
LEDGE_THICK = 0.5  # ledge box thickness (z)
START_HALF = 3.0  # the start platform is larger
GOAL_HALF = 2.7  # the goal platform is larger
COLUMN_HALF = 1.8  # central column half-width
GOAL_MARKER_HEIGHT = 3.2  # height of the marker pole on the goal platform

# -- Derived layout (still module-level: a comprehension, not a def) --------
# LEDGE_POSITIONS[i] = (x, y, top_z) of ledge i's top surface. Index 0 = start,
# index NUM_LEDGES = goal. The gameplay reads these directly, so changing the tunables
# above retunes the whole tower with no logic edits.
LEDGE_POSITIONS = [
    (
        SPIRAL_RADIUS * math.cos(math.radians(ANGLE_OFFSET + i * LEDGE_ANGLE_STEP)),
        SPIRAL_RADIUS * math.sin(math.radians(ANGLE_OFFSET + i * LEDGE_ANGLE_STEP)),
        BASE_Z + i * LEDGE_RISE,
    )
    for i in range(NUM_LEDGES + 1)
]
GOAL_POSITION = LEDGE_POSITIONS[NUM_LEDGES]
START_POSITION = LEDGE_POSITIONS[0]
COLUMN_HEIGHT = (
    BASE_Z + NUM_LEDGES * LEDGE_RISE + 6.0
)  # column rises above the top ledge

# -- Fall threshold --------------------------------------------------------
# Dropping below this height ends the run in failure.
FALL_THRESHOLD = BASE_Z - 8.0

# -- Player physics (units; per-second values are delta-time scaled) --------
MOVE_SPEED = 6.5  # horizontal move speed (also the in-air control speed)
JUMP_VELOCITY = 12.0  # initial upward velocity of a jump
GRAVITY = 20.0  # downward acceleration
PLAYER_HALF = 0.45  # player half-width (x, y)
PLAYER_HEIGHT = 1.7  # player total height (feet at the node origin)
GROUND_EPS = 0.30  # vertical tolerance for landing / standing on a ledge
DT_CLAMP = 0.05  # cap per-frame dt so a stall cannot tunnel the player

# -- Camera (third-person follow; offsets along the camera heading) ---------
CAM_BACK = 15.0  # distance the camera trails behind the player
CAM_HEIGHT = 6.5  # height of the camera above the player's feet
CAM_LOOK_BLEND = 0.30  # how far the look target leans toward the next ledge
CAM_LOOK_UP = 0.35  # base upward bias of the look target
CAM_PITCH_GAIN = 0.07  # extra upward look per unit climbed: tilts the camera
# up as the player ascends so upcoming ledges stay in view
CAM_SMOOTH = 6.0  # follow / heading responsiveness (frame-rate independent)
CAM_MIN_RADIUS = COLUMN_HALF + 1.6  # keep the camera from sinking into the column


# =============================================================================
# PROCEDURAL GEOMETRY HELPERS  (stateless; build Geoms from solid vertex colors)
# =============================================================================


def _geom_node(name, verts, tris):
    """Build a GeomNode from vertex (x,y,z,r,g,b,a) tuples and (i,j,k) triangles."""
    fmt = GeomVertexFormat.getV3c4()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vdata.setNumRows(len(verts))
    vw = GeomVertexWriter(vdata, "vertex")
    cw = GeomVertexWriter(vdata, "color")
    for v in verts:
        vw.addData3(v[0], v[1], v[2])
        cw.addData4(v[3], v[4], v[5], v[6])
    prim = GeomTriangles(Geom.UHStatic)
    for t in tris:
        prim.addVertices(t[0], t[1], t[2])
    prim.closePrimitive()
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode(name)
    node.addGeom(geom)
    return node


def _add_box(verts, tris, x0, x1, y0, y1, z0, z1, color):
    """Append an axis-aligned box (all six faces) in local coords with one color."""
    c = color
    corners = [
        (x0, y0, z0),
        (x1, y0, z0),
        (x1, y1, z0),
        (x0, y1, z0),
        (x0, y0, z1),
        (x1, y0, z1),
        (x1, y1, z1),
        (x0, y1, z1),
    ]
    base = len(verts)
    for p in corners:
        verts.append((p[0], p[1], p[2], c[0], c[1], c[2], c[3]))
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]
    for a, b, d, e in faces:
        tris.append((base + a, base + b, base + d))
        tris.append((base + a, base + d, base + e))


def heading_from_vec(dx, dy):
    """Panda heading (deg) so a node's local +Y forward aligns to (dx, dy)."""
    return math.degrees(math.atan2(-dx, dy))


def ledge_half_extent(index):
    """Half-extent (x and y) of ledge `index`: bigger for the start and goal pads."""
    if index == 0:
        return START_HALF
    if index == NUM_LEDGES:
        return GOAL_HALF
    return LEDGE_HALF


def lerp_angle(a, b, t):
    """Interpolate angle a -> b (degrees) along the shortest direction."""
    diff = (b - a + 180.0) % 360.0 - 180.0
    return a + diff * t


# =============================================================================
# APPLICATION
# =============================================================================


class TowerClimb(ShowBase):
    def __init__(self):
        # Apply the window constants before the window opens.
        loadPrcFileData("", "window-title {}".format(WINDOW_TITLE))
        loadPrcFileData("", "win-size {} {}".format(WIN_SIZE[0], WIN_SIZE[1]))
        super().__init__()

        self.clock = ClockObject.getGlobalClock()
        self.disableMouse()
        self.setBackgroundColor(*BACKGROUND_COLOR)
        try:
            self.render.setAntialias(AntialiasAttrib.MAuto)
        except Exception:
            pass

        # ---- build the world ----
        self._build_column()
        self._build_ledges()
        self._build_player()
        self._build_hud()

        # ---- input ----
        self.keys = {"w": False, "a": False, "s": False, "d": False}
        for k in self.keys:
            self.accept(k, self._set_key, [k, True])
            self.accept(k + "-up", self._set_key, [k, False])
        self.accept("space", self._jump)
        self.accept("r", self.reset_climb)
        self.accept("escape", self.userExit)

        # ---- state + the single update task (added exactly once) ----
        self.cam_h = 0.0
        self.target_h = 0.0
        self.reset_climb()
        self.taskMgr.add(self._update, "climb-update")

    # ----------------------------------------------------------- world build
    def _build_column(self):
        verts, tris = [], []
        _add_box(
            verts,
            tris,
            -COLUMN_HALF,
            COLUMN_HALF,
            -COLUMN_HALF,
            COLUMN_HALF,
            BASE_Z - 1.5,
            COLUMN_HEIGHT,
            COLOR_COLUMN,
        )
        self.column_np = self.render.attachNewNode(_geom_node("column", verts, tris))

    def _build_ledges(self):
        verts, tris = [], []
        for i, (lx, ly, top) in enumerate(LEDGE_POSITIONS):
            half = ledge_half_extent(i)
            if i == 0:
                color = COLOR_START
            elif i == NUM_LEDGES:
                color = COLOR_GOAL
            else:
                color = LEDGE_PALETTE[(i - 1) % len(LEDGE_PALETTE)]
            _add_box(
                verts,
                tris,
                lx - half,
                lx + half,
                ly - half,
                ly + half,
                top - LEDGE_THICK,
                top,
                color,
            )
        # bright marker pole on the goal platform so the goal is clearly marked
        gx, gy, gtop = GOAL_POSITION
        _add_box(
            verts,
            tris,
            gx - 0.25,
            gx + 0.25,
            gy - 0.25,
            gy + 0.25,
            gtop,
            gtop + GOAL_MARKER_HEIGHT,
            COLOR_GOAL_MARKER,
        )
        self.ledges_np = self.render.attachNewNode(_geom_node("ledges", verts, tris))
        self.ledges_np.setTwoSided(True)

    def _build_player(self):
        verts, tris = [], []
        h = PLAYER_HALF
        # body (legs + torso), head, and a small front marker (faces +Y)
        _add_box(verts, tris, -h, h, -h, h, 0.15, 1.15, COLOR_PLAYER_BODY)
        _add_box(
            verts,
            tris,
            -h * 0.8,
            h * 0.8,
            -h * 0.8,
            h * 0.8,
            1.15,
            PLAYER_HEIGHT,
            COLOR_PLAYER_HEAD,
        )
        _add_box(
            verts,
            tris,
            -0.12,
            0.12,
            h * 0.8,
            h * 0.8 + 0.18,
            1.30,
            1.55,
            COLOR_PLAYER_FACE,
        )
        self.player = self.render.attachNewNode(_geom_node("player", verts, tris))
        self.player.setTwoSided(True)

    # ------------------------------------------------------------------- HUD
    def _build_hud(self):
        self.ledge_text = OnscreenText(
            text="Ledge: 0 / {}".format(NUM_LEDGES),
            pos=(-1.28, 0.90),
            scale=0.085,
            fg=(1, 1, 1, 1),
            align=TextNode.ALeft,
            mayChange=True,
            shadow=(0, 0, 0, 0.7),
        )
        self.timer_text = OnscreenText(
            text="Time: 0.0",
            pos=(-1.28, 0.80),
            scale=0.07,
            fg=(1, 1, 0.6, 1),
            align=TextNode.ALeft,
            mayChange=True,
            shadow=(0, 0, 0, 0.7),
        )
        self.controls_text = OnscreenText(
            text="W/A/S/D Move (camera-relative)    Space Jump    R Restart",
            pos=(0.0, -0.93),
            scale=0.05,
            fg=(0.95, 0.95, 0.95, 1),
            align=TextNode.ACenter,
            mayChange=False,
            shadow=(0, 0, 0, 0.7),
        )
        self.end_text = OnscreenText(
            text="",
            pos=(0.0, 0.10),
            scale=0.10,
            fg=(0.6, 1.0, 0.6, 1),
            align=TextNode.ACenter,
            mayChange=True,
            shadow=(0, 0, 0, 0.85),
        )
        self.end_text.hide()

    # --------------------------------------------------------------- helpers
    def _set_key(self, key, value):
        self.keys[key] = value

    def _jump(self):
        if self.state == "climbing" and self.grounded:
            self.vz = JUMP_VELOCITY
            self.grounded = False

    def _support_top(self, x, y, feet_z, prev_z):
        """Highest ledge the player lands on / stands on at (x, y), else None.

        A ledge supports the player when (x, y) is within its footprint and the feet
        cross its top surface from above (descending). Returns (index, top_z).
        """
        best = None
        for i, (lx, ly, top) in enumerate(LEDGE_POSITIONS):
            half = ledge_half_extent(i)
            if abs(x - lx) <= half and abs(y - ly) <= half:
                if prev_z >= top - GROUND_EPS and feet_z <= top + GROUND_EPS:
                    if best is None or top > best[1]:
                        best = (i, top)
        return best

    # ----------------------------------------------------------------- reset
    def reset_climb(self):
        """Pure state reset - never recreates nodes, tasks, or HUD elements."""
        self.player.setPos(START_POSITION[0], START_POSITION[1], START_POSITION[2])
        self.vz = 0.0
        self.grounded = True
        self.on_ledge = 0
        self.highest = 0
        self.elapsed = 0.0
        self.state = "climbing"

        # face the camera toward the first ledge so the climb is framed at the start
        nx = LEDGE_POSITIONS[1][0] - START_POSITION[0]
        ny = LEDGE_POSITIONS[1][1] - START_POSITION[1]
        self.cam_h = heading_from_vec(nx, ny)
        self.target_h = self.cam_h
        self.player.setH(self.cam_h)

        self.ledge_text.setText("Ledge: 0 / {}".format(NUM_LEDGES))
        self.timer_text.setText("Time: 0.0")
        self.end_text.hide()

        self._snap_camera()

    # ---------------------------------------------------------------- camera
    def _camera_position(self):
        """Camera placed behind (along the heading) and above the player."""
        hr = math.radians(self.cam_h)
        fx, fy = -math.sin(hr), math.cos(hr)
        ppos = self.player.getPos()
        cx = ppos.x - fx * CAM_BACK
        cy = ppos.y - fy * CAM_BACK
        # keep the camera from sinking into the central column
        radius = math.hypot(cx, cy)
        if radius < CAM_MIN_RADIUS and radius > 1e-4:
            scale = CAM_MIN_RADIUS / radius
            cx, cy = cx * scale, cy * scale
        return Point3(cx, cy, ppos.z + CAM_HEIGHT)

    def _look_target(self):
        """A point between the player and the upcoming ledge (keeps it in view).

        The vertical bias grows with how high the player has climbed (CAM_PITCH_GAIN
        times the height above the base), so the camera visibly tilts up as the player
        ascends and the upcoming ledges above stay in frame. At the bottom (climb = 0)
        the bias is just CAM_LOOK_UP, keeping the start view shallow so the top of the
        tower stays hidden.
        """
        ppos = self.player.getPos()
        ni = min(self.highest + 1, NUM_LEDGES)
        nl = LEDGE_POSITIONS[ni]
        b = CAM_LOOK_BLEND
        climb = max(0.0, ppos.z - BASE_Z)
        tx = ppos.x * (1.0 - b) + nl[0] * b
        ty = ppos.y * (1.0 - b) + nl[1] * b
        tz = (
            (ppos.z + PLAYER_HEIGHT * 0.5) * (1.0 - b)
            + nl[2] * b
            + CAM_LOOK_UP
            + CAM_PITCH_GAIN * climb
        )
        return Point3(tx, ty, tz)

    def _snap_camera(self):
        """Place the camera with no smoothing swing (used on reset)."""
        self.camera.setPos(self._camera_position())
        self.camera.lookAt(self._look_target())

    def _update_camera(self, dt):
        alpha = 1.0 - math.exp(-CAM_SMOOTH * dt)
        self.cam_h = lerp_angle(self.cam_h, self.target_h, alpha)
        self.player.setH(self.cam_h)
        self.camera.setPos(self._camera_position())
        self.camera.lookAt(self._look_target())

    # ------------------------------------------------------------ main update
    def _update(self, task):
        dt = self.clock.getDt()
        if dt > DT_CLAMP:
            dt = DT_CLAMP

        if self.state == "climbing":
            self._update_player(dt)
        if self.state == "climbing":
            self.elapsed += dt
            self.timer_text.setText("Time: {:.1f}".format(self.elapsed))

        self._update_camera(dt)
        return task.cont

    def _update_player(self, dt):
        # ---- horizontal velocity from input, in the camera's horizontal frame ----
        hr = math.radians(self.cam_h)
        fx, fy = -math.sin(hr), math.cos(hr)  # camera forward (W)
        rx, ry = math.cos(hr), math.sin(hr)  # camera right   (D)
        mx = my = 0.0
        if self.keys["w"]:
            mx += fx
            my += fy
        if self.keys["s"]:
            mx -= fx
            my -= fy
        if self.keys["d"]:
            mx += rx
            my += ry
        if self.keys["a"]:
            mx -= rx
            my -= ry
        mag = math.hypot(mx, my)
        if mag > 1e-6:
            mx, my = mx / mag * MOVE_SPEED, my / mag * MOVE_SPEED
            self.target_h = heading_from_vec(mx, my)

        # ---- gravity + integrate ----
        self.vz -= GRAVITY * dt
        prev_z = self.player.getZ()
        x = self.player.getX() + mx * dt
        y = self.player.getY() + my * dt
        z = prev_z + self.vz * dt

        # ---- land on / stand on a ledge (swept against the ledge tops) ----
        sup = self._support_top(x, y, z, prev_z) if self.vz <= 0.0 else None
        if sup is not None:
            idx, top = sup
            z = top
            self.vz = 0.0
            self.grounded = True
            self.on_ledge = idx
            if idx > self.highest:
                self.highest = idx
                self.ledge_text.setText(
                    "Ledge: {} / {}".format(self.highest, NUM_LEDGES)
                )
            if idx == NUM_LEDGES:
                self.player.setPos(x, y, z)
                self._win()
                return
        else:
            self.grounded = False

        self.player.setPos(x, y, z)

        # ---- fall failure ----
        if z < FALL_THRESHOLD:
            self._fail()

    def _win(self):
        self.state = "won"
        self.vz = 0.0
        self.ledge_text.setText("Ledge: {} / {}".format(NUM_LEDGES, NUM_LEDGES))
        self.end_text["fg"] = (0.6, 1.0, 0.6, 1)
        self.end_text.setText(
            "YOU REACHED THE TOP!\nTime: {:.1f} s\nPress R to restart".format(
                self.elapsed
            )
        )
        self.end_text.show()

    def _fail(self):
        self.state = "lost"
        self.vz = 0.0
        self.end_text["fg"] = (1.0, 0.5, 0.5, 1)
        self.end_text.setText(
            "YOU FELL!\nHighest ledge reached: {} / {}\nPress R to restart".format(
                self.highest, NUM_LEDGES
            )
        )
        self.end_text.show()


def main():
    TowerClimb().run()


if __name__ == "__main__":
    main()
