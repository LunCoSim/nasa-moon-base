# Agent guide for the Moon Base Plan twin

A LunCoSim twin of NASA's Moon Base plan: the sites, who goes where and when,
the base at each phase, and the hardware. Read `README.md`, `docs/MODEL.md` and
`docs/REFERENCES.md` before a change. The simulator is a separate repository,
<https://github.com/LunCoSim/lunco-sim>; its `skills/START-HERE.md` routes to the
runbook for each kind of work.

| Part | Owner |
|---|---|
| Facts: missions, sites, hardware, phases, each with its sources | `data/*.json`; `tools/check_data.py` checks them |
| Sources and what each is used for | `docs/REFERENCES.md` |
| What is fact, what is assumed, what is left out | `docs/MODEL.md` |
| Shared USD and API helpers | `tools/build/usd.py` |
| Hardware models and the gallery | `tools/build/hardware_landers.py` and `hardware_surface.py`, which write `sim/components/*.usda` |
| The wheeled vehicles: wheels, springs, motors, the Drive scene | `tools/build/rovers.py`, the `drive` block of a record's `physics`, `data/physics.json` (`vehicles`), `data/base.json` (`drive_yard`); `docs/PHYSICS.md`, "Vehicles" |
| Bodies, masses and collision shapes | `tools/build/physics.py`, `data/physics.json`, each record's `physics`; `tools/check_physics.py` checks them, `docs/PHYSICS.md` explains them |
| Moon and south pole maps, pins | `tools/build/sites.py`, terrain in `Assets.toml` |
| The base at each phase | `tools/build/base.py` |
| What is shown and when: phases, years, cameras, panel | `sim/scripts/*.rhai`, `ui/` |
| Requirements and tests | `requirements/`, `sim/scripts/tests/`, `sim/scenes/tests/` |

- Do not edit `.usda` files as text. Change the builder and run
  `LUNCOSIM=/path/to/luncosim tools/build.sh`; it saves through LunCoSim's
  document API.
- Every fact in `data/` names its sources by their key in
  `data/references/*.json`; `docs/REFERENCES.md` lists and numbers them. A number without a source is an assumption: list it in
  `docs/MODEL.md`.
- Positions come from `data/sites.json`. Do not type a latitude or longitude
  into a builder or a script.
- A fresh clone has no terrain: run `tools/get_terrain.sh` once.
- Run `tools/test.sh` before every commit.
- Look at a picture after every visible change: a headless check does not show
  that a scene looks right.
- No films, takes, pictures or sound in this repository. Films are made in
  [LunCoSim/lunco-video](https://github.com/LunCoSim/lunco-video); a picture in the docs is a link.
- If LunCoSim lacks something, file it there instead of working around it here.
