# Data

The twin's facts. Builders and scripts read these files; nothing else holds a
date, a position or a size. `tools/check_data.py` checks them.

| File | Holds |
|---|---|
| `references/*.json` | Sources. One object per file: `"key": {"title", "publisher", "url", "date", "read", "used_for"}`. Keys are lower-case words joined by hyphens and unique across the files. `docs/REFERENCES.md` is made from them by `tools/make_references.py`. |
| `agencies.json` | Who: `{"groups": {"id": {"name", "color": [r, g, b]}}, "agencies": {"id": {"name", "country", "kind": "agency" or "company", "group"}}}`. Pins and lists are coloured by group; colours run from 0 to 1. |
| `sites.json` | Places: `{"sites": [{"id", "name", "lat", "lon", "position", "kind", "sources", "note"}]}`, and `diameter_km` for a named feature. |
| `missions.json` | Who goes where and when: `{"missions": [{"id", "name", "programme", "who", "lander", "lander_name", "launch_vehicle", "date", "year", "site", "region", "type", "crew", "payloads", "status", "phase", "sources", "note"}]}`. `site` is an id of `sites.json`, or null with `region` saying in words where it goes; `lander` is an id of `hardware/*.json` or null; `phase` is the Moon Base phase NASA counts it in, or null. |
| `phases.json` | The plan as a whole (`"plan"`: totals, cost, what NASA says about the site, pace, Gateway, partners) and its phases: `"phases": [{"id", "name", "other_names", "from", "to", "goal", "launches", "landings", "crew", "criteria", "delivers": [{"hardware", "count", "sources", "note"}], "also", "sources"}]`. A `count` of null means NASA gives no number. Each phase has `segment` (the architecture segment and the Artemis missions NASA's Foundations volume sets against it). From NASA's Moon Base volume of 17 December 2026 each phase also has `definition`, `goals` (`id`, `name`, `criteria`), `performance.figures` and, for Phase 3, `steps`; the plan has `latest_release` and `placement` (the distances NASA draws between landers, habitats and the reactor). |
| `hardware/*.json` | The hardware, one file per group (`landers.json`, `surface.json`): `{"hardware": [{"id", "name", "maker", "kind", "height_m", "width_m", "length_m", "mass_kg", "specs", "assumed", "component", "sources", "note"}]}`, and `element` when NASA's Moon Base volume lists it as an element: `{"name", "phases", "source", "page", "note"}`, with `allocated` (`{"name", "phases", "source", "note"}`) for the column of the same element in NASA's spreadsheet of functions and the phases in which that spreadsheet allocates it functions. Ids are unique across the files. `mass_kg` is null when none is published (`specs.mass_is` says whether a mass is dry, fuelled or for a whole stack); `assumed` names the fields no source gives, also as `specs.<name>`; surface pieces carry `phase`, the Moon Base phase that first brings them. `physics` is the model as a body: `{"mass_kg", "from", "assumed", "why"}`, the mass as it stands on the Moon and the rule it follows from (`mass_kg`, `dry`, `dry+payload`, `mass_kg+payload`, `fraction`), or `{"static": true, "why"}` for what is built into the ground; `centre_of_mass_m` sets the centre of mass by hand; `drive` makes a wheeled record drivable and gives its top speed: `{"speed_from": "specs.speed_kmh"}` when one is published, else `{"speed_kmh", "assumed": true, "why"}`. |
| `terrain.json` | Settings of the map scenes: date, look, cameras, pin sizes, test points and the LOLA heights the terrain tests compare with (`heights` is written by `cd tools && python3 -m build.sites heights`). |
| `physics.json` | What every model's physics shares: gravity of the flat scenes, friction and bounce, the grid of the ground's collision, the share of a fuelled lander's mass that stands on the Moon, how far above the ground a scene sets a model down, and the limits of the settle test; the rules that size the wheels, springs and motors of a vehicle (`vehicles`) and the times and limits of the drive test (`drive_test`). See `docs/PHYSICS.md`. |
| `base.json` | The base at each phase: zones, the layout rules with their sources, and every item with its place in metres east and north of the base pin. A zone with `"remote": true` is a remote exploration region; an item with `"cargo": true` is a cargo lander that stays where it landed. `drive_yard` is where the scene made for driving puts the wheeled vehicles. `tools/check_base.py` checks it; see `docs/BASE.md`. |

## Rules

- `sources` is a list of reference keys and is never empty. What no source
  gives is named in the record's `assumed` list (or said in its `note`) and
  described in `docs/MODEL.md`.
- A fact taken from a long document says where: `pages` maps a reference key
  among the record's `sources` to the page or pages, as printed on the page
  (`"pages": {"nasa-vol02-moon-base": "12, 17-19"}`).
- `lat` is planetocentric degrees north (south is negative); `lon` is degrees
  east from -180 to 180, in the Moon's mean Earth/polar axis frame (MOON_ME).
- `position` is `"published"` when a source gives the coordinates of the site
  itself, `"feature"` when they are the catalogue position of the named crater
  or mountain, `"estimated"` when read off a published map.
- `date` is as precise as the source: `"2028"`, `"2028-03"` or `"2026-11-14"`;
  a span is `"2031-2035"`, a mission that is over may say `"ended 2026-07-09"`,
  and one with no date says `"no date"` and has a `year` of null. `year` is the
  number used by the timeline: the first year the date names.
- `status` is one of `landed`, `failed`, `flown`, `in-flight`, `planned`,
  `proposed`, `cancelled`.
- `who` and `maker` are lists of ids from `agencies.json`.
- Sizes are metres and kilograms. `height_m` is from the ground to the top as
  it stands on the Moon; `width_m` and `length_m` are the footprint, legs or
  wheels included.

## Hardware components

Each item of `hardware/*.json` names its model, `sim/components/<id>.usda`:

- `defaultPrim` is the id in CamelCase; the origin is on the ground at the
  centre of the footprint; Y is up, -Z is forward; metres.
- The model's overall height and footprint are the data's, within 5 %.
- Materials are inside the layer.
- The root prim is a rigid body with the mass of the record's `physics`. The
  drawn meshes are under `Geometry` and do not collide; the convex solids
  under `Collision` do and are not drawn. `docs/PHYSICS.md` explains them and
  `tools/check_physics.py` checks them.
- A record with `physics.drive` has a vehicle: the body without its wheels,
  and one of LunCoSim's wheels at each wheel's place. It is the record's
  component when LunCoSim's brake holds it parked on a slope, and otherwise a
  file beside it, `sim/components/drivable/<id>.usda`, while the component
  stays the plain body. `docs/PHYSICS.md`, "Vehicles", says which and why.
