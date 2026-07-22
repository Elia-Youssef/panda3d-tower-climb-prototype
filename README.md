# 3D Tower Climb Prototype

[![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Panda3D 1.10.16](https://img.shields.io/badge/Panda3D-1.10.16-E34F26)](https://www.panda3d.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> Runtime source lives in `project/`. Commands that use `main.py` or `requirements.txt`
> should be run from that directory unless the command explicitly starts at the repository root.

![The player climbing the tower's staggered ledges](project/docs/images/mid-climb.png)

A self-contained 3D tower-climbing prototype built in Panda3D with Python. A box/capsule
player climbs a single fixed vertical tower of spiraling ledges around a central column,
jumping ledge to ledge up to a marked goal platform at the top, under a third-person
camera that follows behind and above and pitches up as the climb gets higher.

Every visual is built from Panda3D's directly constructed `Geom` boxes with solid vertex
colors. No external models, textures, audio, or fonts are loaded.

## Run

```
pip install -r requirements.txt
python main.py
```

Tested with **Panda3D 1.10.16** on **Python 3.x** (Windows). No other setup, no asset
files: the tower, ledges, goal platform, and player are all generated in code.

## Controls

| Input       | Action                                |
|-------------|---------------------------------------|
| W / S       | Move forward / back along the view    |
| A / D       | Turn the view (and player) left / right |
| Space       | Jump                                  |
| R           | Restart the climb (any time)          |
| Escape      | Quit                                  |

## The climb

- A larger gold start platform at the bottom, then 12 numbered ledges spiraling up
  around a central column, each reachable by a single jump from the one below. The 12th
  and final ledge is the marked goal: a larger red platform with a bright marker pole at
  the very top. (The start platform is not numbered, so progress reads "Ledge X / 12".)
- Reaching the goal platform ends the run in victory, showing a win message, the elapsed
  time, and a restart prompt.
- Falling below the fall-threshold height ends the run immediately in failure, showing
  the highest ledge reached and a restart prompt.
- The current ledge "X / 12" and an elapsed timer (counting up from 0) are shown on
  screen at all times during play.
- R resets the player to the bottom start position, the ledge counter to 0, and the
  timer to 0 at any time, including after victory or failure.

## How it is organized

`main.py` is a single file. All tunable values (every ledge position, the goal position,
the fall threshold, the central column size, move speed, jump height, gravity, and the
camera offsets) are named constants in one block near the top, before the geometry
helpers and the `TowerClimb(ShowBase)` class, so they can be changed without touching the
gameplay logic.

- **Tower**: `LEDGE_POSITIONS` is generated from the spiral tunables (radius, angle step,
  rise) as a list of `(x, y, top_z)` ledge tops; the start (index 0) and goal
  (index `NUM_LEDGES`) pads are larger.
- **Movement**: delta-time physics (`globalClock.getDt()`); tank-style controls relative to
  the view - A/D turn the view heading at a fixed rate, W/S drive forward/back along the
  current facing - gravity integrates the vertical velocity, and Space launches a jump when
  grounded. Landing is a swept check against the known ledge tops, so the player never
  tunnels through a ledge.
- **Camera**: a behind-and-above follow camera whose heading is the player-controlled view
  yaw (turned with A/D) and whose look target leans toward the next ledge, so its pitch
  rises as the player climbs and the upcoming ledge stays in view.
- **HUD**: `OnscreenText` on `aspect2d`, so the ledge counter, timer, control hints, and
  end-state message stay fixed in screen space regardless of camera movement.

```
main.py            ShowBase app: constants block, procedural geometry, gameplay
Config.prc         multisampling, frame-rate meter, null audio
requirements.txt   panda3d==1.10.16
```

## Verification

Run the source, climbing-logic, and offscreen launch checks from the repository root:

```bash
python -B tests/test_static.py
python -B tests/test_logic.py
python -B tests/smoke_launch.py
```

## Assets and provenance

The tower, ledges, goal, player, lighting, and HUD are generated in code. No
third-party runtime assets are bundled.

## License

The original source code and documentation are available under the [MIT License](LICENSE).
Third-party assets, where present, retain the terms recorded in the asset notice.
