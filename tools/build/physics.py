"""Physics of the twin's models: the body, its mass and its collision shapes.

A model is drawn by its meshes and collides by a few convex solids that follow
its outline: boxes, rods (cylinders and cones), balls and prisms. Each solid is
a convex mesh with its points in the model's own frame, so a component has no
transforms inside and a check can read the shapes back from the file. LunCoSim
turns each into a convex collider (`physics:approximation = "convexHull"`).

The mass comes from the record's `physics.mass_kg`. It is shared between the
solids by volume times each solid's `weight` (a relative density; 0 for a part
that collides but weighs next to nothing), and the centre of mass and the
moments of inertia are worked out here from that, as if each solid were filled
evenly. They are written into the component, so they can be read and checked.

    Solids                    the collision shapes of one model
    Solids.properties(mass)   centre of mass, moments of inertia, volume
    body(...)                 the attributes and prims that make a model a rigid body
    stability(...)            how far the model can lean before it tips over

data/physics.json holds the numbers that are the same for every model: the
friction of the contact, the terrain's collision grid and the rule for the
landed mass of a lander. docs/PHYSICS.md explains them.
"""
import json, math
from .usd import ROOT, Mesh, num, prim, vec

def settings():
    return json.loads((ROOT / "data" / "physics.json").read_text())

# ---------------------------------------------------------------- vectors
def _unit(v):
    n = math.sqrt(sum(c * c for c in v)); return tuple(c / n for c in v)

def _cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])

def _sub(a, b): return tuple(a[i] - b[i] for i in range(3))
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))

def _frame(d):
    """Two directions square to d and to each other."""
    w = _unit(d); u = _unit(_cross(w, (1, 0, 0) if abs(w[0]) < 0.9 else (0, 0, 1))); return u, _cross(w, u), w

GRID = 100000          # corners are kept to a hundredth of a millimetre, as whole numbers of that

def hull(points):
    """The convex hull of points: (corners, triangles that look outwards). Points that add nothing are
    left out. The corners are put on a grid of 0.01 mm and every test is done in whole numbers, so that
    points lying exactly in one plane or on one line (the rings of a turned shape) cannot mislead it."""
    pts = sorted({(round(p[0] * GRID), round(p[1] * GRID), round(p[2] * GRID)) for p in points})
    sub = lambda a, b: (a[0] - b[0], a[1] - b[1], a[2] - b[2])
    cross = lambda a, b: (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])
    dot = lambda a, b: a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
    a = pts[0]; b = max(pts, key=lambda p: dot(sub(p, a), sub(p, a)))
    ab = sub(b, a); c = max(pts, key=lambda p: dot(cross(ab, sub(p, a)), cross(ab, sub(p, a))))
    n = cross(ab, sub(c, a)); d = max(pts, key=lambda p: abs(dot(n, sub(p, a))))
    if dot(n, sub(d, a)) == 0: raise ValueError("the points lie in one plane")
    if dot(n, sub(d, a)) > 0: b, c = c, b
    faces = {f: cross(sub(f[1], f[0]), sub(f[2], f[0])) for f in ((a, b, c), (a, d, b), (b, d, c), (c, d, a))}
    for p in pts:
        seen = [f for f, nrm in faces.items() if dot(nrm, sub(p, f[0])) > 0]
        if not seen: continue
        edges = {e for f in seen for e in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))}
        for f in seen: del faces[f]
        for e in edges:
            if (e[1], e[0]) not in edges: f = (e[0], e[1], p); faces[f] = cross(sub(f[1], f[0]), sub(f[2], f[0]))
    corners = sorted({q for f in faces for q in f}); at = {q: i for i, q in enumerate(corners)}
    return [(q[0] / GRID, q[1] / GRID, q[2] / GRID) for q in corners], [[at[q] for q in f] for f in faces]

def _directions(k):
    """k directions spread evenly over the sphere, and the six axes."""
    out = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]; g = math.pi * (3 - math.sqrt(5))
    for i in range(k):
        y = 1 - 2 * (i + 0.5) / k; r = math.sqrt(1 - y * y); out.append((r * math.cos(g * i), y, r * math.sin(g * i)))
    return out

def simplified(points, most=48):
    """The hull of points with at most about `most` corners: the outermost point in each of many directions.
    It lies inside the full hull and keeps its extreme points, so a flat base stays flat."""
    corners, faces = hull(points)
    if len(corners) <= most: return corners, faces
    low = min(p[1] for p in corners)
    base = [p for p in corners if p[1] - low < 1e-4]            # what it stands on is kept: its outline, thinned
    if len(base) > 12: base = [max(base, key=lambda p: p[0] * math.cos(a) + p[2] * math.sin(a)) for a in (2 * math.pi * i / 12 for i in range(12))]
    keep = set(base) | {max(corners, key=lambda p: _dot(p, d)) for d in _directions(most)}
    return hull(keep)

# ---------------------------------------------------------------- the solids
class Solids:
    """The collision shapes of one model: convex meshes, each with a name and a weight."""
    def __init__(self): self.items = []                      # [name, Mesh, weight]

    def _add(self, mesh, weight, name):
        name = name or "Solid"; taken = {i[0] for i in self.items}; base, k = name, 1
        while name in taken: k += 1; name = f"{base}{k}"
        self.items.append([name, mesh, float(weight)]); return mesh

    def box(self, c, s, r=None, weight=1.0, name="Box"):
        """A box at c with edges s; r turns it (rows of a rotation matrix), as the builders' obox does."""
        pts = [(sx * s[0] / 2, sy * s[1] / 2, sz * s[2] / 2) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        if r: pts = [tuple(sum(r[i][k] * p[k] for k in range(3)) for i in range(3)) for p in pts]
        m = Mesh(); m.add([tuple(p[i] + c[i] for i in range(3)) for p in pts],
                          [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])
        return self._add(m, weight, name)

    def rod(self, a, b, r, r1=None, n=12, weight=1.0, name="Rod", squash=1.0):
        """A cylinder from a to b, or a cone when the radius at b (r1) differs. `squash` flattens it across."""
        u, v, w = _frame(_sub(b, a)); r1 = r if r1 is None else r1
        ring = lambda at, rad: [tuple(at[i] + rad * (math.cos(2 * math.pi * k / n) * u[i] + squash * math.sin(2 * math.pi * k / n) * v[i]) for i in range(3)) for k in range(n)]
        m = Mesh(); m.add(ring(a, r) + ring(b, r1), [list(range(n))[::-1], [n + k for k in range(n)]] + [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)])
        return self._add(m, weight, name)

    def ball(self, c, r, n=12, k=6, s=(1, 1, 1), weight=1.0, name="Ball"):
        """A ball at c; s stretches it along the axes."""
        m = Mesh(); m.lathe([(r * math.sin(math.pi * i / k), -r * math.cos(math.pi * i / k)) for i in range(k + 1)], n)
        m.p = [(c[0] + p[0] * s[0], c[1] + p[1] * s[1], c[2] + p[2] * s[2]) for p in m.p]
        return self._add(m, weight, name)

    def prism(self, xz, y0, y1, weight=1.0, name="Prism", top=None):
        """An upright prism on a convex footprint of (x, z) corners in order; `top` is another footprint for a taper."""
        k = len(xz); top = top or xz
        m = Mesh(); m.add([(x, y0, z) for x, z in xz] + [(x, y1, z) for x, z in top],
                          [list(range(k)), [k + i for i in range(k)]] + [[i, (i + 1) % k, k + (i + 1) % k, k + i] for i in range(k)])
        return self._add(m, weight, name)

    def disc(self, c, r, y0, y1, n=16, weight=1.0, name="Disc", r1=None):
        """An upright cylinder or cone about (c[0], c[1]) in the ground plane, from height y0 to y1."""
        return self.rod((c[0], y0, c[1]), (c[0], y1, c[1]), r, r1, n, weight, name)

    def hull(self, points, weight=1.0, name="Hull", most=48):
        """The convex hull of points, thinned to about `most` corners."""
        pts, faces = simplified(points, most); m = Mesh(); m.add(pts, faces)
        return self._add(m, weight, name)

    @classmethod
    def of(cls, meshes, most=22, least=0.06, skip=()):
        """The collision shapes of a model, from the pieces its meshes were made of ([(name, Mesh)]).

        Each piece becomes its convex hull. Kept are the pieces the model stands on and the `most`
        largest of the rest (by the faces of the box round them, so that a thin panel counts like a
        hull), down to `least` of the model's largest. A piece that lies inside a kept one is left out:
        a hub inside its tyre, a window on a hull. Pieces of the meshes named in `skip` never collide.
        """
        every = [p for _, m in meshes for p in m.p]; low = min(p[1] for p in every)
        cand = []
        for name, m in meshes:
            if name in skip: continue
            for k, (first, count, part) in enumerate(m.g):
                pts = m.p[first:first + count]
                lo = [min(q[i] for q in pts) for i in range(3)]; hi = [max(q[i] for q in pts) for i in range(3)]
                d = [hi[i] - lo[i] for i in range(3)]
                if sorted(d)[1] < 0.02: continue                   # a line or a sheet of no thickness
                cand.append({"name": name, "pts": pts, "lo": lo, "hi": hi, "area": d[0] * d[1] + d[1] * d[2] + d[0] * d[2], "stands": lo[1] - low < 0.02})
        cand.sort(key=lambda c: -c["area"])
        kept, solids = [], cls()
        for c in cand:
            if len(kept) >= most and not c["stands"]: continue
            if not c["stands"] and c["area"] < least * cand[0]["area"]: continue
            try: corners, faces = simplified(c["pts"])
            except ValueError: continue                            # flat
            if any(_inside(corners, k) for k in kept): continue
            mesh = Mesh(); mesh.add(corners, faces)
            if _moments(mesh)[0] < 1e-6: continue
            kept.append({"lo": c["lo"], "hi": c["hi"], "mesh": mesh}); solids._add(mesh, 1.0, c["name"])
        return solids

    # -- measuring
    def points(self): return [p for _, m, _ in self.items for p in m.p]

    def bounds(self):
        p = self.points(); return [min(q[i] for q in p) for i in range(3)], [max(q[i] for q in p) for i in range(3)]

    def move(self, t):
        for _, m, _ in self.items: m.p = [(p[0] + t[0], p[1] + t[1], p[2] + t[2]) for p in m.p]

    def properties(self, mass):
        """{"com", "inertia" (about the centre of mass, along the model's axes), "products" (the largest
        product of inertia as a share of the smallest moment), "volume", "parts" [(name, kg)]}."""
        parts = [(name, w, *_moments(m)) for name, m, w in self.items]
        total = sum(w * v for _, w, v, _, _ in parts)
        if total <= 0: raise ValueError("no solid carries any mass")
        com, second, shares = [0.0, 0.0, 0.0], [[0.0] * 3 for _ in range(3)], []
        for name, w, v, c, s in parts:
            k = mass * w / total                                  # kg per cubic metre of this solid, times nothing else
            shares.append((name, k * v))
            for i in range(3):
                com[i] += k * v * c[i] / mass
                for j in range(3): second[i][j] += k * s[i][j]
        tr = second[0][0] + second[1][1] + second[2][2]; r2 = _dot(com, com)
        tensor = [[(tr if i == j else 0.0) - second[i][j] - mass * ((r2 if i == j else 0.0) - com[i] * com[j]) for j in range(3)] for i in range(3)]
        diag = [tensor[i][i] for i in range(3)]
        return {"com": tuple(com), "inertia": tuple(diag), "products": max(abs(tensor[i][j]) for i in range(3) for j in range(3) if i != j) / min(diag),
                "volume": sum(v for _, _, v, _, _ in parts), "parts": shares}

    def usd(self, material=None):
        """The scope that holds the shapes. They have the purpose `proxy`, which USD draws unless the
        standard VisibilityAPI says otherwise, so the scope switches the drawing of its proxies off."""
        out = 'uniform token purpose = "proxy"\nuniform token proxyVisibility = "invisible"\n'
        for name, m, _ in self.items:
            lo = [min(p[i] for p in m.p) for i in range(3)]; hi = [max(p[i] for p in m.p) for i in range(3)]
            out += prim("Mesh", name,
                f"point3f[] points = [{', '.join(vec(p) for p in m.p)}]\n"
                f"int[] faceVertexCounts = [{', '.join(str(len(f)) for f in m.f)}]\n"
                f"int[] faceVertexIndices = [{', '.join(str(i) for f in m.f for i in f)}]\n"
                f"float3[] extent = [{vec(lo)}, {vec(hi)}]\n"
                'uniform token subdivisionScheme = "none"\n'
                'uniform token physics:approximation = "convexHull"\n'
                "bool physics:collisionEnabled = true\n", ["PhysicsCollisionAPI", "PhysicsMeshCollisionAPI"])
        return prim("Xform", "Collision", out, ["VisibilityAPI"])

def _inside(points, kept, slack=0.04):
    """Whether all the points lie inside a kept solid, with a little slack for a ring round a hull."""
    lo, hi = kept["lo"], kept["hi"]; s = slack * max(hi[i] - lo[i] for i in range(3))
    if any(p[i] < lo[i] - s or p[i] > hi[i] + s for p in points for i in range(3)): return False
    m = kept["mesh"]
    for f in m.f:
        a, b, c = (m.p[i] for i in f); n = _cross(_sub(b, a), _sub(c, a)); size = math.sqrt(_dot(n, n))
        if size and any(_dot(n, _sub(p, a)) / size > s for p in points): return False
    return True

def _moments(mesh):
    """Volume, centre and second moments about the origin of a convex mesh filled evenly."""
    p = mesh.p; o = tuple(sum(q[i] for q in p) / len(p) for i in range(3))
    vol, first, second = 0.0, [0.0] * 3, [[0.0] * 3 for _ in range(3)]
    for f in mesh.f:
        for k in range(1, len(f) - 1):
            t = (o, p[f[0]], p[f[k]], p[f[k + 1]])
            v = abs(_dot(_sub(t[1], o), _cross(_sub(t[2], o), _sub(t[3], o)))) / 6.0
            if v == 0.0: continue
            s = tuple(sum(q[i] for q in t) for i in range(3)); vol += v
            for i in range(3):
                first[i] += v * s[i] / 4.0
                for j in range(3): second[i][j] += v / 20.0 * (sum(q[i] * q[j] for q in t) + s[i] * s[j])
    if vol <= 0: raise ValueError("a collision solid without volume")
    return vol, tuple(c / vol for c in first), second

def convex(mesh, eps=5e-4):
    """Whether no point of the mesh lies outside one of its faces by more than half a millimetre
    (corners are kept to a hundredth of a millimetre, which a long thin strut turns into more)."""
    p = mesh.p; o = tuple(sum(q[i] for q in p) / len(p) for i in range(3))
    for f in mesh.f:
        nrm = (0.0, 0.0, 0.0)
        for k in range(1, len(f) - 1):                      # the face's normal, from its largest triangle
            c = _cross(_sub(p[f[k]], p[f[0]]), _sub(p[f[k + 1]], p[f[0]]))
            if _dot(c, c) > _dot(nrm, nrm): nrm = c
        size = math.sqrt(_dot(nrm, nrm))
        if size == 0.0: continue
        nrm = tuple(c / size for c in nrm)
        if _dot(nrm, _sub(o, p[f[0]])) > 0: nrm = tuple(-c for c in nrm)
        if any(_dot(nrm, _sub(q, p[f[0]])) > eps for q in p): return False
    return True

# ---------------------------------------------------------------- standing
def footprint(solids, reach=0.02):
    """The convex outline, as (x, z) corners in order, of the points the model stands on: those within `reach` of its lowest."""
    pts = solids.points(); low = min(p[1] for p in pts)
    base = sorted({(round(p[0], 4), round(p[2], 4)) for p in pts if p[1] - low <= reach})
    if len(base) < 3: return base
    def half(points):
        out = []
        for q in points:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0: out.pop()
            out.append(q)
        return out
    lower, upper = half(base), half(base[::-1])
    return lower[:-1] + upper[:-1]

def stability(solids, com):
    """{"margin_m": how far the centre of mass is inside the outline it stands on, "tip_deg": the slope
    on which it would start to tip over}. A model that stands on less than three points has margin 0."""
    out = footprint(solids); low = min(p[1] for p in solids.points())
    if len(out) < 3: return {"margin_m": 0.0, "tip_deg": 0.0}
    margin = float("inf")
    for a, b in zip(out, out[1:] + out[:1]):
        ex, ez = b[0] - a[0], b[1] - a[1]; n = math.hypot(ex, ez)
        margin = min(margin, (ex * (com[2] - a[1]) - ez * (com[0] - a[0])) / n)   # positive inside a counter-clockwise outline
    margin = max(margin, 0.0)
    return {"margin_m": margin, "tip_deg": math.degrees(math.atan2(margin, max(com[1] - low, 1e-6)))}

# ---------------------------------------------------------------- the body
def contact_material():
    """The friction of everything that touches the ground or another model."""
    c = settings()["contact"]
    return prim("Scope", "Physics", prim("Material", "Contact",
        f"float physics:staticFriction = {num(c['static_friction'])}\n"
        f"float physics:dynamicFriction = {num(c['dynamic_friction'])}\n"
        f"float physics:restitution = {num(c['restitution'])}\n", ["PhysicsMaterialAPI"]))

def solids_of(record, meshes):
    """The collision shapes of a record's model from its meshes [(name, Mesh)], or None for a fixed obstacle."""
    return None if record["physics"].get("static") else Solids.of(meshes)

def mass_properties(record, solids):
    """Mass, centre of mass and moments of inertia of a record's model. The record may put the centre
    of mass somewhere else than an even filling does (`physics.centre_of_mass_m`)."""
    ph = record["physics"]; p = solids.properties(ph["mass_kg"])
    if "centre_of_mass_m" in ph: p["com"] = tuple(ph["centre_of_mass_m"])
    return p

def body(path, record, solids):
    """(api schemas, attributes, child prims) that make the model at `path` a rigid body with these
    collision shapes, or a fixed obstacle when the record's physics says `static` (its meshes then
    collide themselves: see Mesh.usd). The meshes go beside the result, in render()."""
    ph = record["physics"]; attrs = f"rel material:binding:physics = <{path}/Physics/Contact>\n"
    attrs += f'custom string moonbase:physics = "{"static" if ph.get("static") else "body"}"\n'
    if ph.get("static"):
        return ["MaterialBindingAPI"], attrs, contact_material()
    p = mass_properties(record, solids)
    attrs += (f"float physics:mass = {num(ph['mass_kg'])}\n"
              f"point3f physics:centerOfMass = {vec(p['com'])}\n"
              f"float3 physics:diagonalInertia = {vec(p['inertia'])}\n"
              f"custom bool moonbase:massAssumed = {'true' if ph.get('assumed') else 'false'}\n")
    return ["PhysicsRigidBodyAPI", "PhysicsMassAPI", "MaterialBindingAPI"], attrs, contact_material() + solids.usd()

def render(meshes, static=False):
    """The scope of the meshes. A body's meshes are drawn and never collide (purpose `render`); a fixed
    obstacle's meshes are also what collides."""
    return prim("Xform", "Geometry", ("" if static else 'uniform token purpose = "render"\n') + meshes)

# ---------------------------------------------------------------- scenes
def gravity():
    """The Moon's gravity for a scene on a flat floor. A scene on the Moon's terrain has none of
    this: it takes gravity from the Moon it is anchored to."""
    return prim("PhysicsScene", "Gravity", "vector3f physics:gravityDirection = (0, -1, 0)\n"
                f"float physics:gravityMagnitude = {num(settings()['gravity']['flat_scenes_m_s2'])}\n")

def drop():
    """How far above the ground a scene sets a model down (data/physics.json, drop_m)."""
    return settings()["drop_m"]

def settle_setup(roots):
    """The prim that tells the settle test (sim/scripts/tests/settle.rhai) where the scene's models stand
    and what its limits are. The limits are data/physics.json's; the test cannot read that file itself."""
    s = settings(); rules = s["settle"]
    body = 'custom string moonbase:roots = "%s"\n' % ",".join(roots)
    for key in ("seconds", "moved_m", "tilt_deg", "speed_m_s"): body += f"custom double moonbase:{key} = {float(rules[key])!r}\n"
    return prim("Scope", "Settle", body + f"custom double moonbase:drop_m = {float(s['drop_m'])!r}\n")
