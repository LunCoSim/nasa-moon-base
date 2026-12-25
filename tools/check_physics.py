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
its meshes are the fixed obstacle. Exits 1 and names the model when one is off.
Needs only Python; LunCoSim is not used. docs/PHYSICS.md explains the method.
"""
import copy, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import hardware_landers as hl, hardware_surface as hs, physics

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
        elif (had["mass"] is None or abs(had["mass"] - ph["mass_kg"]) > 1e-6 or not close(had["com"], com) or not close(had["inertia"], inertia) or had["corners"] != corners):
            out.append(f"the saved component is not what the builder makes from this record (mass {had['mass']} kg, {had['corners']} corners; now {ph['mass_kg']} kg, {corners} corners): run tools/build.sh")
        elif not had["hidden"]: out.append("the saved component draws its collision shapes")
        if had["collide"]: out.append("meshes that are drawn also collide; only the solids should")
    return out, {"solids": len(solids.items), "corners": corners, "com": com, "inertia": inertia, "tip": tip["tip_deg"], "products": p["products"]}

def run(rows, files=True):
    bad = 0
    print(f"{'id':22} {'mass':>7} {'solids':>6} {'corners':>7} {'centre of mass':>20} {'tips at':>8}  mass from")
    for record, drawn, solids, file in rows:
        faults, n = check(record, drawn, solids, file if files else None); ph = record["physics"]
        if n: print(f"{record['id']:22} {ph['mass_kg']:7.0f} {n['solids']:6d} {n['corners']:7d} {'%.2f %.2f %.2f' % n['com']:>20} {n['tip']:6.0f}°  {'assumed' if ph.get('assumed') else ph.get('from', '')}")
        elif not faults: print(f"{record['id']:22} {'fixed obstacle':>14}")
        for f in faults: print(f"  FAIL {record['id']}: {f}"); bad += 1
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
    return ok

if __name__ == "__main__":
    if "--self-test" in sys.argv: sys.exit(0 if self_test() else 1)
    rows = models(); bad = run(rows)
    print(f"{len(rows)} models checked, {bad} faults" if bad else f"{len(rows)} models checked: each has its mass, stands on its solids and stays upright on {MIN_TIP_DEG:.0f} degrees")
    sys.exit(1 if bad else 0)
