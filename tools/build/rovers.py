"""The wheeled vehicles: a model that drives, built from LunCoSim's mobility components.

A record of data/hardware/surface.json whose `physics` has a `drive` block can
drive. Its vehicle is an assembly that LunCoSim's vehicle code admits:

    the root            the body: the model without its wheels, with the mass that is left
                        when the wheels are taken off, and the standard rover controls
    Wheel_FL, ...       one prim per wheel: LunCoSim's wheel, a suspension and a tyre
                        (lunco://components/mobility/), at the place and size the model's
                        builder gave the wheel; the wheel's own meshes are its picture
    Motor_FL, ...       a motor, a reduction gear and a shaft per wheel, fed by one ideal
                        28 V source: LunCoSim's parts, sized here for this vehicle
    the drive law       LunCoSim's skid-steer law: throttle and steer become a demand for
                        the left and for the right wheels

LunCoSim owns every equation (motor, gear, tyre, suspension, the drive law) and
the defaults of its parts. This module sets only what depends on the vehicle:
where its wheels are and how large (from the model), and numbers that follow
from its mass, its wheel size and its top speed by the rules of
data/physics.json, `vehicles`. docs/PHYSICS.md lists them.

A vehicle that is parked holds its brake. LunCoSim's brake holds a vehicle on
a slope only if its centre of mass is low against its width and length (the
rule `brake_holds_below`, and docs/PHYSICS.md for the reason). The component of
a record, sim/components/<id>.usda, is a vehicle only if the brake holds it:
the base parks its vehicles on slopes. A record that drives but does not hold
keeps its plain body there, and its vehicle is written beside it,
sim/components/drivable/<id>.usda, for the drive test and for whoever wants to
drive it on level ground.

    drivable(record)          whether the record has a drive
    plan(record, model)       every number of the vehicle, as a dict (the checks read it too)
    assembly(record, model)   the parts of the vehicle: see hardware_surface.component
    DRIVABLE                  where the vehicle of a record that does not hold is written
"""
import math
from .usd import Mesh, num, prim, vec
from . import physics

LIB = "lunco://components/mobility"

def rules():
    return physics.settings()["vehicles"]

DRIVABLE = "sim/components/drivable"

def drivable(record):
    return isinstance(record.get("physics", {}).get("drive"), dict)

def speed(record):
    """The top speed in m/s: the published one (`specs.speed_kmh`) or the one the record assumes."""
    d = record["physics"]["drive"]
    return (d["speed_kmh"] if "speed_kmh" in d else record["specs"]["speed_kmh"]) / 3.6

# ---------------------------------------------------------------- the model's wheels
def names(wheels):
    """A name for each wheel from where it is: F, M or R for its row from the front (-Z), L (-X) or R (+X)
    for its side. The index LunCoSim numbers the wheels by runs along the rows, left before right."""
    rows = sorted({round(w["c"][2], 3) for w in wheels})
    letter = {0: "F", len(rows) - 1: "R"}
    out = []
    for w in wheels:
        row = rows.index(round(w["c"][2], 3)); side = "L" if w["c"][0] < 0 else "R"
        out.append((letter.get(row, "M" if len(rows) == 3 else f"M{row}") + side, 2 * row + (side == "R")))
    return out

def split(model):
    """The model's meshes without its wheels, and each wheel's meshes about its own centre:
    ([(look, smooth, Mesh)], [[(look, smooth, Mesh)] per wheel])."""
    body, wheels = [], [[] for _ in model.wheels]
    for (look, smooth), mesh in sorted(model.parts.items()):
        rest = Mesh(); parts = {}
        owner = {}                                              # first point of a piece -> its role
        starts = sorted((first, count, role) for first, count, role in mesh.g)
        def piece_of(i):
            lo, hi = 0, len(starts) - 1
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if starts[mid][0] <= i: lo = mid
                else: hi = mid - 1
            return lo
        faces = {}
        for f in mesh.f: faces.setdefault(piece_of(f[0]), []).append(f)
        for k, (first, count, role) in enumerate(starts):
            pts = mesh.p[first:first + count]; fs = [[i - first for i in f] for f in faces.get(k, [])]
            if role.startswith("wheel"):
                n = int(role[5:]); c = model.wheels[n]["c"]
                parts.setdefault(n, Mesh()).add([(p[0] - c[0], p[1] - c[1], p[2] - c[2]) for p in pts], fs)
            else:
                rest.add(pts, fs); rest.g[-1][2] = role
        if rest.p: body.append((look, smooth, rest))
        for n, sub in parts.items(): wheels[n].append((look, smooth, sub))
    return body, wheels

# ---------------------------------------------------------------- the numbers
def _solve3(a, b):
    """Solve a 3 by 3 linear system."""
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(3):
        k = max(range(i, 3), key=lambda r: abs(m[r][i])); m[i], m[k] = m[k], m[i]
        for r in range(3):
            if r != i:
                f = m[r][i] / m[i][i]; m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][3] / m[i][i] for i in range(3)]

def plan(record, model):
    """Every number of the vehicle. The wheels come from the model, the mass and the top speed from the
    record, the rest from the rules of data/physics.json (`vehicles`), each of which says where it is from."""
    k, g = rules(), physics.settings()["gravity"]["flat_scenes_m_s2"]
    mass, n = record["physics"]["mass_kg"], len(model.wheels)
    low = min(p[1] for p in model.points())
    body_meshes, wheel_meshes = split(model)
    solids = physics.Solids.of([(look + ("Round" if smooth else ""), mesh) for look, smooth, mesh in body_meshes])
    wheel_mass = k["wheel_mass_share"] * mass                          # a wheel with its motor and gear
    body_mass = mass - n * wheel_mass
    body = solids.properties(body_mass)
    # the centre of mass of the whole vehicle, over the ground: where the wheels' loads come from
    com = [(body["com"][i] * body_mass + sum(w["c"][i] for w in model.wheels) * wheel_mass) / mass for i in range(3)]
    weight = mass * g; load = weight / n
    # the load on each wheel when the vehicle stands level: the loads that are as equal as the place of
    # the centre of mass allows (a plane of loads over the wheels' places)
    xs = [w["c"][0] for w in model.wheels]; zs = [w["c"][2] for w in model.wheels]
    a = [[n, sum(xs), sum(zs)], [sum(xs), sum(x * x for x in xs), sum(x * z for x, z in zip(xs, zs))],
         [sum(zs), sum(x * z for x, z in zip(xs, zs)), sum(z * z for z in zs)]]
    p = _solve3(a, [weight, weight * com[0], weight * com[2]])
    loads = [p[0] + p[1] * x + p[2] * z for x, z in zip(xs, zs)]
    radius = sum(w["c"][1] - low for w in model.wheels) / n          # to the tips of the cleats: what it rolls on
    width = sum(w["w"] for w in model.wheels) / n
    sag = k["sag_share_of_radius"] * radius; spring = load / sag
    top = speed(record); turn = top / radius                           # the wheel's speed at the top speed, rad/s
    ratio = k["motor_no_load_rad_s"] / turn
    wheel_stall = k["stall_thrust_share_of_weight"] * weight * radius / n
    stall = wheel_stall / (ratio * k["gear_efficiency"])
    # How fast the motor's torque at the wheel falls as the wheel speeds up, N m s/rad, on the side where the wheel
    # drives the motor (the steeper one). LunCoSim holds the motor's torque for one step: an axle whose inertia is
    # small against this slope times the step overshoots, and the wheel spins up and down instead of settling.
    drive_slope = wheel_stall / (k["gear_efficiency"] ** 2 * turn)
    stall_current = stall * k["motor_no_load_rad_s"] / k["bus_v"]
    limit = k["current_limit_share_of_stall"] * stall_current
    wheels = []
    for (name, index), w, f, drawn in zip(names(model.wheels), model.wheels, loads, wheel_meshes):
        c = w["c"]
        wheels.append({"name": name, "index": index, "side": "left" if c[0] < 0 else "right", "load_n": f, "hub": c,
                       # the wheel's prim is the axle when the spring carries nothing; under its load the body
                       # comes down by load / spring, so the prim is put that much below the drawn hub
                       "at": (c[0], c[1] - f / spring, c[2]), "meshes": drawn, "cleats": w["grousers"] > 0})
    out = {
        "mass_kg": mass, "body_mass_kg": body_mass, "body": body, "solids": solids, "com": com, "low": low, "meshes": body_meshes,
        "wheels": sorted(wheels, key=lambda w: w["index"]), "speed_m_s": top,
        "wheel": {"radius_m": radius, "width_m": width, "mass_kg": wheel_mass, "moi_kg_m2": max(0.5 * wheel_mass * radius ** 2, drive_slope * k["step_s"] / k["spin_step_share"]),
                  "damping_n_m_s": k["rolling_drag_share_of_load"] * load * radius / turn,
                  "brake_n_m": k["brake_torque_loads"] * load * radius, "load_n": load},
        "tire": {"rest_load_n": load, "longitudinal_n": k["tire_longitudinal_stiffness_loads"] * load,
                 "lateral_n_rad": k["tire_lateral_stiffness_loads"] * load},
        "suspension": {"sag_m": sag, "spring_n_m": spring, "damper_n_s_m": k["damping_ratio"] * 2 * math.sqrt(spring * load / g),
                       "rest_length_m": k["rest_length_radii"] * radius, "travel_m": k["travel_radii"] * radius},
        "motor": {"stall_n_m": stall, "no_load_rad_s": k["motor_no_load_rad_s"], "current_limit_a": limit, "rated_w": k["bus_v"] * limit / 2},
        "gear": {"ratio": ratio, "efficiency": k["gear_efficiency"], "rating_n_m": k["torque_rating_margin"] * wheel_stall},
        "limited": [],
    }
    # Whether LunCoSim's brake holds it. The brake takes away, in one step, the speed of each wheel's place on the
    # ground as if the vehicle were a point of its mass there. A push at the ground also turns the vehicle about its
    # centre of mass, a height h above: the speed there changes by (1 + m h^2 / I) of what was asked, and comes back
    # with the other sign, m h^2 / I as large. Above 1 it grows from step to step, and the vehicle rocks and creeps.
    inertia = list(body["inertia"])
    for at, m in [(body["com"], body_mass)] + [(w["at"], wheel_mass) for w in wheels]:
        d = [at[i] - com[i] for i in range(3)]
        inertia = [inertia[0] + m * (d[1] ** 2 + d[2] ** 2), inertia[1] + m * (d[0] ** 2 + d[2] ** 2), inertia[2] + m * (d[0] ** 2 + d[1] ** 2)]
    h = com[1] - low
    lever = {"roll": mass * h * h / inertia[2], "pitch": mass * h * h / inertia[0]}
    out["hold"] = {"height_m": h, "inertia": inertia, **lever, "holds": max(lever.values()) < k["brake_holds_below"]}
    # LunCoSim's wheel reader refuses a value above its schema's largest: such a number takes the limit
    top = k["luncosim_limits"]
    for part, key, limit in (("wheel", "moi_kg_m2", "moi_kg_m2"), ("wheel", "damping_n_m_s", "damping_n_m_s"), ("wheel", "brake_n_m", "brake_n_m"),
                             ("tire", "longitudinal_n", "tire_longitudinal_n"), ("suspension", "spring_n_m", "spring_n_m"), ("suspension", "damper_n_s_m", "damper_n_s_m")):
        if out[part][key] > top[limit]:
            out["limited"].append((f"{part}.{key}", out[part][key], top[limit])); out[part][key] = float(top[limit])
    return out

# ---------------------------------------------------------------- the component
def f(v):
    """A float as USD text, to six significant figures (usd.num rounds to five decimals, too few for a small wheel)."""
    return repr(float(f"{float(v):.6g}"))

def _wheel(path, w, p, looks):
    wh, t, s = p["wheel"], p["tire"], p["suspension"]
    body = ('uniform token purpose = "proxy"\nuniform token proxyVisibility = "invisible"\n'      # LunCoSim's plain cylinder is not drawn
            f"double radius = {f(wh['radius_m'])}\ndouble height = {f(wh['width_m'])}\n"
            f"double3 xformOp:translate = {vec(w['at'])}\nuniform token[] xformOpOrder = [\"xformOp:translate\"]\n"
            f"int physxVehicleWheelAttachment:index = {w['index']}\n"
            f"float physxVehicleWheel:radius = {f(wh['radius_m'])}\nfloat physxVehicleWheel:width = {f(wh['width_m'])}\n"
            f"float physxVehicleWheel:mass = {f(wh['mass_kg'])}\nfloat physxVehicleWheel:moi = {f(wh['moi_kg_m2'])}\n"
            f"float physxVehicleWheel:dampingRate = {f(wh['damping_n_m_s'])}\nfloat physxVehicleWheel:maxBrakeTorque = {f(wh['brake_n_m'])}\n"
            f"float lunco:suspension:restLength = {f(s['rest_length_m'])}\nfloat physxVehicleSuspension:travelDistance = {f(s['travel_m'])}\n"
            f"float physxVehicleSuspension:springStrength = {f(s['spring_n_m'])}\nfloat physxVehicleSuspension:springDamperRate = {f(s['damper_n_s_m'])}\n"
            f"float physxVehicleTire:restLoad = {f(t['rest_load_n'])}\nfloat physxVehicleTire:longitudinalStiffness = {f(t['longitudinal_n'])}\n"
            f"float2 physxVehicleTire:lateralStiffnessGraph = (1.0, {f(t['lateral_n_rad'])})\n"
            f"custom double moonbase:load_n = {f(w['load_n'])}\n"
            f"double inputs:drive\ndouble inputs:drive.connect = <{path}/Shaft_{w['name']}.outputs:torque>\n")
    for part in ("SuspensionCasing", "SuspensionPiston", "SuspensionSpring"):                      # LunCoSim's strut is not drawn: the model has its own arms
        body += f'over "{part}" (\n    active = false\n)\n{{\n}}\n'
    drawn = "".join(mesh.usd(look + ("Round" if smooth else ""), f"{looks}/{look}", smooth) for look, smooth, mesh in w["meshes"])
    body += prim("Xform", "Render", 'uniform token purpose = "render"\nuniform token renderVisibility = "visible"\n' + drawn, ["VisibilityAPI"])
    return prim("Cylinder", f"Wheel_{w['name']}", body, ["PhysxVehicleWheelAttachmentAPI", "PhysxVehicleWheelAPI", "VisibilityAPI"],
                refs=f"[@{LIB}/wheel.usda@</Wheel>, @{LIB}/suspensions/standard.usda@</Suspension>]",
                meta=['variants = {\n    string tire = "%s"\n}' % ("cleated" if w["cleats"] else "regolith")])

def _drive(path, w, p):
    """The motor, the reduction gear and the shaft of one wheel, wired as LunCoSim's own rovers wire them."""
    m, g, n = p["motor"], p["gear"], w["name"]; at = f"double3 xformOp:translate = {vec(w['hub'])}\nuniform token[] xformOpOrder = [\"xformOp:translate\"]\n"
    out = prim("Xform", f"Motor_{n}", at +
        f"double inputs:stall_torque = {f(m['stall_n_m'])}\ndouble inputs:rated_power = {f(m['rated_w'])}\n"
        f"custom double inputs:winding_current_limit = {f(m['current_limit_a'])}\n"
        f"double inputs:demand\ndouble inputs:demand.connect = <{path}.outputs:drive_{w['side']}>\n"
        f"custom token connectors:p\ntoken connectors:p.connect = <{path}/PowerSource.connectors:p>\n"
        f"double inputs:speed\ndouble inputs:speed.connect = <{path}/Gearbox_{n}.outputs:speed_a>\n"
        + HIDDEN % "Body", refs=f"@{LIB}/motor.usda@</Motor>")
    out += prim("Xform", f"TorqueSource_{n}",
        f"double inputs:tau_ref\ndouble inputs:tau_ref.connect = <{path}/Motor_{n}.outputs:shaft_torque>\n"
        f"custom token connectors:flange\ntoken connectors:flange.connect = <{path}/Gearbox_{n}.connectors:flange_a>\n", refs=f"@{LIB}/torque.usda@</Torque>")
    out += prim("Xform", f"Gearbox_{n}", at +
        f"double inputs:ratio = {f(g['ratio'])}\ndouble inputs:eta = {f(g['efficiency'])}\ndouble inputs:max_output_torque = {f(g['rating_n_m'])}\n"
        f"custom token connectors:flange_a\ntoken connectors:flange_a.connect = <{path}/TorqueSource_{n}.connectors:flange>\n"
        f"custom token connectors:flange_b\ntoken connectors:flange_b.connect = <{path}/Shaft_{n}.connectors:flange>\n"
        + HIDDEN % "Housing", refs=f"@{LIB}/gearbox.usda@</Gearbox>")
    out += prim("Xform", f"Shaft_{n}", f"double inputs:speed\ndouble inputs:speed.connect = <{path}.inputs:shaft_speed_{n}>\n", refs=f"@{LIB}/avian_shaft.usda@</AvianShaft>")
    return out

# LunCoSim draws a motor and a gear as grey cans. They sit inside the wheel's hub here, so they are switched off.
HIDDEN = 'over "%s" (\n    active = false\n)\n{\n}\n'

def assembly(record, model, path, p=None):
    """(api schemas, lines for the prim's head, attributes, child prims before the meshes, the drawn meshes of the
    body, child prims after the meshes, the plan) of a vehicle's component."""
    p = p or plan(record, model); ph = record["physics"]; looks = f"{path}/Looks"; ws = p["wheels"]
    parts = [f"<{path}/PowerSource>"] + [f"<{path}/{kind}_{w['name']}>" for kind in ("Motor", "TorqueSource", "Gearbox", "Shaft") for w in ws]
    attrs = (f"rel material:binding:physics = <{path}/Physics/Contact>\n"
             'custom string moonbase:physics = "body"\n'
             'custom string moonbase:drive = "skid"\n'
             f"custom double moonbase:mass_kg = {f(p['mass_kg'])}\n"
             f"custom double moonbase:speed_m_s = {f(p['speed_m_s'])}\n"
             f"custom int moonbase:wheels = {len(ws)}\n"
             f"custom bool moonbase:parks = {'true' if p['hold']['holds'] else 'false'}\n"      # whether the brake holds it on a slope
             f"float physics:mass = {num(p['body_mass_kg'])}\n"
             f"point3f physics:centerOfMass = {vec(p['body']['com'])}\n"
             f"float3 physics:diagonalInertia = {vec(p['body']['inertia'])}\n"
             f"custom bool moonbase:massAssumed = {'true' if ph.get('assumed') else 'false'}\n"
             'uniform token lunco:steeringGeometry = "differential"\n'
             "float physxRigidBody:linearDamping = 0.0\nfloat physxRigidBody:angularDamping = 0.05\n"
             "double inputs:brake = 1.0\n"                      # parked: the brake holds until somebody drives
             "double outputs:drive_left = 0.0\ndouble outputs:drive_right = 0.0\ndouble outputs:brake = 0.0\n"
             'uniform token collection:components:expansionRule = "explicitOnly"\n'
             "rel collection:components:includes\n"
             f"prepend rel collection:components:includes = [{', '.join(parts)}]\n"
             + "".join(f"double inputs:drive_{s}\ndouble inputs:drive_{s}.connect = <{path}.outputs:drive_{s}>\n" for s in ("left", "right"))
             + "".join(f"double inputs:shaft_speed_{w['name']}\ndouble inputs:shaft_speed_{w['name']}.connect = <{path}/Wheel_{w['name']}.outputs:shaft_speed>\n" for w in ws))
    after = prim("", "Controls", refs="@lunco://vessels/control_profiles.usda@</RoverControls>")
    after += prim("Xform", "PowerSource", refs="@lunco://components/power/ideal_voltage_source.usda@</IdealVoltageSource>")
    after += "".join(_drive(path, w, p) for w in ws) + "".join(_wheel(path, w, p, looks) for w in ws)
    api = ["PhysicsRigidBodyAPI", "PhysxRigidBodyAPI", "PhysicsMassAPI", "MaterialBindingAPI", "PhysxVehicleContextAPI", "CollectionAPI:components"]
    head = ['kind = "assembly"']
    drawn = "".join(mesh.usd(look + ("Round" if smooth else ""), f"{looks}/{look}", smooth) for look, smooth, mesh in p["meshes"])
    return api, head, attrs, physics.contact_material() + p["solids"].usd(), drawn, after, p
