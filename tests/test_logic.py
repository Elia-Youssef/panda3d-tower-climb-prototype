"""End-to-end logic harness for the 3D Tower Climb Prototype (headless / offscreen).

Builds the real TowerClimb in an offscreen window with a fixed delta time, then
exercises the rubric-critical behaviors directly:

  * scene wiring (column, >=10 ledges, marked goal, player, HUD)
  * tower geometry: >=10 ledges, strictly increasing heights, spiraling around a
    central column
  * an autopilot climbs from the start to the goal, ONE jump per ledge (proves every
    ledge is reachable by a single jump) -> victory with a positive elapsed time
  * the top ledge is hidden from the spawn camera, while the next ledge is visible
  * the chase camera stays behind + above the player and keeps the upcoming ledge in
    frame as the climb gets higher
  * WASD moves relative to the camera direction; gravity pulls the player down; jump arcs
  * falling below the fall threshold ends the run in failure with the highest ledge shown
  * the ledge counter and timer update; the timer is delta-time based
  * R is a pure reset: no duplicate nodes / tasks / HUD after R x5 before & after both ends

Run:  python tests/test_logic.py
Exit code 0 = all passed.
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

from panda3d.core import loadPrcFileData
loadPrcFileData("", "window-type offscreen")
loadPrcFileData("", "audio-library-name null")
loadPrcFileData("", "clock-mode non-real-time")

from panda3d.core import ClockObject, Point3
import main

RESULTS = []
FIXED_DT = 1.0 / 60.0


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    line = ("PASS" if ok else "FAIL") + "  " + label
    if detail:
        line += "   [" + detail + "]"
    print(line)


def count_render_nodes(np):
    return 1 + sum(count_render_nodes(c) for c in np.getChildren())


def set_keys(app, w=False, a=False, s=False, d=False):
    app.keys["w"] = w
    app.keys["a"] = a
    app.keys["s"] = s
    app.keys["d"] = d


def project_ndc(app, world_point):
    """Return (in_frustum, ndc_x, ndc_y) for a world point in the live camera."""
    p3 = app.camera.getRelativePoint(app.render, Point3(*world_point))
    proj = Point3()
    inside = app.camLens.project(p3, proj)
    return inside, proj.x, proj.y


def in_frame(app, world_point):
    inside, x, y = project_ndc(app, world_point)
    return inside and abs(x) <= 1.0 and abs(y) <= 1.0


def autopilot_climb(app, max_frames=6000):
    """Aim horizontal movement at the next ledge center and jump when grounded.

    Returns (won, highest, jumps, frames, laps_seen) where laps_seen is the ordered
    list of distinct highest-ledge values observed.
    """
    set_keys(app)
    seen = [app.highest]
    jumps = 0
    for frame in range(max_frames):
        if app.state != "climbing":
            return app.state == "won", app.highest, jumps, frame, seen
        nl = main.LEDGE_POSITIONS[min(app.highest + 1, main.NUM_LEDGES)]
        dx = nl[0] - app.player.getX()
        dy = nl[1] - app.player.getY()
        # steer: drive the camera heading at the next ledge so W moves that way
        app.cam_h = main.heading_from_vec(dx, dy)
        app.target_h = app.cam_h
        set_keys(app, w=True)
        if app.grounded:
            app._jump()
            jumps += 1
        app.taskMgr.step()
        if app.highest not in seen:
            seen.append(app.highest)
    return app.state == "won", app.highest, jumps, max_frames, seen


def run():
    app = main.TowerClimb()
    clock = ClockObject.getGlobalClock()
    clock.setDt(FIXED_DT)
    # capture the just-reset HUD before any frame steps (the timer starts at 0.0)
    init_ledge_text = app.ledge_text.getText()
    init_timer_text = app.timer_text.getText()
    for _ in range(3):
        app.taskMgr.step()

    nl = main.NUM_LEDGES

    # ----------------------------------------------------------- A. wiring
    check("App built (TowerClimb is a ShowBase)", isinstance(app, main.ShowBase))
    check("Central column node exists", not app.column_np.isEmpty())
    check("Ledge geometry node exists", not app.ledges_np.isEmpty())
    check("Player node exists", not app.player.isEmpty())
    check("LEDGE_POSITIONS has start + >=10 climb ledges + goal",
          len(main.LEDGE_POSITIONS) == nl + 1 and nl >= 10,
          "{} positions, NUM_LEDGES={}".format(len(main.LEDGE_POSITIONS), nl))
    check("HUD ledge/timer/controls/end exist",
          all(hasattr(app, x) for x in
              ("ledge_text", "timer_text", "controls_text", "end_text")))
    check("Ledge HUD starts at 'Ledge: 0 / {}'".format(nl),
          init_ledge_text == "Ledge: 0 / {}".format(nl), init_ledge_text)
    check("Timer HUD starts at 'Time: 0.0'", init_timer_text == "Time: 0.0",
          init_timer_text)

    # ------------------------------------------------- B. tower geometry
    zs = [p[2] for p in main.LEDGE_POSITIONS]
    increasing = all(zs[i + 1] > zs[i] for i in range(len(zs) - 1))
    check("Ledges are at strictly increasing heights", increasing,
          "z range {:.1f}..{:.1f}".format(zs[0], zs[-1]))
    radii = [math.hypot(p[0], p[1]) for p in main.LEDGE_POSITIONS]
    check("Ledges orbit a central column (constant radius)",
          max(radii) - min(radii) < 0.5, "radius {:.2f}..{:.2f}".format(min(radii), max(radii)))
    # spiral: consecutive ledges are offset by a consistent nonzero angle
    angs = [math.degrees(math.atan2(p[1], p[0])) for p in main.LEDGE_POSITIONS]
    steps = []
    for i in range(len(angs) - 1):
        d = (angs[i + 1] - angs[i] + 180.0) % 360.0 - 180.0
        steps.append(d)
    spiral = all(abs(s) > 5.0 for s in steps) and (max(steps) - min(steps) < 1.0)
    check("Ledges spiral around the column (consistent angular step)", spiral,
          "step ~{:.1f} deg".format(sum(steps) / len(steps)))
    tower_height = zs[-1] - zs[0]
    check("Tower is tall (>= 18 units of vertical climb)", tower_height >= 18.0,
          "height {:.1f}".format(tower_height))

    # ------------------------------------------- C. reachability autopilot
    app.reset_climb()
    won, highest, jumps, frames, seen = autopilot_climb(app)
    check("Autopilot climbed the whole tower to victory", won and highest == nl,
          "state={} highest={} jumps={} frames={}".format(app.state, highest, jumps, frames))
    check("Highest ledge advanced 0..{} in order".format(nl),
          seen == list(range(nl + 1)), "seen={}".format(seen))
    check("One jump per ledge (no multi-attempt climbing)", jumps == nl,
          "{} jumps for {} ledges".format(jumps, nl))
    check("Victory shows a positive elapsed time", app.elapsed > 0.0,
          "time={:.2f}".format(app.elapsed))
    etext = app.end_text.getText().lower()
    check("Victory text shows a win message + time + restart",
          (not app.end_text.isHidden()) and "top" in etext and "time" in etext
          and "restart" in etext, repr(app.end_text.getText()))
    check("Ledge HUD reads {} / {} at victory".format(nl, nl),
          app.ledge_text.getText() == "Ledge: {} / {}".format(nl, nl),
          app.ledge_text.getText())

    # ----------------------------------------- D. top hidden / next visible
    app.reset_climb()
    for _ in range(2):
        app.taskMgr.step()
    app.reset_climb()
    check("Top (goal) ledge is HIDDEN from the spawn camera",
          not in_frame(app, main.GOAL_POSITION),
          "ndc {:.1f},{:.1f}".format(*project_ndc(app, main.GOAL_POSITION)[1:]))
    check("The next ledge IS visible from the spawn camera",
          in_frame(app, main.LEDGE_POSITIONS[1]))

    # --------------------------------- E. camera behind/above + look-ahead
    app.reset_climb()
    behind_ok = True
    above_ok = True
    upcoming_ok = True
    # climb partway and sample the camera relationship at several heights
    won, highest, jumps, frames, seen = autopilot_climb(app, max_frames=4000)
    # re-run, stopping at a few checkpoints to inspect the camera
    for stop in (2, 5, 8):
        app.reset_climb()
        for _ in range(6000):
            if app.highest >= stop or app.state != "climbing":
                break
            nlp = main.LEDGE_POSITIONS[min(app.highest + 1, nl)]
            app.cam_h = main.heading_from_vec(nlp[0] - app.player.getX(),
                                              nlp[1] - app.player.getY())
            app.target_h = app.cam_h
            set_keys(app, w=True)
            if app.grounded:
                app._jump()
            app.taskMgr.step()
        set_keys(app)
        for _ in range(4):
            app.taskMgr.step()
        rel = app.camera.getPos(app.render) - app.player.getPos(app.render)
        local = app.player.getQuat(app.render).conjugate().xform(rel)
        if local.y > -1.0:
            behind_ok = False
        if local.z < 0.5:
            above_ok = False
        nxt = main.LEDGE_POSITIONS[min(app.highest + 1, nl)]
        if not in_frame(app, nxt):
            upcoming_ok = False
    check("Camera stays behind the player while climbing", behind_ok)
    check("Camera stays above the player while climbing", above_ok)
    check("Upcoming ledge stays in frame as the climb gets higher", upcoming_ok)

    # ----------------------------------------- F. camera-relative movement
    app.reset_climb()
    # stand on the big start platform with a known camera heading
    for test_h in (0.0, 90.0, 200.0):
        app.reset_climb()
        app.cam_h = test_h
        app.target_h = test_h
        app.player.setPos(main.START_POSITION[0], main.START_POSITION[1],
                          main.START_POSITION[2])
        p0 = app.player.getPos()
        set_keys(app, w=True)
        for _ in range(3):
            app.taskMgr.step()
        set_keys(app)
        disp = app.player.getPos() - p0
        hr = math.radians(test_h)
        fx, fy = -math.sin(hr), math.cos(hr)
        dot = disp.x * fx + disp.y * fy
        horiz = math.hypot(disp.x, disp.y)
        aligned = horiz > 0.05 and dot > 0.95 * horiz
        check("W moves along camera-forward at heading {:.0f}".format(test_h), aligned,
              "dot/horiz={:.3f}".format(dot / horiz if horiz else 0.0))

    # ---------------------------------------------------- G. gravity + jump
    app.reset_climb()
    # place the player in mid-air over empty space and confirm it falls
    app.player.setPos(main.SPIRAL_RADIUS + 30.0, 0.0, 12.0)
    app.vz = 0.0
    app.grounded = False
    set_keys(app)
    z_before = app.player.getZ()
    for _ in range(10):
        app.taskMgr.step()
    check("Gravity pulls the player down when unsupported",
          app.player.getZ() < z_before - 0.2 and app.vz < 0.0,
          "dz={:.2f} vz={:.2f}".format(app.player.getZ() - z_before, app.vz))

    app.reset_climb()
    # a jump from the start arcs up then comes back down
    zs_seen = [app.player.getZ()]
    app._jump()
    rose = False
    fell_back = False
    peak = app.player.getZ()
    set_keys(app)
    for _ in range(120):
        app.taskMgr.step()
        z = app.player.getZ()
        peak = max(peak, z)
        if z > zs_seen[0] + 0.5:
            rose = True
        if rose and z <= zs_seen[0] + 0.05:
            fell_back = True
    check("A jump arcs up then gravity returns the player", rose and fell_back,
          "peak rise {:.2f}".format(peak - zs_seen[0]))

    # --------------------------------------------- H. fall-below-threshold fail
    app.reset_climb()
    # climb a few ledges so 'highest' is a known nonzero value, then fall off
    for _ in range(6000):
        if app.highest >= 4 or app.state != "climbing":
            break
        nlp = main.LEDGE_POSITIONS[min(app.highest + 1, nl)]
        app.cam_h = main.heading_from_vec(nlp[0] - app.player.getX(),
                                          nlp[1] - app.player.getY())
        app.target_h = app.cam_h
        set_keys(app, w=True)
        if app.grounded:
            app._jump()
        app.taskMgr.step()
    reached = app.highest
    set_keys(app)
    # shove the player off into the void (far outside every ledge footprint)
    app.player.setPos(main.SPIRAL_RADIUS + 40.0, 40.0, app.player.getZ())
    app.grounded = False
    app.vz = 0.0
    for _ in range(400):
        app.taskMgr.step()
        if app.state == "lost":
            break
    check("Falling below the threshold ends the run in failure", app.state == "lost",
          "state={} z={:.1f} thresh={:.1f}".format(app.state, app.player.getZ(),
                                                    main.FALL_THRESHOLD))
    ftext = app.end_text.getText().lower()
    check("Failure text shows the highest ledge reached + restart",
          (not app.end_text.isHidden()) and str(reached) in app.end_text.getText()
          and "restart" in ftext, repr(app.end_text.getText()))

    # ------------------------------------------------- I. HUD + dt-based timer
    # ledge counter updates on a new highest
    app.reset_climb()
    start_text = app.ledge_text.getText()
    for _ in range(6000):
        if app.highest >= 1 or app.state != "climbing":
            break
        nlp = main.LEDGE_POSITIONS[1]
        app.cam_h = main.heading_from_vec(nlp[0] - app.player.getX(),
                                          nlp[1] - app.player.getY())
        app.target_h = app.cam_h
        set_keys(app, w=True)
        if app.grounded:
            app._jump()
        app.taskMgr.step()
    check("Ledge HUD updates when a new highest ledge is reached",
          app.ledge_text.getText() != start_text and "1 /" in app.ledge_text.getText(),
          app.ledge_text.getText())

    # dt-based timer: same sim-time at 60 vs 30 fps gives the same elapsed
    def elapsed_after(frame_rate, frames):
        app.reset_climb()
        clock.setDt(1.0 / frame_rate)
        set_keys(app)
        for _ in range(frames):
            app.taskMgr.step()
        return app.elapsed
    e60 = elapsed_after(60, 120)   # 2.0 s
    e30 = elapsed_after(30, 60)    # 2.0 s
    clock.setDt(FIXED_DT)
    check("Timer is delta-time based (elapsed equal at 60 vs 30 fps)",
          abs(e60 - e30) < 0.05, "e60={:.3f} e30={:.3f}".format(e60, e30))
    check("Timer counts up from 0", e60 > 1.5, "elapsed after 2s sim = {:.2f}".format(e60))

    # ------------------------------------------------------- J. reset purity
    set_keys(app)   # release any held keys so resets are not perturbed by drift
    app.reset_climb()
    for _ in range(5):
        app.taskMgr.step()
    nodes_before = count_render_nodes(app.render)
    a2d_before = count_render_nodes(app.aspect2d)
    tasks_before = len(app.taskMgr.getAllTasks())
    for _ in range(5):
        app.reset_climb()
        app.taskMgr.step()
    # climb to victory, then reset 5 more times
    autopilot_climb(app)
    for _ in range(5):
        app.reset_climb()
        app.taskMgr.step()
    # fall to failure, then reset 5 more times
    set_keys(app)
    app.player.setPos(main.SPIRAL_RADIUS + 40.0, 40.0, 5.0)
    app.grounded = False
    for _ in range(400):
        app.taskMgr.step()
        if app.state == "lost":
            break
    for _ in range(5):
        app.reset_climb()
        app.taskMgr.step()
    nodes_after = count_render_nodes(app.render)
    a2d_after = count_render_nodes(app.aspect2d)
    tasks_after = len(app.taskMgr.getAllTasks())
    check("No render-node growth after R x5 (before & after both end states)",
          nodes_after == nodes_before, "{} -> {}".format(nodes_before, nodes_after))
    check("No HUD (aspect2d) growth after resets",
          a2d_after == a2d_before, "{} -> {}".format(a2d_before, a2d_after))
    check("No task growth after resets",
          tasks_after == tasks_before, "{} -> {}".format(tasks_before, tasks_after))
    app.reset_climb()   # a bare reset (no following step) restores the exact start state
    check("Reset restored Ledge 0 / {} and Time: 0.0".format(nl),
          app.ledge_text.getText() == "Ledge: 0 / {}".format(nl)
          and app.timer_text.getText() == "Time: 0.0")
    check("Reset returns the player to the start position",
          (app.player.getPos() - Point3(*main.START_POSITION)).length() < 0.01)

    # ------------------------------------------------------------- summary
    passed = sum(1 for r in RESULTS if r)
    total = len(RESULTS)
    print("\n{} / {} checks passed".format(passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
