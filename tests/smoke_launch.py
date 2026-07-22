"""Smoke launch - confirms the app builds and steps frames without a traceback.

Offscreen window, so it neither blocks nor needs a display. Run:
    python tests/smoke_launch.py
Exit 0 = launched and stepped cleanly.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(HERE, "..", "project")
sys.path.insert(0, PROJECT)

from panda3d.core import loadPrcFileData
loadPrcFileData("", "window-type offscreen")
loadPrcFileData("", "audio-library-name null")

import main


def run():
    try:
        app = main.TowerClimb()
        for _ in range(30):
            app.taskMgr.step()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print("\nSMOKE LAUNCH FAILED:", exc)
        return 1
    print("SMOKE LAUNCH OK - app built and stepped 30 frames, no traceback")
    print("  ledges:", len(main.LEDGE_POSITIONS), " goal:", main.GOAL_POSITION)
    print("  player pos:", app.player.getPos())
    print("  state:", app.state, " ledge_text:", app.ledge_text.getText())
    return 0


if __name__ == "__main__":
    sys.exit(run())
