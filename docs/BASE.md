# The base at each phase

Three scenes show how the base grows on the Shackleton Connecting Ridge:
`sim/scenes/base_phase1.usda` (2026 to 2029), `base_phase2.usda` (2029 to 2032)
and `base_phase3.usda` (2032 to 2036). Each later scene holds what the earlier
one had, so going 1, 2, 3 the same place fills up.

**NASA has published what each phase brings, the distances to keep and notional
layouts, not a site plan, and has chosen no site for the base.** Every position
in these scenes is the study's choice. What is sourced are the rules the choice
follows, the pattern of a central region with remote regions round it, and
which hardware belongs to which phase. This page says which is which.

The pattern and the distances come from NASA's Moon Base volume of 17 December
2026 (`nasa-vol02-moon-base`): the placement figure on page 12 and the notional
layouts of the three phases on pages 17 to 19, which NASA calls "purely
notional" and draws on a "representational site".

| Part | Where |
|---|---|
| What stands where, in which phase, from which mission, and why | `data/base.json` |
| Sources of the rules | `data/references/base.json`, numbered in [REFERENCES.md](REFERENCES.md) |
| The scenes | `tools/build/base.py`, run by `tools/build.sh base` |
| The check of the layout against the terrain and the plan | `tools/check_base.py` |
| The tests of the scenes | `sim/scripts/tests/base_items.rhai`, `sim/scenes/tests/base_*.usda` |

## The place

The pin is site `shackleton-connecting-ridge` of `data/sites.json`: candidate
site CR05 of a 2026 paper (`jgr-connecting-ridge`). NASA says its first Moon
Base lander goes to the Connecting Ridge and gives no coordinates. A 2026 study
of reactor shielding also names the Connecting Ridge as one proposed place for
the reactor (`nets-fsp-terrain-2026`).

The ground is NASA's LOLA elevation map at one height every 20 m, 24 km across
(`Assets.toml`, `ridge_dem`; see `tools/build/sites.py`). Around the pin it is a
bench of gentle ground on the west flank of the ridge, at about 1,556 m. The
ridge climbs to the east and south-east; the ground falls away to the west and
north.

Places in `data/base.json` are metres east and north of the pin. Headings are
degrees clockwise from north.

## The zones

The central region has five zones within 1.7 km of the pin:

| Zone | Where, from the pin | Height | What stands there |
|---|---|---|---|
| Habitation | At the pin, 150 m round it | 1,553 to 1,561 m | The first lander, the terrain vehicles, later the pressurised rover, the radio tower, the habitats and the people |
| Scouting | 330 m west | 1,529 to 1,545 m | VIPER, PROMISE and the four MoonFall drones |
| Power | 600 m south | 1,582 to 1,594 m | Three solar towers and two radioisotope stations |
| Landing zone | 1.2 to 1.7 km north | 1,487 to 1,498 m | A crew lander of each provider; from Phase 2 two pads with berms and the two excavators that build them |
| Reactor | 1.3 km south-east | 1,621 to 1,622 m | Lunar Reactor-1; a second unit in Phase 3 |

Farther out, as NASA's figure and layouts ask:

| Zone | Where, from the pin | Height | What stands there | From |
|---|---|---|---|---|
| Cargo field | 2.9 km north-north-east, beyond the landing zone | 1,473 m | The two heavy cargo landers of Phase 3, which stay where they land: 2.8 km from the nearest permanent item | Phase 3 |
| Remote region: ridge top | 3.9 km east-south-east | 1,934 to 1,939 m | A cargo lander, a solar tower and a terrain vehicle. The Sun is seen from every side. The LUPEX rover of Japan and India is expected about 0.5 km to the north | Phase 2 |
| Remote region: south | 3.5 km south, towards Shackleton crater | 1,640 to 1,652 m | A cargo lander and a solar tower | Phase 2 |
| Remote region: west | 9.2 km south-west | 1,344 to 1,348 m | A cargo lander and a solar tower | Phase 3 |
| Remote region: east | 9.8 km east, near the edge of the detailed terrain | 1,418 to 1,430 m | A cargo lander and a solar tower | Phase 3 |

NASA's Phase 2 layout has two remote regions and its early Phase 3 layout four,
each with a power system of its own, 2 to more than 20 km from the central
region. The twin's four are the most level, best-lit ground the search found on
the 24 km terrain; nothing else recommends them. In each, the lander and the
solar tower stand 340 m apart, because a lander 8 m tall throws a shadow 307 m
long when the Sun is 1.5 degrees up.

## The rules, and where each comes from

The numbers are in `data/base.json` under `rules`; `tools/check_base.py` checks
each one that has a number.

| Rule | Value | Source | What the source says |
|---|---|---|---|
| Habitation is the hub; power, landings and the reactor stand round it; the base spans kilometres | none | `nasa-architecture-update-2026` | Flat ground with much sunlight on peaks and ridges and several ways out is ideal for habitation, "which will likely serve as the central hub". Safety distances must allow for reactor radiation, shadows of hardware and the soil that landers throw. The base systems "span many square kilometers" |
| A landing place is at least 1,000 m from the habitation, power and reactor zones | 1,000 m | `nasa-mobility-drivers-2024`, `ksc-landing-pad-criteria-2020`, `ksc-innovation-park-site-plan` | NASA lists "lander blast ejecta constraints (>1,000 m)" between a lander and existing infrastructure. Soil blown by the engines travels at more than 2,000 m/s for kilometres. A 2026 NASA talk adds that no safe standoff distance has been defined yet for the various landers |
| The first Moon Base lander stands within 100 m of its target | 100 m | `nasa-event-blue-moon-mk1` | NASA aims Blue Moon Mark 1 Endurance within 100 m of a target on the Connecting Ridge. The target is not published: the study takes the pin |
| The reactor is at least 1,000 m from the habitation zone, the landing zone and every person | 1,000 m | `nets-fsp-dose-2026`, `nets-fsp-terrain-2026` | The design target is 5 rem a year at 1 km in the shadow of the reactor's shield; the studies put the habitat 1,000 m from the reactor |
| Ground hides the reactor from the habitation zone, by at least 3 m | 3 m | `nets-fsp-terrain-2026` | "A 3-meter depression or hill is sufficient to cover the top of the reactor so there is no direct line of sight", and the dose in the habitat is then negligible |
| Landers and landing pads stand on ground no steeper than 8 degrees | 8° | `aerospace-america-the-choice` | "NASA requires that the Starship Human Landing System land at no more than 8 degrees from vertical" |
| Rovers, people, containers and drones stand on ground no steeper than 15 degrees | 15° | `nasa-ignition-slides` | The pressurised rover drives slopes up to 15 degrees, the terrain vehicles up to 20 |
| The radio tower reaches every item of the habitation, scouting, power and landing zones | 10 km | `nasa-ignition-slides` | "Cell towers" with a range of about 10 km |
| Things that need much energy go to higher ground | none | `nasa-mobility-drivers-2024` | Darkness from local shadows is least "at higher elevations and on top of ridges, driving elements with high energy needs to higher elevations, or upslope" |
| Hardware can shade hardware | none | `nasa-lunar-site-selection` | "Deployed hardware could become an obstacle for sun visibility for previously deployed elements" |
| A cargo lander that stays where it landed is at least 2,000 m from the habitation, power and reactor zones | 2,000 m | `nasa-vol02-moon-base`, page 12 | "Lander Parking: PSI limits: > 1-2 km. Cargo > 2 km to decommission away from permanent infrastructure" |
| A remote region is at least 2,000 m from the pin and has its own power | 2,000 m | `nasa-vol02-moon-base`, pages 12, 18, 19, 48, 49 | "Science & Tech: Areas of interest 2 to 20+ km away"; "remote exploration regions operate as independent surface power sites" |
| No lander's shadow reaches a solar tower: the tower is farther away than the shadow is long with the Sun 1.5 degrees up, or its foot is above the lander's top | height / tan 1.5° | `nasa-vol02-moon-base`, page 12 | "Induced Shadows: Hundreds of meters, lander dependent" |

NASA's figure also gives the two distances the twin already kept from earlier
studies: "Fission Power: 1 km safety radius" and lander parking beyond 1 to 2 km
(the twin keeps landings 1,000 m away, the lower end). The figure says its
distances are "to be refined by future analyses".

Endurance, the first lander, is the one cargo lander inside the habitation
zone. It is exempt from both lander rules and says why: it lands in Phase 1,
before anything permanent stands there, and NASA's Phase 1 layout shows cargo
landers inside the future habitation region.

Where the terrain decided: the landing zone is the nearest flat bench more than
1 km from the pin; it lies about 65 m lower than the base, so that even the top
of a 52 m Starship is below the foot of every solar tower of the central region. The reactor stands on
the nearest flat spot behind a rise: the ground between it and the habitats is 4
to 10 m above the line of sight.

## What the study assumed

A table for `docs/MODEL.md`. Every item of `data/base.json` also names its own
assumptions in `assumed`.

| Assumption | Why | Where |
|---|---|---|
| Every position in the base scenes | NASA has published no site plan. Positions were picked on the terrain by the rules above | `data/base.json`, every item and zone |
| The base is at the pin and Endurance's target is the pin | NASA names the ridge for its first lander and no other place for the base | `rules.first_lander` |
| Crews land on this ridge | NASA has chosen no landing site for Artemis IV, V or any later mission | Astronauts and crew landers, `assumed: site` |
| A crew lander of each provider stands in every phase | Which lander flies Artemis IV is not decided. A crew lander leaves with its crew; another comes to the same place | `CrewLanderStarship`, `CrewLanderBlueMoon`, `comes_and_goes` |
| The rovers, the drones, the reactor, the pressurised rover, the habitat and the utility vehicle come to this site | NASA publishes no site for any of them | Items with `assumed: site` |
| PROMISE is drawn on the slope west of the base | Its work is in ground that never sees the Sun, which this scene does not model | `Promise` |
| Where the cargo field and the four remote regions are | NASA draws the pattern on a made-up site. The places are the study's, found by searching the terrain for level ground with an open horizon | `zones` with `remote`, `CargoField` |
| One cargo lander in each remote region, with nothing drawn on it | NASA's layouts draw a lander beside each thing a region receives; the science and technology payloads have no design | `RidgeTopLander`, `SouthLander`, `WestLander`, `EastLander` |
| Numbers where NASA gives none: 3 solar towers at the centre and 1 in each remote region, 2 radioisotope stations, 1 radio tower, 2 landing pads, 2 excavators, 1 US habitat, 2 more terrain vehicles, 2 pallets, 2 containers, 2 heavy cargo landers, 4 remote cargo landers, a second reactor | The plan says "at three or more sites", "more than 20 kW" and the like, without counts | Items with `assumed: count` |
| Stand-in models: the second-generation terrain vehicle is drawn as the Astrolab vehicle, the heavy cargo landers as the crew landers, every other cargo lander of Phases 2 and 3 as Blue Moon Mark 1, the second reactor as the first | NASA has chosen no design | Items with `assumed: hardware`; notes of `CargoStarship`, `CargoBlueMoon` |
| Habitats on ground no steeper than 5 degrees; towers and reactors no steeper than 8 | No source found. A reactor study allows 18 degrees for its landing site | `rules.slope.assumed_parts` |
| The 8 degrees of Starship is used for every lander and for landing pads | No figure found for the others | `rules.slope` |
| Slope is measured on the 20 m grid over at least 30 m round an item | The terrain data shows nothing smaller: rocks and small craters are not in it | `tools/check_base.py`, `Ground.plane` |
| A solar tower sees a Sun 1.5 degrees up in at least 60 % of compass directions (the towers have 64 to 100 %) | The sources give the principle, not a number. Only the 24 km map is counted: mountains farther away are not, which flatters the east region near the map's edge | `rules.solar_horizon` |
| The radio tower needs a clear line to what it serves | No source; a link of this kind needs it | `rules.radio_sight` |
| Footprints are at least 1 m apart | The least that keeps models from overlapping | `rules.clearance` |
| The date of the base scenes: 1 November 2027, 09:36 | A later hour of the same polar summer than the date of the maps. The Sun stands in the west-north-west and reaches every zone. At the maps' date it stands in the north-east, and the ridge shades the landing zone, the power zone and the reactor | `data/base.json`, `epoch` |
| Items stand tilted with the ground | A lander or rover on a 3 degree slope leans 3 degrees. Habitats and pads would be levelled in reality | `tools/build/base.py`, `turn` |
| Rings and lines on the ground | They help the eye and are not in NASA's plan. A ring or line appears in the phase in which its zones first hold something. The lines are straight and are not roads: the one to the landing zone crosses ground of 20 degrees | `data/base.json`, `markings` |

## What is not drawn

- **Most landers.** NASA counts 21 landings in Phase 1, 24 in Phase 2 and 28 in
  Phase 3, at more than one site. The scenes show nine: Endurance, a crew lander
  of each provider, one cargo lander in each remote region, and in Phase 3 a
  heavy cargo lander of each provider in the cargo field. The cargo landers
  that bring VIPER, PROMISE, the terrain vehicles, the drones, the reactor, the
  pressurised rover and the habitats are not drawn: NASA publishes no site for
  any of them.
- **Landers and rovers that go elsewhere** (`not_drawn` in `data/base.json`):
  Griffin (Griffin Mission One goes to Mons Mouton; LID-1 has no site), Nova-C
  (IM-3 goes to Reiner Gamma), Blue Ghost (the far side, Haworth crater and the
  near side) and the FLIP rover (on Griffin). They have their own pins on the
  south pole map. The check refuses to leave out a lander that a mission of the
  phase brings to this site.
- **The first IPEx excavator**, which flies to Haworth crater in Phase 1. The
  two excavators of Phase 2 are the "excavator rovers" of the plan.
- **Science and technology payloads** of the remote regions, and anything
  beyond the 24 km terrain: NASA's figure has areas of interest more than 20 km
  away.
- Cables, the power grid, relay satellites, the things the plan lists under
  "also", regolith works other than the two pads,
  dust, and the making of oxygen and water.
- People and crew landers between visits. In Phase 2 the two astronauts of
  Phase 1 are removed (they went home) and two others stand at the rover; the
  crew landers stay in the picture.

## The check

`python3 tools/check_base.py` reads `data/base.json`, the plan and the prepared
terrain; it does not need LunCoSim. For each phase it checks that:

- every item names known hardware with a model, a zone, sources that exist, and
  marks its position (and a count NASA does not give) as assumed;
- every item comes from a mission that does not go elsewhere, or from an entry
  of `data/phases.json`;
- everything the phase delivers stands there with NASA's number, or is listed
  as not drawn with its missions;
- the ground under each item is within the slope rule and no steeper than half
  the slope on which the model would tip over ([PHYSICS.md](PHYSICS.md)), the
  item is on the map and inside its zone, and no two footprints touch;
- landings are 1,000 m from the protected zones, Endurance is within 100 m of
  the pin, the reactors are 1,000 m from people and hidden from the habitation
  zone, the solar towers have their open horizon, and the radio tower sees
  what it serves;
- cargo landers that stay are 2,000 m from the habitation, power and reactor
  zones, each remote region is 2,000 m from the pin and has power of its own
  once anything stands there, and no lander's shadow can reach a solar tower.

`--table` prints the height and slope under each item. `--self-test` breaks a
copy of the layout in twenty-three ways and fails unless each is reported.

## The tests

`sim/scripts/tests/base_items.rhai` runs in LunCoSim on each phase scene
(`sim/scenes/tests/base_phase<N>.usda` loads the real scene). It reads
`data/base.json` itself, works out what must stand in that phase, and compares
with the prims under `/World/Base`: the same items, the same number of each
piece of hardware, each where the data puts it and within 0.5 m of the height
LunCoSim gives for the terrain there, and everything of the phase before still
there unless the data removes it. Every fault has a name, such as
`floating:Viper` or `not-kept:Endurance`.

Two scenes carry a fault on purpose: in `base_floating.usda` VIPER hangs 6 m
above the ground (its body is switched off, or it would fall back), in
`base_missing.usda` Endurance is left out. Each names the
faults that must be found in `/World/ExpectedFault`; the test passes on them
only when it finds exactly those. On a scene without that prim any fault fails
the test.

The largest gap between an item and LunCoSim's terrain is 0.13 m: the 8 cm
every body is set down from, and for the two landing pads, which are fixed,
the height of the ground's highest point under their 30 m. The builder rounds
the surface between the 20 m grid points as LunCoSim does.

Whether the items then stay where they were put is another test: the base
scenes of the three phases run with physics until every body is at rest
([PHYSICS.md](PHYSICS.md)).

## The light

The Sun at the pole is never more than a degree or two above the horizon. Ground
that faces it is bright; level ground is lit at a grazing angle and looks dark
and speckled, though it is not in shadow; hollows are black. The scenes do not
change this: it is how the place looks. The zone cameras stand with the Sun
behind them, so the hardware itself is lit.

## The pictures

The pictures are not in the current files but in the history: [media/ at commit f9a2d18](https://github.com/LunCoSim/nasa-moon-base/tree/f9a2d188b4f58f07358526d5c20d037e22179f38/media).
`media/base_phase<N>.jpg` is the Overview camera, 1.9 km west of the base and
950 m up. `media/base_phase<N>_ground.jpg` is the Ground camera, a person's view
from the south edge of the habitation zone. `media/base_phase<N>_habitation.jpg`
is the Habitation camera; `media/base_phase3_habitats.jpg`,
`media/base_phase3_crew.jpg` and `media/base_phase3_from_north.jpg` are the
three cameras among the hardware; `media/base_phase3_scouting.jpg` and
`media/base_phase3_reactor.jpg` are two of the zone cameras. The cameras are the same in the three scenes:
`Overview`, `Habitation`, `Habitats`, `Crew`, `FromNorth`, `Scouting`, `Power`,
`LandingZone`, `Reactor`, `Ground`, `CargoField`, `RidgeTop` and `Regions`;
the panel has a button for each. `Habitats`, `Crew` and `FromNorth` stand at
eye height among the hardware: the first looks at the two habitats and the
pressurised rover (in Phase 1 the ground where they will stand), the second at
the terrain vehicles, two astronauts and the first lander, the third from the
north across the habitats to the radio tower and the solar towers. `Avatar` is the camera
the user flies; it starts at the Habitation view, 140 m from the habitats,
because from the Overview nothing of the base can be made out. `media/base_phase<N>_regions.jpg` is the
Regions camera, 14.5 km up, which shows the central region and the remote
regions together; `media/base_phase3_cargo_field.jpg` and
`media/base_phase2_ridge_top.jpg` are the two new zone cameras.

Models are true to size. From the Overview the base is a few marks on a
mountain: only the landers and their shadows can be made out, and the rings and
lines show where the zones are. The zone cameras show the hardware.
