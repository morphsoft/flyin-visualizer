# Fly-in visualizer

Watch a finished [Fly-in](https://42.fr) simulation as a drone flight over a
night city. Give it the map file and your program's whole output. It reads
both by itself, checks every move against the rules, and shows what happened:
deliveries, broken rules, and explosions.

It works with any Fly-in project and needs nothing from your code.

## Install

In your project's main folder, with Python 3.10 or newer:

```
git clone https://github.com/morphsoft/flyin-visualizer.git visual_engine
pip install panda3d
```

The folder must be called `visual_engine`. Copying it by hand works too.

## Use it from your code

```python
from visual_engine.flyonvisuals import FlyInVisualizer

FlyInVisualizer("maps/hard/02_capacity_hell.txt", output).run()
```

`output` is everything your simulation printed, as one string or as a list of
lines. `run()` returns when the window is closed, so your program goes on.

| Option | Meaning |
|---|---|
| `quality="auto"` | `"high"`, `"low"` (no glow, smaller city), or `"auto"`, which starts high and switches to low if the computer is slow |
| `muted=True` | Start without sound |
| `reduced_effects=True` | No screen shake and no flashes |

If the map is missing or broken you get a `MapError` with the line number. If
no 3D window can open you get a `GraphicsError`. Both are `VisualizerError`s.

Without opening a window, `FlyInVisualizer(...).verdict` tells how the flight
went: `.delivered`, `.lost`, `.turns`, `.warnings` and `.problems`.

## Use it from the command line

Save your program's output to a file, then:

```
python -m visual_engine MAP_FILE OUTPUT_FILE [--quality auto|high|low] [--muted] [--reduced-effects]
```

Try it with the demos, from the folder that contains `visual_engine`:

```
python -m visual_engine visual_engine/demos/maps/02_capacity_hell.txt visual_engine/demos/outputs/02_capacity_hell__success.txt
```

The part of an output's name before `__` is the map it belongs to. The files
ending in `__success` are clean flights. The others break a rule on purpose,
to show what happens; `pdf_example__crowded_zone` loses one drone out of five.

## Controls

| Input | Action |
|---|---|
| V | Switch between 2D and 3D |
| C | Ride the selected drone, or the first; again for the next, then back to 3D |
| W A S D | Move over the map |
| Drag, wheel | Turn the camera (3D only), zoom |
| Up, Down | Faster, slower (x0.25 to x4) |
| Left, Right | Go back and forth in time |
| Space | Pause, play, or replay at the end |
| R, M, Esc | Replay, mute, close |

Click a drone, or its line in the list, to see its whole route. Click empty
space to let go. Click or drag the timeline to jump in time; red marks are
explosions and yellow marks are warnings.

## What counts as a failure

A drone **explodes** when it:

- has not reached the end zone when the output finishes
- enters a blocked zone
- moves to a zone or connection that does not touch where it is, or that does
  not exist
- enters a zone that is already full, or takes a connection that is already
  full (only the extra drones crash)
- turns around in the middle of a connection

These only give a **warning**, and the final banner turns yellow:

- entering a restricted zone in one turn instead of two
- staying on a connection for longer than one turn
- stopping halfway toward a zone that is not restricted
- "moving" to the zone the drone is already in
- moves of drones that do not exist, that already arrived or exploded, or
  that already moved this turn (the move is ignored)

Each problem is explained on screen when it happens.

## How the output is read

- One line is one turn. An empty line between moves is a turn where nobody
  moves.
- A connection is written as its two zones, in either order: `D1-hub-roof1`.
- Colors are ignored, and so are lines without any move, such as
  `Total turns: 8`.

## Speed

The Impossible Dream (25 drones) at 1280x720 on an RTX 3060, without vertical
sync:

| Quality | 3D | 2D | Riding a drone |
|---|---|---|---|
| High | 239 fps | 194 fps | 315 fps |
| Low | 305 fps | 239 fps | 390 fps |

## Working on it

```
pip install -r visual_engine/requirements-dev.txt
python -m pytest visual_engine/tests
python -m flake8 visual_engine
python -m mypy --strict visual_engine
```

Only the `scene` folder uses Panda3D. Reading, judging and timing a flight are
plain Python. The demo flights are stored moves; there is no solver in here.
