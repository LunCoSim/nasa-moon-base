# The panel

The panel sits at the top right of the 3D view. It makes the twin a map of who
goes where and when. It shows facts and moves the camera. It changes no file.

![The panel on the south pole map](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel.jpg)

Pictures: [the list](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel.jpg), [a mission](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_mission.jpg),
[the whole Moon](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_moon.jpg),
[a base scene with its camera buttons](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_base.jpg), [at the wheel in the Drive view](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_drive.jpg),
[the three phases](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_phases.jpg), [colours](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_colours.jpg).

## What it shows

| Part | What it does |
|---|---|
| Views | Whole Moon, South pole, Base 1 to 3, Hardware, Drive. A press opens that scene. A scene that is not built is dimmed, and a press says so. |
| Cameras | One button for each camera of the open scene (in a base scene: Overview, Habitation, Habitats, Crew, From north, the zones, Regions). A press looks through it; "Fly freely" gives the camera back to you. The panel finds the cameras in the scene itself, so a scene with new cameras needs no change here. "Fly freely" puts the camera you fly where the chosen camera stands, so you go on from the view you had. A scene without a camera of its own for the user (the gallery) starts looking through its first camera. |
| Vehicles | One button for each vehicle of the scene that can be driven: all eight in the Drive view, the two excavators in Base 2 and Base 3, none elsewhere. A press puts you at its wheel and the panel says the keys; "Fly freely" lets go and puts the vehicle's brake back on. The scene's builder lists them on `/World/Drivable`. |
| Years | "before" (the years before 2025), 2025 to the last year of the plan, and "no date". Each button shows how many missions it has. The panel opens on the year the plan was announced. |
| Only this year / Up to this year | Lists the missions of the chosen year, or every dated mission so far. |
| Missions | Name, date as the source writes it, status, who (in the colour of the first organisation's group), lander, and where. Where is the site's name, or the region as the source words it. |
| Mission card | Status, date, type, lander, rocket, place, coordinates and how exact they are, phase, crew, payloads, note. Each source has its number in `docs/REFERENCES.md`, its publisher and its title. |
| Phases | Name (from NASA's Moon Base volume of 17 December 2026), years, NASA's one-sentence definition and the goal, crew, launches and landings, what it delivers, NASA's goals of the phase (1-A, 1-B, ...) each with what shows it is met, sources. "Show the base at Phase N" opens `sim/scenes/base_phase<N>.usda`. |
| Colours | The groups of `data/agencies.json`, and the colours of the pins that belong to no country. |

Choosing a mission moves the camera to the pin of its site. If the mission has no
site, the card says "No site published". If the pin is not on this map, the card
says so and the button becomes "Show on the whole Moon".

## Pins follow the year

A pin of a landing site is shown when at least one mission to that site has a
`year` up to the chosen year. A cancelled or failed mission counts. Pins of kind
`base`, `candidate` and `feature` are always shown.

How: the panel sends LunCoSim the command `SetSceneView`, which sets a
`visibility` value on the pin for this session. No `.usda` file is edited, and
nothing is saved. A site's pin is the prim `/World/Pins/<site id, hyphens as
underscores>`; a pin that a scene does not have is left alone.

## Where the facts come from

The panel types no fact. Each time a scene opens, `sim/scripts/panel.rhai` reads
`data/missions.json`, `data/sites.json`, `data/agencies.json` and
`data/phases.json`. Three things a script cannot do are done by
`tools/build/panel.py`, which writes `ui/panel_index.json`:

- the number of each source, in the order of `tools/make_references.py`;
- the name of each piece of hardware, from `data/hardware/*.json`;
- the colours and names of the pins that belong to no country, from
  `PIN_STYLE` in `tools/build/sites.py`.

Run it after the data or the references change, and after
`tools/make_references.py`:

    python3 tools/build/panel.py            # write ui/panel_index.json
    python3 tools/build/panel.py --check    # exit 1 when it is out of date

If a mission names a site, an organisation or a source that is in no file, the
panel says so in a line at the top. It does not guess.

## Add the panel to a scene

The panel shows only in a scene that has its program. A scene without it shows
the panel as the last scene left it, and its buttons do nothing. So every scene
of the twin needs this one call in its builder:

```python
from build import panel

body += panel.program("sim/scenes/<name>.usda")     # inside the scene's root prim
```

`program()` returns the USD text of one prim, `Panel`, that runs
`sim/scripts/panel.rhai`. The path is the scene's own path in the twin. For
`sim/scenes/south_pole.usda` and `sim/scenes/moon.usda` the camera settings are
already known to `program()`. For another scene with pins, pass them:

| Argument | Meaning | Default |
|---|---|---|
| `pin_distance_m` | how far from a pin the camera stops | 12 000 |
| `pin_pitch_deg` | how steeply it looks down | -35 |
| `globe_radius_m` | the scene is a globe of this radius whose top touches the origin; the camera looks straight down on a pin | not a globe |

These are numbers because LunCoSim passes only numbers to a program.

For the pins to follow the year, a scene keeps each pin at
`/World/Pins/<panel.pin_name(site id)>`.

A new view needs one more line in `VIEWS` at the top of `sim/scripts/panel.rhai`.

## Files

| File | What it is |
|---|---|
| `ui/runtime_surfaces.json` | Declares the panel to LunCoSim; `twin.toml` names it under `[documents]` |
| `ui/panel.html`, `ui/panel_*.html`, `ui/panel.css` | The layout, in the application's theme |
| `sim/scripts/panel.rhai` | Reads the data, fills the panel, answers the buttons |
| `tools/build/panel.py` | Writes the index and the panel's own scenes; offers `program()` |
| `ui/panel_index.json` | Generated. Do not edit |
| `sim/scenes/panel_dev.usda` | A plain ground with seven pins, for working on the panel |
| `sim/scenes/tests/panel_years.usda`, `panel_unknown_site.usda` | The tests |

## For scripts and tests

A button sends the event `runtime.ui.action` with an action and a key:

| Action | Key |
|---|---|
| `plan.year` | a year; 2024 for "before", 0 for "no date" |
| `plan.mode` | `year` or `upto` |
| `plan.mission` | a mission id |
| `plan.tab` | `missions`, `phases` or `legend` |
| `plan.phase` | 1, 2 or 3 |
| `plan.view` | a scene path |
| `plan.back`, `plan.goto`, `plan.base` | none |

After each one the panel sends the event `plan.state`: the scene, year, mode,
chosen mission, the ids listed, the pins shown, hidden and absent, the problems
and the message on screen. The tests read it.

## Tests

    luncosim test --scene sim/scenes/tests/panel_years.usda --verdict-channel PLAN_PANEL_YEARS
    luncosim test --scene sim/scenes/tests/panel_unknown_site.usda --verdict-channel PLAN_PANEL_SITE

- `panel_years` reads the data itself and compares: the start year, the list of
  one year, the pins hidden and shown, "up to this year", and a pin that comes
  back. Its negative case: a mission that is not in the data is refused, with a
  message, and the list stays.
- `panel_unknown_site` runs the panel on `sim/scenes/tests/panel_bad_missions.json`,
  the real missions plus one whose site is in no file. The panel must report it,
  list the mission, make up no pin, and say there is no pin when it is chosen.

## Limits

- LunCoSim draws the panel only in a real window. An offscreen or headless run
  fills the panel's values, which the tests read, but draws nothing.
- A script may hold 64 KiB of text in one value. `data/missions.json` is the
  largest file the panel reads. `tools/build/panel.py` warns when a file comes
  near the limit.
- A list holds up to 128 rows.
- What is chosen (year, mode, mission, phase) is kept when the view changes, and
  is forgotten when the twin closes.
- The camera distances for the two maps are in `tools/build/panel.py`
  (`SOUTH_POLE_VIEW`, `MOON_VIEW`). They are a choice of view, not facts.

## Assumed

- A mission takes the colour of the first organisation it names.
- A cancelled or failed mission still lights the pin of its site.
- The start year is the year of `plan.announced` in `data/phases.json`.
- Years before 2025 share one button. This is a matter of room, set by
  `FIRST_YEAR` in the script.
