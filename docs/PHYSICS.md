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
| The test in the simulator | `sim/scripts/tests/settle.rhai`, `drive.rhai` and `panel_drive.rhai`, nine cases in `twin.toml` |
| The wheeled vehicles | `tools/build/rovers.py`; `sim/components/drivable/`; the scene made for driving, `sim/scenes/drive.usda` |
| The vehicles: wheels, springs, motors | `tools/build/rovers.py`, by the rules of `data/physics.json`, `vehicles` |
| The drive test | `sim/scripts/tests/drive.rhai`, three cases in `twin.toml` |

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

Every terrain says `lunco:layer:colliderRing = true`: LunCoSim then makes
collision ground only round the bodies of a scene. The map of the whole pole
has no body, so nothing is made for it. Said `false`, LunCoSim makes one
collision surface of the whole map each time the scene opens: for the 2001 by
2001 heights of the 400 km map that took 51 seconds before the scene
appeared, and with the ring it takes half a second.

The gallery and the line of landers stand on a flat floor with a
`PhysicsScene` of 1.62 m/s². The scenes on terrain take gravity from the
Moon as LunCoSim models it, which at the pole is the same to three figures.

## Vehicles

Eight models have wheels and a drive: the two terrain vehicles, the
pressurised rover, VIPER, PROMISE, FLIP, the IPEx excavator and the utility
vehicle. A record says so with `physics.drive`, which also gives its top
speed. For each the builder makes a vehicle that LunCoSim can drive.

### What is LunCoSim's and what is the twin's

The vehicle is put together from LunCoSim's own parts
(`lunco://components/mobility/`), wired the way LunCoSim wires its own rovers.
LunCoSim owns every equation; the twin only says where the parts go and how
large they are.

| Part | LunCoSim's | The twin sets |
|---|---|---|
| The body | A rigid body like every other model | The model without its wheels: its solids, and the record's mass less the wheels |
| A wheel (`Wheel_FL` ...) | `wheel.usda`, `suspensions/standard.usda` and a tyre (`cleated` if the model draws cleats, else `regolith`). The wheel is a ray, not a shape: LunCoSim casts it down, pushes the body up with the spring and along with the tyre's grip | Place and radius, from the model's own wheel; the wheel's meshes as its picture; mass, spring, damper, tyre and brake by the rules below |
| Motor, gear, shaft (`Motor_FL` ...) | `motor.usda`, `torque.usda`, `gearbox.usda`, `avian_shaft.usda`: a DC motor with a current limit, a reduction gear with losses | Stall torque, current limit, gear ratio and the gear's rating |
| Power (`PowerSource`) | `ideal_voltage_source.usda`, 28 V without limit | Nothing. No battery runs down |
| The drive law | `drive_laws/modelica_skid.usda`: throttle and steer become a demand for the left and for the right wheels. Every vehicle steers like a tank, also the ones whose real wheels turn | Nothing |
| The controls (`Controls`) | `control_profiles.usda`, `RoverControls`: the same keys as LunCoSim's rovers | Nothing |

LunCoSim's picture of a wheel (a plain cylinder), of its strut and of the
motor and gear are switched off; the model's own wheels are drawn.

### The numbers

The wheels' places and sizes are the model's, and the model's are the
record's. The mass is the record's `physics.mass_kg`. The top speed is
published for four (`specs.speed_kmh`: 10 km/h and 14.5 km/h for the terrain
vehicles, 3.5 km/h for the pressurised rover, 1.08 km/h for IPEx) and assumed
for four (`physics.drive.speed_kmh`, each with its reason: VIPER and PROMISE
0.72 km/h, FLIP 3.6 km/h, the utility vehicle 5 km/h).

No maker publishes a spring rate or a motor torque. Every other number follows
from mass, wheel radius and top speed by a rule of `data/physics.json`,
`vehicles`, and all the rules are assumed. Most keep the proportions of
LunCoSim's own 1000 kg rover, so that a 30 kg and a 15 t vehicle behave like
it at their own size.

| Number | Rule | From |
|---|---|---|
| Mass of a wheel with its motor and gear | 3.7 % of the vehicle; the body has the rest | LunCoSim's rover: 37 kg of 1000 |
| Spring | Gives way by 12 % of the wheel's radius under the wheel's share of the weight | The twin: 3 to 9 cm |
| Damper | Half of what would stop the bounce at once | LunCoSim's rover |
| Strut | 1.75 radii long, 0.5 radius of travel | LunCoSim's rover |
| Where the wheel is put | Below its drawn place by what its own spring gives way, so that the loaded vehicle stands exactly as drawn | Follows |
| Gear ratio | The motor's 2400 rad/s is the vehicle's top speed | LunCoSim's motor |
| Motor | All motors together push with the vehicle's lunar weight at standstill; a current limit halves that | The twin: enough for any slope the tyres can climb |
| Gear | 85 % efficient, rated at 2.6 times the wheel's stall torque | LunCoSim's rover |
| Tyre | Rated at the wheel's load; stiffness 20 loads along and 2.9 loads per radian across | LunCoSim's rover |
| Brake | 9.4 times load times radius: more than the tyre can grip | LunCoSim's rover |
| Bearing drag | 3.3 % of the load at top speed | LunCoSim's rover |
| Inertia of the axle | The wheel as a disc, or more if the motor needs it (below) | Follows |

Two things the rules had to give way to:

- LunCoSim holds a motor's torque for one step of 1/60 s. A geared motor
  resists a change of speed strongly, and a light wheel then overshoots:
  VIPER's wheels spun up and down until its gear's rating failed and LunCoSim
  stopped the scene. The axle's inertia is therefore at least the motor's
  resistance times two steps (`spin_step_share`). For the slow rovers that is
  more than the wheel alone, as it is in a real geared drive.
- LunCoSim accepts no wheel inertia above 50 kg m², no bearing drag above 50,
  no brake above 5000 N m and no tyre stiffness above 30,000 N
  (`luncosim_limits`). The 15 t pressurised rover asks for more in all four
  and takes the limit. It still drives and stops as the test asks.

### Parked

A vehicle that nobody drives holds its brake: the component says
`inputs:brake = 1`, and LunCoSim's brake then cancels gravity along the
ground at each wheel. Driving releases it.

That brake does not hold every vehicle. In each step it takes away the whole
speed of each wheel's place on the ground, as if the vehicle's mass sat there.
But a push at the ground also turns the vehicle about its centre of mass, a
height h above. The speed at the ground then changes by 1 + m h² / I of what
was asked (m the mass, I the moment of inertia about the axis along or across
the vehicle) and comes back with the other sign, m h² / I as large. Where
that is above 1 it grows from step to step: the vehicle rocks a hundredth of
a degree thirty times a second, its tyres at their limit, and on a slope it
creeps. Only a vehicle whose centre of mass is lower than its radius of
gyration holds.

| Vehicle | m h² / I, roll | pitch | Parked for a minute on a slope of 5° |
|---|---|---|---|
| IPEx excavator | 0.66 | 0.16 | 1 cm |
| PROMISE | 0.94 | 0.98 | 12 cm |
| Pegasus terrain vehicle | 1.17 | 0.54 | 12 cm |
| Pressurised rover | 1.36 | 0.98 | 16 cm |
| Terrain vehicle (CLV-1) | 1.40 | 0.39 | 20 cm |
| Utility vehicle | 1.90 | 0.56 | 40 cm |
| VIPER | 1.94 | 1.88 | 37 cm |
| FLIP | 2.08 | 1.62 | 54 cm |

(Measured on the floor of the drive test with gravity tipped by 5 degrees,
down a diagonal of the vehicle. On the level floor the excavator does not
move at all; the utility vehicle still wanders 4.5 cm in its first 6 s.) Even the
excavator is not quite still: the brake has no stick, it only answers the
speed it sees. Where the base parks its two excavators one creeps 0.3 to
0.5 cm a minute, on 5.4°, and the other 0.02 cm, on 0.2°.

A base whose rovers slide a metre in five minutes is worse than one whose
rovers do not drive. So the rule is (`brake_holds_below`, 0.9): the vehicle is the
record's component only if both numbers are below it. That is the IPEx
excavator. The other seven keep the plain body of the sections above in
`sim/components/<id>.usda`, which the base and the gallery use, and their
vehicle is written beside it, `sim/components/drivable/<id>.usda`. The drive
test drives all eight. This is a limit of LunCoSim's brake and not of the
vehicles: when it is fixed, raising `brake_holds_below` makes the vehicles the
components, and `tools/check_physics.py` then tells which files to rebuild.

### Driving one

Open the **Drive** view from the panel (`sim/scenes/drive.usda`). The eight
vehicles stand in a row on the ground of the ridge, 220 m west of where the
habitats are built, and the panel has a button for each. A press puts you at
the wheel:

| Key | Does |
|---|---|
| W, S | Forward, back |
| A, D | Turn left, right |
| Space | Brake |
| Right mouse button | Look round |
| G | Let go of the vehicle |

These are LunCoSim's keys for every rover; if you changed them in LunCoSim's
settings, yours apply. "Fly freely" gives the camera back and lets go of the
vehicle. LunCoSim sends the keys to the vehicle's `throttle`, `steer` and
`brake` through its `Controls`.

Taking the controls releases the parking brake. Letting go of the keys does
not put it back, and neither does giving up control with G: a vehicle that
somebody drove stands on its motors' drag alone until Space is held or a
script brakes it. That is LunCoSim's way with every rover. The panel's "Fly
freely", and a press on another vehicle's button, do put the brake back on
the vehicle that is left.

The place is the study's choice (`data/base.json`, `drive_yard`): a strip
that slopes less than 2.7 degrees and faces the low Sun. Because of the brake
described above the vehicles do not stand still there. Parked for a minute
on more level ground (0.7 degrees) FLIP moved 64 cm, VIPER 58 cm, the utility
vehicle 54 cm, the terrain vehicle 25 cm, the pressurised rover 21 cm,
Pegasus 13 cm, PROMISE 6 cm and the excavator not at all.

In the base scenes only the two excavators of Phases 2 and 3 can be driven,
at the landing zone; the panel has a button for each there too. The
flat floor of the drive test, `sim/scenes/tests/drive.usda`, has all eight
too; its script drives them for the first 52 seconds.

From a script, `drive(vehicle, throttle, steer)` with both from -1 to 1 and
`brake(vehicle)`, as `sim/scripts/tests/drive.rhai` does. A script that runs
with the simulation must name the vehicles in its `simulation_dependencies`.

### Not modelled

- Steering. All eight steer by driving their sides at different speeds.
- Batteries, heat, dust, wheel sinkage, slip that digs in. The ground is hard.
- Rocker arms and bogies: every wheel has its own straight spring.
- The pressurised rover's wheel inertia, drag, brake and tyre stiffness are
  LunCoSim's largest, below what its 15 t ask for.
- A vehicle that rolls downhill faster than about three times its top speed
  overloads its gear, and LunCoSim stops the scene with a fault. The motors
  brake long before that on any slope the tyres hold; it was not tried.

## The tests

`python3 tools/check_physics.py` needs only Python. It also compares each
saved component with what the builder makes from the record now (mass, centre
of mass, moments, the number of corners), so a data change without a rebuild
is found. `--self-test` puts thirteen faults in on purpose and fails unless
each is named: solids lifted off the ground, a solid wider than the model, a
dent, only the feet colliding, a centre of mass behind the heels, no mass, a
body said to be fixed, a stale file; and for a vehicle a wheel off the ground,
wheels in one line, wheels that lost mass, a vehicle the brake does not hold
made the component, a stale vehicle file.

Of a vehicle the check asks that every wheel reaches the model's lowest point,
that solids and wheels together cover the model, that body and wheels weigh
what the record says, that it stays upright over the outline its wheels stand
on, and that it holds its brake.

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

`sim/scripts/tests/drive.rhai` drives the vehicles on a flat floor, all at
once, as a person at the controls would: 6 s parked, 10 s full throttle, brake,
6 s full throttle back, brake, 6 s full steering to the right on the spot,
brake. The times and limits are `data/physics.json`, `drive_test`.

| Fault | Meaning |
|---|---|
| `gone` | The vehicle is not in the simulation |
| `refused` | LunCoSim did not take a command for it |
| `wheels` | LunCoSim did not make all of its wheels |
| `height` | Parked, its lowest point is more than 2 cm above or below the floor |
| `creeps` | It moved more than 3 cm while parked. Asked only of a vehicle the brake is to hold |
| `stuck` | It covered less than half of its top speed times the time |
| `runaway` | It covered more than 1.2 times that |
| `veers` | Without steering it left its line by more than a quarter of the way |
| `noreverse` | Backwards it made less than half its forward pace |
| `noturn` | It turned less than 10 degrees to the right |
| `tipped` | It leaned more than 10 degrees, or left the floor |
| `rolls` | Braked for 8 s, it still moves faster than 0.05 m/s |

| Case | Scene | Must report |
|---|---|---|
| `VehiclesDrive` | The eight vehicles on a flat floor | nothing |
| `VehiclesDriveOnTerrain` | The eight vehicles in the Drive view, on the ground of the ridge | nothing |

`sim/scripts/tests/panel_drive.rhai` (case `PanelDrives`) uses the Drive view as a person does: it presses the
panel's button of the excavator, holds "forward" as the W key does, and presses "Fly freely". The panel must offer
the eight vehicles the scene lists, name the one that is driven, the excavator must cover at least 0.6 m, and after
it is let go it must come to rest.
| `VehicleWithoutPowerFound` | The same, VIPER's motors without voltage | `stuck:Viper` and nothing else |

What the eight did in the test:

| Vehicle | Top speed | Parked 6 s, it moved | Forward in 10 s | Back in 6 s | Turned in 6 s | Leaned at most |
|---|---|---|---|---|---|---|
| Terrain vehicle (CLV-1) | 2.78 m/s | 0.4 cm | 19.9 m, 72 % of top speed | 10.2 m | 190° | 1.1° |
| Pegasus terrain vehicle | 4.03 m/s | 0.0 cm | 24.8 m, 62 % of top speed | 11.8 m | 254° | 1.4° |
| Pressurised rover | 0.97 m/s | 0.0 cm | 8.7 m, 89 % of top speed | 4.9 m | 76° | 2.3° |
| VIPER | 0.20 m/s | 2.5 cm | 1.9 m, 94 % of top speed | 1.1 m | 65° | 1.3° |
| PROMISE | 0.20 m/s | 0.0 cm | 1.9 m, 94 % of top speed | 1.1 m | 41° | 0.7° |
| FLIP | 1.00 m/s | 0.7 cm | 8.8 m, 88 % of top speed | 4.9 m | 204° | 2.5° |
| IPEx excavator | 0.30 m/s | 0.0 cm | 2.8 m, 93 % of top speed | 1.6 m | 169° | 1.6° |
| Utility vehicle | 1.39 m/s | 4.5 cm | 11.9 m, 85 % of top speed | 6.4 m | 133° | 1.2° |

On the terrain there is no floor to measure a height against: each vehicle must come to rest no higher than the scene
set it down and at most 25 cm below the plane it was seated on, and how far it rises or sinks while driving is not
judged. The eight ended within 6 mm of their seat; the fastest, Pegasus, went 26 m in its 10 s and climbed or dropped
2.4 m on the way; none leaned more than 6.7 degrees.

On the floor all stood within a hundredth of a millimetre of the height they are drawn at, and none was faster than 1 cm/s at the
end of a braking. The two terrain vehicles are still gathering speed after 10 s: their motors are sized for the
Moon's weight, not for a quick start.

## What is not modelled

- Nothing flies or lands under its own power. All eight wheeled models drive
  in the Drive view. Where the base parks them only the IPEx excavator is a
  vehicle; the other seven are bodies there, on wheels that do not turn
  ("Vehicles" above says why).
- No joints: legs, arms, masts and solar wings are rigid with their body. A
  vehicle's wheels are held by LunCoSim's springs, not by joints.
- Regolith does not give way. The ground is hard, with one friction for all.
- No propellant, no cargo that shifts, no crew inside.
- The models are not instances of one shape: 47 items are 47 bodies with their
  own solids. Phase 3 runs at full speed on a laptop; a base ten times larger
  would need instancing.
