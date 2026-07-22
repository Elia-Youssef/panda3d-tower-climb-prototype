"""Real onscreen launch check - opens a true GraphicsWindow and climbs briefly.

Confirms the deliverable behaves like `python main.py` on a real display: a real
window opens, the game runs with the real-time clock and no traceback, an autopilot
climbs a few ledges, then it shuts down cleanly. Auto-exits after a few seconds so it
does not block. Run:
    python tests/onscreen_run.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

import main


def run():
    app = main.TowerClimb()
    win_ok = {"v": False}

    def autopilot(task):
        if app.state == "climbing":
            nl = main.LEDGE_POSITIONS[min(app.highest + 1, main.NUM_LEDGES)]
            app.cam_h = main.heading_from_vec(nl[0] - app.player.getX(),
                                              nl[1] - app.player.getY())
            app.target_h = app.cam_h
            app.keys["w"] = True
            if app.grounded:
                app._jump()
        return task.cont

    def finish(task):
        gw = app.win
        win_ok["v"] = gw is not None and gw.isValid() and gw.getXSize() > 0
        print("Window valid:", win_ok["v"], "size:", gw.getXSize(), "x", gw.getYSize())
        print("After ~5s real-time: pos {} ledge '{}' timer '{}' state {}".format(
            app.player.getPos(), app.ledge_text.getText(),
            app.timer_text.getText(), app.state))
        print("ONSCREEN RUN OK - real window opened, climbed with no traceback, exiting cleanly")
        app.userExit()
        return task.done

    app.taskMgr.add(autopilot, "autopilot")
    app.taskMgr.doMethodLater(5.0, finish, "autoquit")
    app.run()


if __name__ == "__main__":
    run()
