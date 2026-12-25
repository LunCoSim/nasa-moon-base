#!/usr/bin/env python3
"""Check the physics of every model: its body, its mass and its collision shapes.

    tools/check_physics.py              every record of data/hardware/*.json
    tools/check_physics.py --self-test  put faults in on purpose and see that each is found

A model collides by a few convex solids made from the pieces of its meshes
(tools/build/physics.py). For every record this check makes them again and asks:

  - is each solid convex, and do the solids stay inside what is drawn;
  - do they reach the ground the model stands on, and cover most of its width, length and height;
  - is the mass the record's `physics.mass_kg`, and are the moments of inertia those of a real body;
  - is the centre of mass inside the shapes and over the outline the model stands on, far enough
    that it stays upright on a slope (`MIN_TIP_DEG`);
  - is the saved component what the builder makes from the record now: the same body, mass,
    centre of mass, moments of inertia and shapes. A file that differs is stale: run tools/build.sh.

A record whose physics says `static` (the landing pad) must be no body at all:
its meshes are the fixed obstacle.

A record that drives (tools/build/rovers.py) has a vehicle: the body without
the wheels is the rigid body, and the wheels are LunCoSim's. Of a vehicle the
check asks the same, with these differences: the body's solids need not reach
the ground but every wheel must, to the model's lowest point; the solids and
the wheels together must cover the model; the body's mass and the wheels' must
add up to the record's; it must stay upright over the outline of the places
where its wheels touch; and it must hold its brake when nobody drives it. The
vehicle is the record's component only if LunCoSim's brake holds it on a slope
(rovers.py says when). Otherwise the component stays the plain body, checked as
every other, and the vehicle is the file beside it, shown as `<id> (drivable)`.

Exits 1 and names the model when one is off.
Needs only Python; LunCoSim is not used. docs/PHYSICS.md explains the method.
"""
import copy, json, math, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import hardware_landers as hl, hardware_surface as hs, physics, rovers

MIN_TIP_DEG = 8.0                 # every body must stay upright at least on this slope
REACH_M = 0.02                    # how far above the model's lowest point the lowest collision point may be
COVER = {"width": 0.85, "length": 0.80, "height": 0.55}   # share of the drawn size the solids must span
MOST_CORNERS = 1200               # corners of all solids of one model

POINTS = re.compile(r"point3f\[\] points = \[(.*?)\]\n"); TRIPLE = re.compile(r"\(([^()]*)\)")

def models():
    """[(record, bounds of what is drawn, solids or None, path of the component)] for every record."""
    out = []
    for r in hs.records():
        m = hs.model(r); out.append((r, m.bounds(), physics.solids_of(r, hs.meshes(m)), hs.ROOT / r["component"]))
    data = hl.records()
    for name, r in data.items():
        k = hl.kit(name, data); p = k.points()
        out.append((r, ([min(q[i] for q in p) for i in range(3)], [max(q[i] for q in p) for i in range(3)]), physics.solids_of(r, hl.meshes(k)), hl.ROOT / r["component"]))
    return out

def vehicles():
    """[(record, model, plan, the vehicle's file, whether that file is the record's component)] for every record that drives."""
    out = []
    for r in hs.records():
        if rovers.drivable(r):
            m = hs.model(r); plan = rovers.plan(r, m); own = plan["hold"]["holds"]
            out.append((r, m, plan, hs.ROOT / r["component"] if own else hs.ROOT / rovers.DRIVABLE / f"{r['id']}.usda", own))
    return out

def saved_vehicle(path):
    """What a saved vehicle says beyond `saved`: {"wheels": {name: {"at", "radius", "mass"}}, "brake", "vehicle"}."""
    text = Path(path).read_text(); wheels = {}
    for block in text.split('def Cylinder "Wheel_')[1:]:
        at = re.search(r"double3 xformOp:translate = \(([^()]*)\)", block)
        number = lambda name: (lambda m: float(m.group(1)) if m else None)(re.search(name + r" = ([-0-9.e]+)", block))
        wheels[block[:block.index('"')]] = {"at": tuple(float(c) for c in at.group(1).split(",")) if at else None,
                                            "radius": number("float physxVehicleWheel:radius"), "mass": number("float physxVehicleWheel:mass")}
    head = text[:text.index('def Scope "Looks"')] if 'def Scope "Looks"' in text else text
    brake = re.search(r"double inputs:brake = ([-0-9.e]+)", head)
    return {"wheels": wheels, "brake": float(brake.group(1)) if brake else None, "vehicle": "PhysxVehicleContextAPI" in head}

def outline(points):
    """The convex outline of points on the ground [(x, z)], counter-clockwise as `physics.stability` wants it."""
    pts = sorted(set(points))
    if len(pts) < 3: return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0: lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0: upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]

def check_vehicle(record, model, plan, file=None, own=True):
    """The faults of one vehicle as sentences, and a row of numbers for the table."""
    ph, out, solids = record["physics"], [], plan["solids"]
    if file and not Path(file).exists(): return [f"{Path(file).name}, its vehicle, is not there: run tools/build.sh"], None
    if not ph.get("mass_kg") or ph["mass_kg"] <= 0: return ["has no mass (physics.mass_kg)"], None
    if not solids.items: return ["has no collision solid"], None
    for name, mesh, _ in solids.items:
        if not physics.convex(mesh): out.append(f"solid {name} is not convex")
    pts = model.points(); vlo, vhi = [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]
    lo, hi = solids.bounds(); r, w = plan["wheel"]["radius_m"], plan["wheel"]["width_m"]
    for i, axis in enumerate("xyz"):
        if lo[i] < vlo[i] - 0.01 or hi[i] > vhi[i] + 0.01: out.append(f"a solid reaches outside what is drawn along {axis} ({lo[i]:.2f} to {hi[i]:.2f} m, drawn {vlo[i]:.2f} to {vhi[i]:.2f} m)")
    for wheel in plan["wheels"]:
        hub = wheel["hub"]; gap = hub[1] - r - vlo[1]
        if abs(gap) > REACH_M: out.append(f"wheel {wheel['name']} ends {abs(gap):.3f} m {'above' if gap > 0 else 'below'} the model's lowest point: the vehicle would stand that much too {'low' if gap > 0 else 'high'}")
        lo = [min(lo[0], hub[0] - w / 2), min(lo[1], hub[1] - r), min(lo[2], hub[2] - r)]; hi = [max(hi[0], hub[0] + w / 2), max(hi[1], hub[1] + r), max(hi[2], hub[2] + r)]
    for key, i in (("width", 0), ("height", 1), ("length", 2)):
        if hi[i] - lo[i] < COVER[key] * (vhi[i] - vlo[i]): out.append(f"the solids and the wheels span {hi[i] - lo[i]:.2f} m of the model's {key} of {vhi[i] - vlo[i]:.2f} m, less than {COVER[key]:.0%}")
    corners = len(solids.points()); n = len(plan["wheels"])
    if corners > MOST_CORNERS: out.append(f"{corners} corners in its solids, more than {MOST_CORNERS}")
    whole = plan["body_mass_kg"] + n * plan["wheel"]["mass_kg"]
    if abs(whole - ph["mass_kg"]) > 1e-6: out.append(f"the body and the wheels weigh {whole:.2f} kg together, the record says {ph['mass_kg']} kg")
    com, inertia = plan["com"], plan["body"]["inertia"]
    if any(not lo[i] - 1e-6 <= com[i] <= hi[i] + 1e-6 for i in range(3)): out.append(f"the centre of mass {tuple(round(c, 2) for c in com)} is outside its solids and wheels")
    if min(inertia) <= 0 or any(inertia[i] > inertia[(i + 1) % 3] + inertia[(i + 2) % 3] + 1e-6 for i in range(3)):
        out.append(f"moments of inertia {tuple(round(v, 1) for v in inertia)} are not those of a real body")
    edge = outline([(wheel["hub"][0], wheel["hub"][2]) for wheel in plan["wheels"]]); margin = 0.0
    if len(edge) >= 3:
        margin = max(0.0, min((b[0] - a[0]) * (com[2] - a[1]) / math.hypot(b[0] - a[0], b[1] - a[1]) - (b[1] - a[1]) * (com[0] - a[0]) / math.hypot(b[0] - a[0], b[1] - a[1])
                              for a, b in zip(edge, edge[1:] + edge[:1])))
    tip = math.degrees(math.atan2(margin, max(com[1] - vlo[1], 1e-6)))
    if tip < MIN_TIP_DEG: out.append(f"would tip over on a slope of {tip:.1f} degrees: its centre of mass is {margin:.2f} m inside the outline its wheels stand on, {com[1] - vlo[1]:.2f} m up")
    hold = plan["hold"]
    if own and not hold["holds"]: out.append(f"is the record's component, but LunCoSim's brake would not hold it parked on a slope (roll {hold['roll']:.2f}, pitch {hold['pitch']:.2f}; it holds below {rovers.rules()['brake_holds_below']})")
    if file:
        had, more = saved(file), saved_vehicle(file); body = plan["body"]
        close = lambda a, b, tol=1e-3: a is not None and all(abs(x - y) <= tol + 1e-4 * abs(y) for x, y in zip(a, b))
        stale = f"the saved vehicle is not what the builder makes from this record now: run tools/build.sh"
        if not had["api"] or not more["vehicle"]: out.append("the saved component is not a vehicle: run tools/build.sh")
        elif had["mass"] is None or abs(had["mass"] - plan["body_mass_kg"]) > 1e-4 or not close(had["com"], body["com"]) or not close(had["inertia"], body["inertia"]) or had["corners"] != corners:
            out.append(stale + f" (body {had['mass']} kg, {had['corners']} corners; now {plan['body_mass_kg']:.5g} kg, {corners} corners)")
        elif sorted(more["wheels"]) != sorted(wheel["name"] for wheel in plan["wheels"]): out.append(stale + f" (wheels {sorted(more['wheels'])})")
        elif any(not close(more["wheels"][wheel["name"]]["at"], wheel["at"], 1e-4) or not close([more["wheels"][wheel["name"]]["radius"], more["wheels"][wheel["name"]]["mass"]], [r, plan["wheel"]["mass_kg"]], 1e-4)
                 for wheel in plan["wheels"]): out.append(stale + " (a wheel's place, size or mass)")
        elif not had["hidden"]: out.append("the saved component draws its collision shapes")
        if had["collide"]: out.append("meshes that are drawn also collide; only the solids should")
        if more["brake"] != 1.0: out.append("does not hold its brake when nobody drives it (inputs:brake on the vehicle must be 1)")
    return out, {"solids": len(solids.items), "corners": corners, "com": tuple(com), "inertia": inertia, "tip": tip, "wheels": n}

def saved(path):
    """What a saved component says about its physics: {"api", "mass", "com", "inertia", "corners", "collide"}."""
    text = Path(path).read_text(); head = text[:text.index('def Scope "Looks"')] if 'def Scope "Looks"' in text else text
    vec3 = lambda name: (lambda m: tuple(float(c) for c in m.group(1).split(",")) if m else None)(re.search(name + r" = \(([^()]*)\)", head))
    mass = re.search(r"float physics:mass = ([-0-9.e]+)", head)
    shapes = text[text.index('def Xform "Collision"'):text.index('def Xform "Geometry"')] if 'def Xform "Collision"' in text else ""
    drawn = text[text.index('def Xform "Geometry"'):] if 'def Xform "Geometry"' in text else ""
    return {"api": "PhysicsRigidBodyAPI" in head, "mass": float(mass.group(1)) if mass else None, "com": vec3("point3f physics:centerOfMass"),
            "inertia": vec3("float3 physics:diagonalInertia"), "corners": sum(len(TRIPLE.findall(b)) for b in POINTS.findall(shapes)),
            "hidden": 'proxyVisibility = "invisible"' in shapes, "collide": drawn.count("PhysicsCollisionAPI"), "meshes": drawn.count('def Mesh "')}

def check(record, drawn, solids, file=None):
    """The faults of one model as sentences, and a row of numbers for the table."""
    ph, out = record["physics"], []; had = saved(file) if file and Path(file).exists() else None
    if file and had is None: return [f"{record['component']} is not there: run tools/build.sh"], None
    if ph.get("static"):
        if solids is not None: out.append("is a fixed obstacle but has collision solids of its own")
        if had and had["api"]: out.append("is a fixed obstacle, but the saved component is a rigid body")
        if had and had["collide"] != had["meshes"]: out.append(f"is a fixed obstacle, but only {had['collide']} of its {had['meshes']} meshes collide")
        return out, None
    if not ph.get("mass_kg") or ph["mass_kg"] <= 0: return ["has no mass (physics.mass_kg)"], None
    if not solids.items: return ["has no collision solid"], None
    for name, mesh, _ in solids.items:
        if not physics.convex(mesh): out.append(f"solid {name} is not convex")
    (vlo, vhi), (lo, hi) = drawn, solids.bounds()
    for i, axis in enumerate("xyz"):
        if lo[i] < vlo[i] - 0.01 or hi[i] > vhi[i] + 0.01: out.append(f"a solid reaches outside what is drawn along {axis} ({lo[i]:.2f} to {hi[i]:.2f} m, drawn {vlo[i]:.2f} to {vhi[i]:.2f} m)")
    if lo[1] - vlo[1] > REACH_M: out.append(f"the solids end {lo[1] - vlo[1]:.3f} m above the model's lowest point: it would sink into the ground by that much")
    for key, i in (("width", 0), ("height", 1), ("length", 2)):
        if hi[i] - lo[i] < COVER[key] * (vhi[i] - vlo[i]): out.append(f"the solids span {hi[i] - lo[i]:.2f} m of the model's {key} of {vhi[i] - vlo[i]:.2f} m, less than {COVER[key]:.0%}")
    corners = len(solids.points())
    if corners > MOST_CORNERS: out.append(f"{corners} corners in its solids, more than {MOST_CORNERS}")
    p = physics.mass_properties(record, solids); com, inertia = p["com"], p["inertia"]
    if any(not lo[i] - 1e-6 <= com[i] <= hi[i] + 1e-6 for i in range(3)): out.append(f"the centre of mass {tuple(round(c, 2) for c in com)} is outside its solids")
    if min(inertia) <= 0 or any(inertia[i] > inertia[(i + 1) % 3] + inertia[(i + 2) % 3] + 1e-6 for i in range(3)):
        out.append(f"moments of inertia {tuple(round(v, 1) for v in inertia)} are not those of a real body")
    tip = physics.stability(solids, com)
    if tip["tip_deg"] < MIN_TIP_DEG: out.append(f"would tip over on a slope of {tip['tip_deg']:.1f} degrees: its centre of mass is {tip['margin_m']:.2f} m inside the outline it stands on, {com[1] - lo[1]:.2f} m up")
    if had:
        close = lambda a, b: a is not None and all(abs(x - y) <= 1e-3 + 1e-4 * abs(y) for x, y in zip(a, b))
        if not had["api"]: out.append("the saved component is not a rigid body: run tools/build.sh")
        elif "PhysxVehicleContextAPI" in Path(file).read_text()[:4000]: out.append("the saved component is a vehicle, but the builder makes a plain body of this record now: run tools/build.sh")
        elif (had["mass"] is None or abs(had["mass"] - ph["mass_kg"]) > 1e-6 or not close(had["com"], com) or not close(had["inertia"], inertia) or had["corners"] != corners):
            out.append(f"the saved component is not what the builder makes from this record (mass {had['mass']} kg, {had['corners']} corners; now {ph['mass_kg']} kg, {corners} corners): run tools/build.sh")
        elif not had["hidden"]: out.append("the saved component draws its collision shapes")
        if had["collide"]: out.append("meshes that are drawn also collide; only the solids should")
    return out, {"solids": len(solids.items), "corners": corners, "com": com, "inertia": inertia, "tip": tip["tip_deg"], "products": p["products"]}

def run(rows, files=True, driving=()):
    bad = 0; driving = {v[0]["id"]: v for v in driving}
    print(f"{'id':32} {'mass':>7} {'solids':>6} {'corners':>7} {'centre of mass':>20} {'tips at':>8}  mass from")
    def show(name, record, faults, n):
        nonlocal bad; ph = record["physics"]
        if n: print(f"{name:32} {ph['mass_kg']:7.0f} {n['solids']:6d} {n['corners']:7d} {'%.2f %.2f %.2f' % n['com']:>20} {n['tip']:6.0f}°  {'assumed' if ph.get('assumed') else ph.get('from', '')}"
                    + (f"; a vehicle on {n['wheels']} wheels" if "wheels" in n else ""))
        elif not faults: print(f"{name:32} {'fixed obstacle':>14}")
        for f in faults: print(f"  FAIL {name}: {f}"); bad += 1
    for record, drawn, solids, file in rows:
        v = driving.get(record["id"])
        if v and v[4]: show(record["id"], record, *check_vehicle(record, v[1], v[2], file if files else None))     # the component is the vehicle
        else: show(record["id"], record, *check(record, drawn, solids, file if files else None))
        if v and not v[4]: show(record["id"] + " (drivable)", record, *check_vehicle(record, v[1], v[2], v[3] if files else None, own=False))
    return bad

def self_test():
    """Each fault put in on purpose must be found, and named by what it is."""
    rows = {r["id"]: (r, d, s, f) for r, d, s, f in models()}; ok = True
    def case(name, model, change, word):
        nonlocal ok
        record, drawn, solids, _ = copy.deepcopy(rows[model][:3]) + (None,)
        record, drawn, solids = change(record, drawn, solids) or (record, drawn, solids)
        faults, _ = check(record, drawn, solids)
        found = [f for f in faults if word in f]; ok &= bool(found)
        print(f"{'ok  ' if found else 'FAIL'} {name}: {found[0] if found else 'not found; got ' + str(faults)}")
    def lifted(r, d, s): s.move((0, 0.2, 0))
    def wide(r, d, s): s.box((0, 1.0, 0), (60, 0.2, 0.2))
    def dented(r, d, s): s.items[0][1].p[0] = tuple(sum(q[i] for q in s.items[0][1].p) / len(s.items[0][1].p) for i in range(3))
    def stub(r, d, s): s.items[:] = [i for i in s.items if max(q[1] for q in i[1].p) < 0.3 * d[1][1]]
    def leaning(r, d, s): r["physics"]["centre_of_mass_m"] = [0.0, 0.95, 0.3]
    def weightless(r, d, s): r["physics"]["mass_kg"] = 0
    def fixed(r, d, s): r["physics"] = {"static": True}
    case("solids lifted off the ground", "viper", lifted, "above the model's lowest point")
    case("a solid wider than the model", "viper", wide, "outside what is drawn")
    case("a solid with a dent", "cargo-container", dented, "not convex")
    case("only the feet collide", "starship-hls", stub, "of the model's height")
    case("centre of mass behind the heels", "astronaut", leaning, "would tip over")
    case("no mass", "habitat-us", weightless, "no mass")
    case("a body said to be a fixed obstacle", "viper", fixed, "fixed obstacle")
    # a stale file: the record's mass changes, the saved component keeps the old one
    record, drawn, solids, file = rows["viper"]; record = copy.deepcopy(record); record["physics"]["mass_kg"] += 100
    faults, _ = check(record, drawn, solids, file); found = any("not what the builder makes" in f for f in faults); ok &= found
    print(f"{'ok  ' if found else 'FAIL'} a saved component older than its record: {faults[0] if faults else 'no fault found'}")
    # the vehicles
    fleet = {v[0]["id"]: v for v in vehicles()}
    def drives(name, model, change, word, own=None, file=False):
        nonlocal ok
        record, m, plan, path, holds = fleet[model]; record = copy.deepcopy(record); plan = copy.deepcopy(plan)
        change(record, plan)
        if file: plan = rovers.plan(record, m)
        faults, _ = check_vehicle(record, m, plan, path if file else None, holds if own is None else own)
        found = [f for f in faults if word in f]; ok &= bool(found)
        print(f"{'ok  ' if found else 'FAIL'} {name}: {found[0] if found else 'not found; got ' + str(faults)}")
    def raised(r, p): p["wheels"][0]["hub"] = (p["wheels"][0]["hub"][0], p["wheels"][0]["hub"][1] + 0.1, p["wheels"][0]["hub"][2])
    def narrow(r, p):
        for w in p["wheels"]: w["hub"] = (0.02 * w["hub"][0], w["hub"][1], w["hub"][2])
    def light(r, p): p["wheel"]["mass_kg"] *= 0.5
    def heavier(r, p): r["physics"]["mass_kg"] += 10
    holding = next(k for k, v in fleet.items() if v[4]); loose = next(k for k, v in fleet.items() if not v[4])
    drives("a vehicle with one wheel off the ground", holding, raised, "above the model's lowest point")
    drives("a vehicle whose wheels stand in one line", holding, narrow, "would tip over")
    drives("a vehicle whose wheels lost half their mass", holding, light, "weigh")
    drives("a vehicle the brake does not hold, made the record's component", loose, lambda r, p: None, "would not hold it", own=True)
    drives("a saved vehicle older than its record", holding, heavier, "not what the builder makes", file=True)
    return ok

if __name__ == "__main__":
    if "--self-test" in sys.argv: sys.exit(0 if self_test() else 1)
    rows, fleet = models(), vehicles(); bad = run(rows, driving=fleet); own = sum(1 for v in fleet if v[4])
    said = f"{len(rows)} models and {len(fleet)} vehicles checked ({own} of the vehicles {'is its' if own == 1 else 'are their'} record's component)"
    print(f"{said}, {bad} faults" if bad else f"{said}: each has its mass, stands on its solids or wheels and stays upright on {MIN_TIP_DEG:.0f} degrees")
    sys.exit(1 if bad else 0)
