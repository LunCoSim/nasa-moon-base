# Physics

Every model of the twin is a body with a mass and shapes that collide. A scene
sets each one down a few centimetres above its ground and the Moon's gravity
does the rest: it stands on its own feet or wheels, on the terrain of the
LOLA map or on the floor of the gallery. Push one in the simulator and it
moves; take the ground away and it falls.

This page says how that is made, what it rests on and what it does not model.

| Part | Where |
|---|---|
| Numbers shared by all models: gravity, friction, the ground's grid, the settle limits | `data/physics.json` |
| The mass of each model and where it comes from | the `physics` block of each record in `data/hardware/*.json` |
| Body, mass, shapes and contact material of a component | `tools/build/physics.py` |
| The check without the simulator | `tools/check_physics.py` |
| The test in the simulator | `sim/scripts/tests/settle.rhai`, five cases in `twin.toml` |

## What a model is made of

A component (`sim/components/<id>.usda`) has four parts under its root prim:

| Prim | What it is |
|---|---|
| the root | The rigid body: `PhysicsRigidBodyAPI`, `PhysicsMassAPI` with mass, centre of mass and moments of inertia, and a binding to the contact material |
| `Looks` | The materials that are drawn |
| `Physics/Contact` | The contact material: friction and bounce |
| `Collision` | The shapes that collide: convex solids, never drawn |
| `Geometry` | The meshes that are drawn; they do not collide |

The landing pad is the exception. It is built into the ground, so it is no
body: its meshes are a fixed obstacle that other things stand and land on.

## Collision shapes

A physics engine needs convex shapes for a body that moves, and the drawn
meshes are not: a lander is a tank on four legs with a hollow between them.
The builder therefore makes the shapes from the pieces of the model itself.
Each piece the model builder adds (a leg, a tank, a wheel, a cabin) becomes
the convex hull of its points, thinned to at most 48 corners. Of these the
builder keeps every piece the model stands on and the largest of the rest,
6 to 28 solids for a model, and drops small parts (antennas, handrails) and
parts that lie inside a larger one.

So a lander stands on its footpads and a rover on its wheels, and a rover can
drive under a solar panel but not through a habitat. What is not there:

- Small parts do not collide. A rover can pass through an antenna.
- A hollow inside one piece is filled: nothing can enter a cabin or drive
  between the two walls of a wheel.
- The largest gap between a solid and the piece it stands for is the piece's
  own hollow; no solid reaches outside the drawn model.

`tools/check_physics.py` makes the solids again for every record and fails
unless each is convex, none reaches outside what is drawn, they reach down to
the model's lowest point (within 2 cm, or the model would sink in by the
rest), and together they span at least 85 % of the model's width, 80 % of its
length and 55 % of its height.

## Mass

`physics.mass_kg` of a record is the mass of the model as it stands on the
Moon. `from` says how it follows from the published numbers, and
`tools/check_data.py` recomputes it:

| `from` | Mass | Used for |
|---|---|---|
| `mass_kg` | The published mass | Rovers, habitats, cargo, Starship (its published mass is without propellant) |
| `dry` | The published dry mass | Blue Moon Mark 2 |
| `dry+payload` | Dry mass and the cargo it lands | Nova-C |
| `mass_kg+payload` | The published mass, which is dry, and its cargo | The ispace lander |
| `fraction` | 40 % of the fuelled mass | Landers of which only the fuelled mass is published. Assumed |
| none, with `assumed` | A number of the twin's own, with its reason in `why` | What has no published mass |

A lander on the Moon has burned most of its propellant, so its fuelled mass is
not what stands there. The share of 40 % is the twin's assumption
(`data/physics.json`, `landed_mass`): a descent from low lunar orbit of about
2 km/s with storable propellant burns about half of the mass, and a lander
that also brakes into lunar orbit burns more.

Of the 29 bodies, 13 have a mass that follows from a published number without
an assumption. The other 16 are assumed and each record says why;
[MODEL.md](MODEL.md) lists them.

The mass is spread evenly through the solids: the centre of mass is the centre
of their volume and the moments of inertia are those of the solids at one
density. Real hardware is not like that (a lander's empty tanks weigh little,
its engines much). Two things follow:

- The astronaut's centre of mass is set by hand, over the middle of the boots
  at hip height; filled evenly, the backpack would pull the figure over
  backwards on a slope of 3 degrees.
- LunCoSim reads the three moments of inertia about the model's own axes and
  not the products of inertia. For the twin's models these are small, at most
  0.28 of the smallest moment; they are left out.

## Standing upright

From the centre of mass and the outline a model stands on, the check works out
the slope on which it would tip over. The lowest are the astronaut (9
degrees), the radio tower and Starship (15 degrees each); every other model
stands to 20 degrees or more. The check fails a model that would tip below 8
degrees, and `tools/check_base.py` refuses to place an item where the ground
under its own footprint is steeper than half the slope it tips on.

Friction of 0.7 (assumed: metal and rubber on dry regolith) holds a model
still on slopes up to 35 degrees, which is steeper than anything the base
stands on.

## The ground

On the two maps with detail the ground collides: LunCoSim builds collision
tiles from the same heights it draws, one height every 0.73 m on the 24 km
ridge map (`data/physics.json`, `terrain`). Between the 20 m samples of the
LOLA map the simulator rounds the surface with a Catmull-Rom curve; the
builder does the same sum (`sites.Terrain.height`), and the two agree to a
tenth of a millimetre.

An item of the base is seated on the ground under its own footprint: a plane
is fitted through two rings of heights under it, the item is tipped to that
plane and raised until no part of the footprint is below the ground, then
lifted another 8 cm (`drop_m`). A model that starts inside the ground would be
thrown out of it, and LunCoSim holds the scene instead of letting that
happen. From there it settles: in Phase 3 the 45 bodies come down 4 to 10 cm,
none moves more than 1 cm sideways, and the one that leans most (the 52 m
Starship, on ground that curves under its 14 m of legs) ends 1.1 degrees from
how it was set down.

The gallery and the line of landers stand on a flat floor with a
`PhysicsScene` of 1.62 m/s². The scenes on terrain take gravity from the
Moon as LunCoSim models it, which at the pole is the same to three figures.

## The tests

`python3 tools/check_physics.py` needs only Python. It also compares each
saved component with what the builder makes from the record now (mass, centre
of mass, moments, the number of corners), so a data change without a rebuild
is found. `--self-test` puts eight faults in on purpose (solids lifted off the
ground, a solid wider than the model, a dent, only the feet colliding, a
centre of mass behind the heels, no mass, a body said to be fixed, a stale
file) and fails unless each is named.

In the simulator `sim/scripts/tests/settle.rhai` finds every model of a scene,
waits 12 seconds, measures each twice a second apart and names what is wrong:

| Fault | Meaning |
|---|---|
| `gone` | The model is no longer in the simulation |
| `fell` | It is lower than its ground allows |
| `moved` | It slid or rolled more than 0.5 m sideways |
| `tilted` | It leans more than 4 degrees from how it was set down |
| `moving` | It is not at rest: faster than 0.05 m/s |
| `shifted` | A fixed obstacle that is not where the scene put it |

The test also fails when fewer than half of the bodies came down at all,
because then physics is not running and nothing was tested.

| Case | Scene | Bodies |
|---|---|---|
| `EveryModelSettles` | The gallery: every model, each with an astronaut | 58 |
| `BasePhase1Settles` | The base in Phase 1, on the terrain | 13 |
| `BasePhase2Settles` | The base in Phase 2 | 31, and two landing pads |
| `BasePhase3Settles` | The base in Phase 3, on the terrain | 45, and two landing pads |
| `BodyThatFallsThroughFound` | Phase 1 with the collision of the PROMISE rover switched off | must report `fell:Promise` and nothing else |

The limits are in `data/physics.json` (`settle`); the builder writes them into
each test scene, because a test that runs on the simulation's clock may not
read the twin's files.

## What is not modelled

- Nothing drives, flies or lands under its own power. The rovers are bodies on
  wheels that do not turn.
- No joints: legs, arms, masts and solar wings are rigid with their body.
- Regolith does not give way. The ground is hard, with one friction for all.
- No propellant, no cargo that shifts, no crew inside.
- The models are not instances of one shape: 47 items are 47 bodies with their
  own solids. Phase 3 runs at full speed on a laptop; a base ten times larger
  would need instancing.
