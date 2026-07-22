"""Static source checks for the programmatic rubric items (no window needed).

Reads project/main.py as text and confirms the structural requirements a grader
inspects by reading the code:

  * only built-in / constructed geometry + solid colors (no external asset loads)
  * the tunable constants (ledge positions, goal, fall threshold, speed/jump/gravity)
    appear before the gameplay class
  * movement and the timer use the global clock's delta time
  * the per-frame update task is added exactly once (no duplicate-task risk)
  * R is bound to a reset, and the window has a clean quit path

Run:  python tests/test_static.py     Exit 0 = all passed.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "..", "project", "main.py")

with open(MAIN, "r", encoding="utf-8") as fh:
    SRC = fh.read()

RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append(bool(ok))
    print(("PASS" if ok else "FAIL") + "  " + label + (("   [" + detail + "]") if detail else ""))


# -- asset-free: no external model/texture/audio/font loads --------------------
banned = [r"loadModel\s*\(", r"loadTexture\s*\(", r"loadSfx\s*\(",
          r"loadMusic\s*\(", r"loadFont\s*\(", r"\.egg", r"\.bam",
          r"\.png", r"\.jpg", r"\.wav", r"\.ogg", r"\.ttf"]
hits = [b for b in banned if re.search(b, SRC)]
check("No external asset loads (models/textures/audio/fonts)", not hits,
      "found: " + ", ".join(hits) if hits else "none")
check("Builds geometry procedurally (Geom present)", "GeomVertexData" in SRC)

# -- no hidden characters / em dashes (house style) ----------------------------
bad_chars = [c for c in ("\u2014", "\u200b", "\u00a0", "\u00ad", "\ufeff", "\u200d") if c in SRC]
check("No em dashes or hidden characters", not bad_chars,
      "found {} banned code points".format(len(bad_chars)))

# -- constants before the gameplay class ---------------------------------------
idx_class = SRC.find("class TowerClimb")
check("Has a TowerClimb class", idx_class > 0)
for name in ("NUM_LEDGES", "SPIRAL_RADIUS", "LEDGE_RISE", "LEDGE_POSITIONS",
             "GOAL_POSITION", "START_POSITION", "FALL_THRESHOLD", "MOVE_SPEED",
             "JUMP_VELOCITY", "GRAVITY", "CAM_BACK", "CAM_HEIGHT"):
    pos = SRC.find(name + " =")
    check("Constant {} defined before the TowerClimb class".format(name),
          0 <= pos < idx_class, "pos {} vs class {}".format(pos, idx_class))

# at least ten climb ledges
m = re.search(r"NUM_LEDGES\s*=\s*(\d+)", SRC)
check("NUM_LEDGES is at least 10", m is not None and int(m.group(1)) >= 10,
      "NUM_LEDGES={}".format(m.group(1) if m else "?"))

# -- delta-time movement, gravity, and timer -----------------------------------
check("Uses the global clock's delta time (getDt)", "getDt()" in SRC)
check("Timer accumulates delta time (self.elapsed += dt)",
      re.search(r"self\.elapsed\s*\+=\s*dt", SRC) is not None)
check("Gravity scales by dt (GRAVITY * dt)",
      re.search(r"GRAVITY\s*\*\s*dt", SRC) is not None)
check("Movement scales by dt (mx * dt / my * dt)",
      re.search(r"m[xy]\s*\*\s*dt", SRC) is not None)

# -- single update task; reset does not re-add it ------------------------------
adds = len(re.findall(r"taskMgr\.add\(", SRC))
check("Exactly one taskMgr.add for the update loop", adds == 1, "{} add(s)".format(adds))
check("taskMgr.add is in __init__, not in reset_climb",
      SRC.find("taskMgr.add(") > SRC.find("def __init__")
      and SRC.find("taskMgr.add(") < SRC.find("def reset_climb"))

# -- input + clean quit --------------------------------------------------------
check("R is bound to the reset", re.search(r'accept\(\s*["\']r["\']\s*,\s*self\.reset_climb', SRC) is not None)
check("Space is bound to a jump", re.search(r'accept\(\s*["\']space["\']\s*,\s*self\._jump', SRC) is not None)
check("Escape has a clean quit path", "self.userExit" in SRC or 'accept("escape"' in SRC)

passed = sum(1 for r in RESULTS if r)
print("\n{} / {} static checks passed".format(passed, len(RESULTS)))
sys.exit(0 if passed == len(RESULTS) else 1)
