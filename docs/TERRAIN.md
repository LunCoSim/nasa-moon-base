# Terrain, the date and the pins

The twin shows two maps: the real ground around the lunar south pole, and the
whole Moon as a globe. Both carry a pin at every site of `data/sites.json`.
This page says where the ground comes from, where it stands on the Moon, which
date the scenes show, how the pins work, and how another builder puts things on
the ground.

Everything here is made by `tools/build/sites.py`. Its settings (date, cameras,
pin sizes, test points) are in `data/terrain.json`; its sources are in
`data/references/terrain.json`.

| Scene | Shows |
|---|---|
| `sim/scenes/south_pole.usda` | The ground 400 km around the pole, with the pins that fall on it. The twin opens with this scene. |
| `sim/scenes/moon.usda` | The Moon as a globe with all 37 pins. |
| `sim/scenes/tests/terrain_ridge.usda` | The Shackleton Connecting Ridge in detail, with its three pins. |

![The south pole from above](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole.jpg)

## Where the ground comes from

The heights are measured by LOLA, the laser altimeter of NASA's Lunar
Reconnaissance Orbiter. The twin uses two of its gridded maps of the south pole.
`Assets.toml` names each file, its address, its checksum and the piece that is
cut out.

| Terrain | LOLA map | Piece cut out | Spacing | In code |
|---|---|---|---|---|
| Region | `ldem_80s_80m` (80 m per pixel, 80° to 90° south) | 400 km square, centred on the pole | 200 m | `sites.REGION` |
| Ridge | `ldem_875s_20m` (20 m per pixel, 87.5° to 90° south) | 24 km square, centred at 89.54° S, 149.87° W | 20 m | `sites.RIDGE` |

The ridge piece holds the three Connecting Ridge sites of `data/sites.json`;
the builder stops if one of them is closer than 1 km to its edge.

### Getting the terrain

LunCoSim downloads and prepares the maps itself. The raw files are 231 MB
together and go to `.cache/`, which is not in the repository. To fetch them once:

```sh
LUNCOSIM=/path/to/luncosim tools/get_terrain.sh
```

The script starts a LunCoSim without a window, asks it for each data set of
`Assets.toml`, waits until LunCoSim reports them prepared, and stops it. What
it does, by hand:

```sh
$LUNCOSIM --no-ui --api 4181 --datasets &
api() { curl -s -X POST localhost:4181/api/commands -H 'Content-Type: application/json' \
        -d "{\"type\":\"ExecuteCommand\",\"command\":\"$1\",\"params\":$2}"; }
api OpenTwin '{"path":"'"$PWD"'"}'
api RequestDataset '{"id":"twin/Moon%20Base%20Plan/south_pole_dem"}'
api RequestDataset '{"id":"twin/Moon%20Base%20Plan/ridge_dem"}'
```

Without `--datasets` a headless LunCoSim does not know these commands.

## Where the ground stands

A terrain is a flat square map laid on the Moon at its centre and bent to the
Moon's curve. The scene's root prim says where: `lunco:anchor:body = 301` (the
Moon), `lunco:anchor:lat` and `lunco:anchor:lon` (the centre of the map). From
that, LunCoSim puts the Sun and the Earth where they really are.

Inside a scene, positions are metres from the map's centre:

- `x` is east, `y` is up, `z` is south. North is `-z`.
- In the south pole scene the centre is the pole itself. There "north" (`-z`)
  points along longitude 0, towards the Earth, and "east" (`+x`) along
  longitude 90° east.
- Height 0 is the sphere of radius 1737.4 km that LOLA measures from. The ground
  in the scene is the LOLA height plus the drop of the curved Moon away from the
  centre (about 2.9 km at 100 km from the centre).

## The date

The map scenes show **24 October 2027, 00:00** (Julian date 2461702.5, Barycentric
Dynamical Time), set in `data/terrain.json` under `epoch`. The base scenes show
1 November 2027, 09:36, set in `data/base.json` under `epoch`; [BASE.md](BASE.md)
says why.

Why this date: it is southern summer at the pole in 2027, the year of the plan's
first Moon Base landing. The Sun stands 1.5° above the horizon at the pole, to
the west-south-west, and the crest of the Connecting Ridge is in sunlight. Both
numbers were read from LunCoSim's own ephemeris.

To see another date in a running scene, send the command `SetCelestialClock`
with `{"epoch_jd": ...}`.

## What the pictures show, honestly

The four pictures on this page were taken without a window, before the panel
was added to the two scenes. Two things differ when the panel runs:

- The panel hides the pin of a landing site until the chosen year reaches its
  first mission. The pictures show every pin.
- **Open problem:** with the panel in the south pole scene, pictures taken
  without a window show the ground without cast shadows (the inside of
  Shackleton looks lit). The Sun is in the same place; only the shadows are
  missing. The cause is not found yet. The ridge test scene, which has no
  panel, keeps its shadows.
  In a window the scene with the panel has its shadows ([`south_pole_window.jpg`](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole_window.jpg)),
  so this concerns only pictures taken without a window.

![Shackleton crater and the Connecting Ridge](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole_ridge.jpg)

- **Shadows are real.** On this date the Sun is 1.5° above the horizon at the
  pole. The floors of Shackleton, Haworth, Shoemaker and Faustini are in
  shadow, and so is the eastern third of the regional map. A
  weak fill light (`look.pole.shadow_fill`) keeps shadowed ground dark grey
  instead of black, so the relief can still be read. The real Moon has no such
  light.
- **The blurred frame around the map** is LunCoSim's Moon globe, which has only
  a coarse picture. Real relief ends at the edge of the 400 km square.
- **No colour or brightness map.** The ground is one grey; only the shape is
  real.
- **A small flat square lies at the pole**, on the rim of Shackleton. The scene
  does not author it; it comes from the simulator. It is about 2 km across and
  is visible in the ridge picture.
- **The ridge terrain is as fine as public data allows, and that is not fine
  enough to site a base.** Its 20 m grid comes from the LOLA altimeter. NASA
  lists a map finer than 1 m per pixel, with heights good to 0.1 m, as data it
  still lacks for the south pole, and says today's LOLA maps are filled in by
  interpolation between laser tracks (`nasa-data-gaps-2026`, gap DN-002 L).
  Local illumination maps at 5 m per pixel are a gap too (DN-031 L). So a
  slope or a sunlit hour read off this terrain is an estimate.
- **The regional map is coarse**: one height every 200 m. Use the ridge terrain
  for anything at the scale of a lander or a base.

## Pins

Each site is a prim `/World/Pins/<site id with underscores>`, for example
`/World/Pins/shackleton_connecting_ridge`. The path is stable: scripts and
panels may rely on it. A pin is a tall needle with a ball on top that gives off
its own light, so it shows in shadow.

- In the south pole scene a pin stands on the ground. A site outside the map
  (or closer than 2 km to its edge) has no pin there: 25 of the 37 sites have
  one.
- In the Moon scene all 37 sites have a pin, standing on the reference sphere.
- A named feature with a `diameter_km` also gets a thin ring of that size.

Each pin carries its facts as attributes: `site:id`, `site:name`, `site:kind`,
`site:colour` (a legend key), `site:lat`, `site:lon`.

### Colours

One function, `sites.pin_colour(site)`, decides:

| Site | Colour |
|---|---|
| kind `base` | cyan, and the largest pin |
| kind `candidate` | tan, smaller |
| kind `feature` | grey, the smallest |
| kind `landing` | the colour of the country group that lands there: missions of `data/missions.json` at this site, the first `who` of each, its `group` in `data/agencies.json`, that group's `color` |
| kind `landing`, missions of more than one group | white |

The legend is on the prim `/World/Pins` as three lists in the same order:
`legend:keys`, `legend:labels`, `legend:colors`. It lists only the colours used
in that scene. To print it: `cd tools && python3 -m build.sites legend`.

### Names

Each pin has a child prim `Label` with LunCoSim's `LunCoBillboardAPI`
(`lunco:billboard:text` is the site's name). LunCoSim draws these as text on
the screen, on top of the 3D view, in its normal window: see
[`panel_moon.jpg`](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/panel_moon.jpg), taken in a window on the Moon scene. They are **not**
drawn in pictures taken without a window (`--offscreen`), so the four pictures
on this page have no names. The names on the south pole scene use the same
prims: see [`south_pole_window.jpg`](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/south_pole_window.jpg), the scene as it opens in a window from a fresh
clone, with the names, the panel and the cast shadows.

Both map scenes also run the twin's panel (the prim `/World/Panel`, see
`docs/PANEL.md`). The panel lists the sites and missions by name and finds each
pin by its path.

## Cameras

| Scene | Camera | View |
|---|---|---|
| south pole | `Overview` | Straight down from 500 km, north (longitude 0) up |
| south pole | `ShackletonRidge` | From beyond Shackleton crater, across it to the Connecting Ridge |
| south pole | `Avatar` | The camera the user flies; starts high to the south |
| Moon | `NearSide` | The side that faces the Earth, north up |
| Moon | `SouthPole` | From below the south pole, near side up |
| Moon | `SouthPoleRegion` | From orbit, looking at the pins around the pole |
| Moon | `Avatar` | The camera the user flies; starts at the near side view |

Switch with the command `SetActiveCamera {"name": "Overview"}`.

![The near side of the Moon](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/moon.jpg)
![The south pole region from orbit](https://raw.githubusercontent.com/LunCoSim/nasa-moon-base/f9a2d188b4f58f07358526d5c20d037e22179f38/media/moon_south_pole.jpg)

## Building on the ground

Another builder (the base, a rover drive) imports `sites` and asks it for the
terrain, the sky and the ground height. It types no position of its own.

```python
from build import sites
from build.usd import layer, prim, xform

def base_scene():
    ridge = sites.RIDGE                                   # the 24 km terrain at 20 m
    home = sites.site("shackleton-connecting-ridge")      # a record of data/sites.json
    x, y, z = ridge.ground(home["lat"], home["lon"])      # scene metres: east, up, south
    pad = prim("Xform", "Pad", xform(t=(x + 40.0, ridge.ground_y(x + 40.0, z), z)))
    body = (sites.anchor(ridge)                           # where and when
            + sites.sky()                                 # Sun, Earth, exposure, shadow fill
            + ridge.usd("/World", collide=True)           # the terrain, solid: bodies stand on it (data/physics.json, terrain)
            + sites.camera("Avatar", (x + 300.0, y + 120.0, z + 300.0), look=(x, y, z), avatar=True)
            + pad)
    return layer("World", prim("Xform", "World", body, sites.anchor_api()), "The base on the ridge.")
```

| Call | Gives |
|---|---|
| `sites.RIDGE`, `sites.REGION` | The two terrains (`Terrain` objects) |
| `t.ground(lat, lon)` | `(x, y, z)` of the surface at a place |
| `t.ground_y(x, z)` | Height of the surface under a scene point |
| `t.local(lat, lon)`, `t.geodetic(x, z)` | Between latitude/longitude and scene `x`, `z` |
| `t.holds(lat, lon, margin)` | Whether a place is on the map |
| `t.usd(root, name="Terrain", collide=False)` | USD text of the terrain prim and its material |
| `sites.anchor_api()`, `sites.anchor(t)` or `sites.anchor(lat, lon)` | Schemas and attributes of the root prim: the place and the date |
| `sites.epoch()` | The date attribute alone |
| `sites.sky(look="pole")` | Sun, Earth and Moon, exposure and shadow fill |
| `sites.camera(name, eye, look=None, rotate=None, focal=18.0, far=4.0e6, near=1.0, avatar=False)` | A camera |
| `sites.pins(root, sites.on_terrain(t), style, shown=None)` | Pins on a terrain |
| `sites.site(id)`, `sites.ridge_sites()` | Records of `data/sites.json` |

`ground` and `ground_y` read the prepared height map in `.cache/`, so the
terrain must have been fetched once. Between the map's samples they round the
surface with the same Catmull-Rom curve as LunCoSim, so they give the same
height as the running simulator, to a tenth of a millimetre at 300 points
tried: the pin test checks that every pin, placed with `ground`, stands on
the simulator's ground.

## Tests

| Case | Scene | Checks |
|---|---|---|
| Heights, region | `tests/terrain_region.usda` | At every site on the map, the ground in LunCoSim is within 15 m of LOLA |
| Heights, ridge | `tests/terrain_ridge.usda` | The same at the three ridge sites, within 3 m |
| Pins, south pole | `tests/terrain_pins.usda` | Every site on the map has a pin, within 30 m of its place and on the ground; no pin without a site |
| Pins, Moon | `tests/terrain_pins_moon.usda` | All 37 sites have a pin within 30 m of their place |
| Pins, broken on purpose | `tests/terrain_pins_broken.usda` | One pin is moved 20 km and one is removed; the check must name exactly these two |

The LOLA heights the tests compare with are in `data/terrain.json` under
`heights`. They are read from the raw LOLA files by separate code
(`cd tools && python3 -m build.sites heights`), not from the prepared map, so
the test catches a wrong crop, a wrong scale or a mirrored map. The height
tests carry their own negative case: the same map read 6 km to the east, or
mirrored east to west, must be wrong at more than half of the places.

The pin tests read `data/sites.json` themselves when they run. If a site moves
in the data and the scenes are not rebuilt, the test fails with `moved`; after
`tools/build.sh` it passes again.

Measured on 2026-12-25: largest difference 5.8 m on the regional terrain (25
places) and 0.09 m on the ridge terrain (3 places).

Run one case:

```sh
$LUNCOSIM test --scene sim/scenes/tests/terrain_region.usda --verdict-channel TERRAIN_HEIGHTS
$LUNCOSIM test --scene sim/scenes/tests/terrain_pins_broken.usda --verdict-channel TERRAIN_PINS
```

## Assumed or left out

- The date is a choice, not a fact of the plan: NASA gives no landing day.
- Exposure, the fill light, pin sizes and camera places are choices for a
  readable picture (`data/terrain.json`, `look`, `pins`, `cameras`).
- The ground has no colour map, no rocks and no small craters below the map's
  spacing.
- Pins in the Moon scene stand on the reference sphere, not on real relief (the
  globe has none). A site can be up to a few kilometres higher or lower.
- A crater ring is a circle of the catalogue diameter around the catalogue
  centre. Real rims are not round.
