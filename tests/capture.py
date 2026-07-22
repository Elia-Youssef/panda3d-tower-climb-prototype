"""Capture a few screenshots of the 3D Tower Climb Prototype for the reference compare.

Drives the real app procedurally (stepping the task manager directly, never from inside
a task) and saves PNGs into tests/:
    start.png    - the bottom start view (top of the tower hidden)
    midclimb.png - the chase camera partway up the tower
    victory.png  - the victory screen
    fail.png     - the fall-failure screen

Run:  python tests/capture.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

from panda3d.core import loadPrcFileData, Filename, ClockObject
loadPrcFileData("", "audio-library-name null")
loadPrcFileData("", "clock-mode non-real-time")

import main


def run():
    app = main.TowerClimb()
    clock = ClockObject.getGlobalClock()
    clock.setDt(1.0 / 60.0)
    shots = []

    def steps(n):
        for _ in range(n):
            app.taskMgr.step()

    def grab(name):
        steps(2)                       # render a couple of fresh frames first
        path = os.path.join(HERE, name)
        app.win.saveScreenshot(Filename.fromOsSpecific(path))
        shots.append(name)

    def climb_to(target):
        for _ in range(8000):
            if app.highest >= target or app.state != "climbing":
                break
            nl = main.LEDGE_POSITIONS[min(app.highest + 1, main.NUM_LEDGES)]
            app.cam_h = main.heading_from_vec(nl[0] - app.player.getX(),
                                              nl[1] - app.player.getY())
            app.target_h = app.cam_h
            app.keys["w"] = True
            if app.grounded:
                app._jump()
            app.taskMgr.step()
        app.keys["w"] = False

    # start view (top hidden)
    app.reset_climb()
    grab("start.png")

    # mid-climb chase camera
    app.reset_climb()
    climb_to(6)
    grab("midclimb.png")

    # victory screen
    climb_to(main.NUM_LEDGES)
    grab("victory.png")

    # fall-failure screen
    app.reset_climb()
    climb_to(4)
    app.keys["w"] = False
    app.player.setPos(main.SPIRAL_RADIUS + 40.0, 40.0, app.player.getZ())
    app.grounded = False
    for _ in range(400):
        app.taskMgr.step()
        if app.state == "lost":
            break
    grab("fail.png")

    print("Saved screenshots:", ", ".join(shots))


if __name__ == "__main__":
    run()
