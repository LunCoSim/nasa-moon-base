# Moon Base Plan

A [LunCoSim](https://github.com/LunCoSim/lunco-sim) twin of NASA's Moon Base
plan, announced on 24 March 2026 and set out in full in NASA's Moon Base volume
of 17 December 2026: the lunar south pole from real elevation data, every
landing site pinned with who goes there and when, the base as it grows through
the plan's three phases, and a model of each piece of hardware. Every fact names
its source, and those from the volume their page.

![The south pole with the sites pinned and the panel listing the missions up to 2028](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel.jpg)

## The first minutes

Once the twin is open ([Open it](#open-it) below says how):

1. It opens on the south pole. In the panel press a year, then a
   mission: the camera flies to its pin and the panel shows who goes there,
   with what, and the sources.
2. Press **Base 1**, **Base 2**, **Base 3** at the top of the panel: the same
   place at the end of each phase. The second row of buttons are the cameras
   of the scene; **Habitats**, **Crew** and **From north** stand among the
   hardware. **Fly freely** gives the camera back: hold the right mouse
   button to look, W, A, S, D to move, Shift to go faster.
3. Press **Hardware** for every model side by side at true scale.
4. Press **Drive**, then the name of a vehicle: W and S drive forward and
   back, A and D turn, Space brakes. G, or **Fly freely**, lets go of it.

| The Drive view | At the wheel of the Pegasus terrain vehicle |
|---|---|
| ![The eight vehicles in the Drive view](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/drive_yard.jpg) | ![The panel with a button for each vehicle, and the view from behind the one that is driven](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_drive.jpg) |

Known limits, said plainly: in the Drive view the parked vehicles other than
the small excavator drift, up to 60 cm a minute, because LunCoSim's parking
brake does not hold a tall vehicle; for the same reason the rovers of the base
scenes are bodies that do not drive (the two excavators of Base 2 and Base 3
do, from the same row of buttons). All vehicles
steer like a tank. Level ground at the pole looks speckled: LunCoSim adds
that ground detail itself.

**If a scene button stops working.** LunCoSim keeps the scenes you had open
in `.lunco/workspace.json` in the twin's folder. With the version tested, the
second session in a window writes each opened scene into that file twice, and
from the third session on a button for such a scene fails: LunCoSim says "The
simulation stopped ... could not be prepared" and stays in the scene it was
in. Close LunCoSim, delete the file and start again:

```sh
rm nasa-moon-base/.lunco/workspace.json
```

The file holds LunCoSim's saved window layout and open scenes, nothing of the
twin. Measured in a window, over the API: started without the file, 18 of 18
scene switches worked in six sessions. Keeping the file, the first two
sessions worked, and in the seven after them 17 of 23 switches failed, the
Hardware view 12 of 12. Without a window it never happened. The sessions were
ended with `kill`; closing the window was not tried.

## The facts

The facts were read on 25 December 2026. Three of them shape everything else:

- **No lunar landing happened in 2026.** The first three Moon Base missions
  slipped to 2027.
- **NASA has not chosen a site for the base** and publishes no coordinates. The
  twin draws the base on the Shackleton Connecting Ridge, the one place NASA has
  named for a Moon Base landing, at a candidate site of a 2026 paper. That is
  the study's choice, and it is marked so. NASA's own layouts are "purely
  notional": a central habitation region with remote exploration regions
  kilometres away, which is the pattern the twin follows.
- **Most later missions have no published site.** They are listed, not pinned.

What is fact, what the study assumed and where sources disagree:
[docs/MODEL.md](docs/MODEL.md). Sources: [docs/REFERENCES.md](docs/REFERENCES.md).

## What is in it

| Scene | What it shows |
|---|---|
| `sim/scenes/south_pole.usda` (opens first) | 400 km of the south pole from NASA's LOLA elevation data, with a pin on every site near the pole: the base, the nine candidate regions for crews, landings done and planned, and the craters and mountains they are named after |
| `sim/scenes/moon.usda` | The whole Moon with all 37 sites |
| `sim/scenes/base_phase1.usda`, `base_phase2.usda`, `base_phase3.usda` | The base on the Connecting Ridge at the end of each phase: 13, 33 and 47 items on the real ground, in a central region, a cargo field and up to four remote regions |
| `sim/scenes/hardware.usda` | All 30 pieces of hardware at true scale on a floor with a line every 10 m, an astronaut next to each |
| `sim/scenes/drive.usda` | The eight wheeled vehicles on the ground of the ridge, each one drivable |
| `sim/scenes/landers_lineup.usda` | The eleven landers in a row |

Every model is a body with a mass and collision shapes, standing on the ground
under the Moon's gravity: start a base scene and the 13 to 47 items settle on
the terrain where the plan puts them. The eight wheeled vehicles drive, on
LunCoSim's own wheels, springs and motors. What each mass rests on, and what
is not modelled: [docs/PHYSICS.md](docs/PHYSICS.md).

The panel on the right is in every scene. Choose a year from 2025 to 2036 to
list that year's missions and show their pins; choose a mission for its facts
and sources and to fly to its pin; choose a phase for what it delivers; and
move between the scenes, and between the cameras of a scene, with the buttons
at the top.

### The base, phase by phase

| Phase 1, to 2029 | Phase 2, to 2032 | Phase 3, to 2036 |
|---|---|---|
| ![Phase 1](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase1_habitation.jpg) | ![Phase 2](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase2_habitation.jpg) | ![Phase 3](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_habitation.jpg) |
| A cargo lander, rovers, drones, two terrain vehicles and the first crew | Pressurised rover, supply pallets, solar towers, a reactor, a radio tower, landing pads, excavators; two remote regions with their own power | Habitats, pressurised supply containers, a second reactor, four people all year; heavy cargo landers parked beyond 2 km; four remote regions |

| The whole base in Phase 3, from 14.5 km up | The cargo field | A remote region |
|---|---|---|
| ![The central region and the four remote regions](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_regions.jpg) | ![Two heavy cargo landers 2.9 km from the base](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_cargo_field.jpg) | ![A cargo lander, a terrain vehicle and a solar tower on the ridge top](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase2_ridge_top.jpg) |

| The habitats and the pressurised rover | The crew at the terrain vehicles | From the north |
|---|---|---|
| ![Two habitats, supply containers and the pressurised rover in Phase 3](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_habitats.jpg) | ![Two astronauts, the terrain vehicles and the first lander](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_crew.jpg) | ![The habitats with the radio tower and the solar towers behind](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/base_phase3_from_north.jpg) |

The layout is the study's: NASA has published what each phase brings, the
distances to keep and notional layouts, not a site plan. The twin keeps NASA's
distances (the reactor 1 km from people, landings more than 1 km and parked
cargo landers more than 2 km from the base, remote regions 2 km and more away).
The rules and their sources are in [docs/BASE.md](docs/BASE.md).

### The hardware

![All hardware at true scale](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/hardware-rovers.jpg)

![The landers at true scale, from Starship to the small cargo landers](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/landers_lineup.jpg)

Sizes come from published figures; what no source gives is marked as assumed,
piece by piece, in the hardware table of [docs/PLAN.md](docs/PLAN.md).

### The maps

| The south pole | The whole Moon |
|---|---|
| ![South pole](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole.jpg) | ![Whole Moon](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_moon.jpg) |

## The plan

<!-- plan:start -->
| | Phase 1: Access and Awareness | Phase 2: Enabling Infrastructure | Phase 3: Living and Working |
|---|---|---|---|
| Years | 2026 to 2029 | 2029 to 2032 | 2032 to 2036 |
| Launches / landings | 25 / 21 | 27 / 24 | 29 / 28 |
| To the surface | about 4 t | about 60 t | about 150 t |
| Crew | First crewed Moon Base mission: Artemis IV in 2028, two people on the surface for about a week. | Crewed missions twice a year; two people for weeks. | Two people for 28 days, then four for 28 days, then four all year round. |
| Goal | Land often and learn: robotic landers of several companies, rovers and drones scout the pole, and the first crews land at the end. | First infrastructure: power, communications and a rover to live in, at more than one site; crews come twice a year and stay for weeks. | People live there: habitats, nuclear power and use of local resources, growing to four people all year round. |

### Who goes where

Status on 25 December 2026. "No site published" is the truth for most missions after 2028;
the full tables with crews, payloads and sources are in [docs/PLAN.md](docs/PLAN.md).

| Year | Mission | Who | Where | Status |
|---|---|---|---|---|
| 2023 | Chandrayaan-3 | ISRO | Chandrayaan-3 landing (Statio Shiv Shakti) | landed |
| 2024 | SLIM | JAXA | SLIM landing | landed |
| 2024 | Chang'e-6 | China National Space Administration | Chang'e-6 landing | landed |
| 2025 | Blue Ghost Mission 1 | Firefly Aerospace, NASA | Mare Crisium, Blue Ghost Mission 1 | landed |
| 2025 | IM-2 Athena | Intuitive Machines, NASA | IM-2 Athena landing | failed |
| 2025 | Hakuto-R Mission 2 Resilience | ispace | Mare Frigoris, Resilience impact | failed |
| 2026 | Artemis II | NASA, Canadian Space Agency | Round the Moon without landing | flown |
| 2026 | CP-12, APEX 1.0 | Draper, ispace, NASA | Schrödinger basin | cancelled |
| 2027 | Moon Base I: Blue Moon Mark 1 Endurance | Blue Origin, NASA | Shackleton Connecting Ridge | planned |
| 2027 | Moon Base II: Griffin Mission One | Voyager Technologies (Astrobotic), NASA | Mons Mouton | planned |
| 2027 | Moon Base III: IM-3 Trinity | Intuitive Machines, NASA | Reiner Gamma | planned |
| 2027 | Blue Ghost Mission 2 | Firefly Aerospace, NASA, European Space Agency, Mohammed Bin Rashid Space Centre | Nassau crater (far side) | planned |
| 2027 | Artemis III | NASA, European Space Agency, SpaceX, Blue Origin | Earth orbit, about 430 km; does not go to the Moon | planned |
| 2027 | Chang'e-7 | China National Space Administration | Chang'e-7 provisional site | planned |
| 2027 | Blue Moon Pathfinder Mission 2 with VIPER | Blue Origin, NASA | Lunar south pole; no site published | planned |
| 2027 | IM-4 | Intuitive Machines, NASA, European Space Agency, JAXA | Mons Mouton | planned |
| 2027 | Starship HLS landing without crew | SpaceX, NASA | No site published | planned |
| 2027 | Blue Moon Mark 2 landing without crew | Blue Origin, NASA | No site published | planned |
| 2027 | AYAP-1 | Turkish Space Agency | No site published | planned |
| 2027 | ZeusX with the LIBER rover | Qosmosys | No site published | planned |
| 2028 | Artemis IV | NASA | Lunar south pole; site not chosen (the nine candidate regions are the nearest thing to a list) | planned |
| 2028 | Delivery of the two Lunar Terrain Vehicles | Blue Origin, Astrolab, Lunar Outpost, NASA | Lunar south pole; no site published | planned |
| 2028 | MoonFall | NASA Jet Propulsion Laboratory, Firefly Aerospace, NASA | Lunar south pole; no site published | planned |
| 2028 | Chandrayaan-4 | ISRO | Chandrayaan-4 site MM4 | planned |
| 2028 | LUPEX / Chandrayaan-5 | JAXA, ISRO | Connecting Ridge, LUPEX tentative site | planned |
| 2028 | Blue Ghost Mission 3 | Firefly Aerospace, NASA | Mons Gruithuisen Gamma | planned |
| 2028 | Artemis V | NASA | Lunar south pole; site not chosen | planned |
| 2028 | Peregrine-2 | Voyager Technologies (Astrobotic), NASA | Mons Gruithuisen Gamma | planned |
| 2028 | Peregrine-3 | Voyager Technologies (Astrobotic), NASA | Mons Gruithuisen Gamma | planned |
| 2028 | IM-6 | Intuitive Machines, NASA | No site published | planned |
| 2028 | Blue Ghost science lander of 2028 | Firefly Aerospace, NASA | Near side, in a place like Mission 1's; no site published | planned |
| 2028 | PROMISE rover | Blue Origin, NASA Jet Propulsion Laboratory, NASA | Lunar south pole, into permanently shadowed ground; no site published | planned |
| 2028 | Luna-26 | Roscosmos | Lunar orbit | planned |
| 2028 | ispace Mission 3 | ispace | No site published | planned |
| 2028 | Rashid 3 | Mohammed Bin Rashid Space Centre | Lunar south pole region; lander not named | planned |
| 2028 | AYAP-2 | Turkish Space Agency | No site published | proposed |
| 2029 | Artemis VI and later | NASA | Lunar south pole; no mission has a date, crew or site | proposed |
| 2029 | Blue Ghost Mission 4 with IPEx | Firefly Aerospace, NASA | Haworth rim, IPEx site | planned |
| 2029 | LID-1 night-survival demonstration | Voyager Technologies (Astrobotic), Northrop Grumman, NASA | Lunar south pole; no site published | planned |
| 2029 | Chang'e-8 | China National Space Administration, SUPARCO | Mons Mouton | planned |
| 2029 | Luna-27A | Roscosmos | South polar region; no site published | planned |
| 2029 | ispace Mission 4 | ispace, European Space Agency | Lunar polar region; no site published | planned |
| 2030 | IM-5 | Intuitive Machines, NASA, Australian Space Agency | Mons Malapert | planned |
| 2030 | Lunar Reactor-1 | NASA, US Department of Energy | Lunar south pole; no site published | planned |
| 2030 | China's first crewed landing | China Manned Space Agency | Rimae Bode | planned |
| 2030 | Argonaut 1 | European Space Agency | South polar region; no site published | planned |
| 2030 | Luna-27B | Roscosmos | North polar region; no site published | planned |
| 2031 | Pressurised rover | JAXA, Toyota, NASA | Lunar south pole; no site published | planned |
| 2031 | International Lunar Research Station, basic station | China National Space Administration, Roscosmos | Lunar south pole; no site published | planned |
| 2032 | Korean lunar lander | Korea AeroSpace Administration | Site not chosen: 29 candidates, among them Lacus Mortis and Clavius | planned |
| 2033 | Multi-Purpose Habitation module | Italian Space Agency, NASA | Lunar south pole; no site published | planned |
| 2033 | Lunar Utility Vehicle | Canadian Space Agency, NASA | Lunar south pole; no site published | planned |
| 2033 | Russian lunar power station | Roscosmos | No site published | planned |
| 2034 | Luna-28 | Roscosmos | No site published | proposed |
<!-- plan:end -->

## Open it

1. Install LunCoSim: the nightly build from
   <https://github.com/LunCoSim/lunco-sim-updates#readme>.
2. Get this twin:

   ```sh
   git clone https://github.com/LunCoSim/nasa-moon-base.git
   ```

3. In LunCoSim choose **File > Open Folder/Twin…** and pick the `nasa-moon-base`
   folder, the one with `twin.toml` in it. Or from a terminal:

   ```sh
   luncosim --scene nasa-moon-base/sim/scenes/south_pole.usda
   ```

The first time, the scenes need two elevation maps from NASA's Planetary Data
System (231 MB). Fetch them once, before opening the twin:

```sh
LUNCOSIM=/path/to/luncosim nasa-moon-base/tools/get_terrain.sh
```

It takes about a minute. Without it LunCoSim does not fetch them by itself: the
scene stays on "Scene loading" and the status line says "Scene data required".
The same can be done by hand in **Settings > Data & libraries**: download the
two entries named "NASA LOLA south pole elevation".

![The twin as it opens: the south pole, the pins with their names, and the panel on 2026](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole_window.jpg)

Tested with `luncosim 0.6.0-dev (a1b0458b)` on Linux, from a fresh clone:
`tools/get_terrain.sh` prepares the terrain in under a minute, `tools/test.sh`
passes, the default scene opens with its pins, names and panel, and the base
scenes open from the panel's buttons. That was version 0.2.3. Version 0.4.0
was tested in the working copy: `tools/test.sh` passes, and in a window every
scene was opened from the panel's buttons, a camera button and a vehicle
button were pressed, and a vehicle was driven. The buttons and the "forward"
control were sent through LunCoSim's API; nobody pressed a key or the mouse.
The south pole appears about a second after the twin opens.

## Change it

All facts are in `data/*.json`; the scenes, the panel and the pages in `docs/`
are made from them.

```sh
LUNCOSIM=/path/to/luncosim tools/get_terrain.sh  # once: fetch and prepare the terrain
LUNCOSIM=/path/to/luncosim tools/build.sh    # regenerate pages, panel index and every scene
LUNCOSIM=/path/to/luncosim tools/test.sh     # data checks, validation and the verification cases
```

- `data/` — sites, missions, phases, hardware, the base layout, and the sources
  of each ([data/README.md](data/README.md)).
- `tools/build/` — the builders. `.usda` files are never edited as text: a
  builder writes them and LunCoSim saves them.
- `requirements/moon_base.sysml` — what the twin shall show, and the test for
  each point.
- [AGENTS.md](AGENTS.md) — who owns what, for people and agents changing the twin.
- [docs/TERRAIN.md](docs/TERRAIN.md), [docs/BASE.md](docs/BASE.md),
  [docs/PANEL.md](docs/PANEL.md), [docs/PHYSICS.md](docs/PHYSICS.md) — how the
  maps, the base, the panel and the bodies are made.

## Licence

Apache-2.0; see [LICENSE](LICENSE) and [NOTICE](NOTICE). Elevation data: NASA
LOLA, public domain, downloaded and not stored here. This is an independent
study and is not affiliated with or endorsed by NASA.
