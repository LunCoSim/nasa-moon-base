"""Rovers and base equipment of the Moon Base plan, and the gallery of all hardware.

Each model is a few hundred to a few thousand faces, made to be recognised by
its outline and to stand at its true size next to the astronaut. Overall sizes
come from data/hardware/surface.json (width along X, height along Y, length
along Z; the front looks along -Z); the proportions inside each model are read
off published pictures. Each model is a rigid body (build/physics.py): its collision
shapes are made from the pieces of its meshes, its mass comes from the record.

    LAYERS            sim/components/<id>.usda for every record, sim/scenes/hardware.usda
    model(record)     the meshes of one item (tools/check_surface.py measures them)
    gallery(view)     the gallery scene; another view than the first adds a camera for a picture
"""
import json, math
from .usd import ROOT, Mesh, prim, xform, layer, surface, emissive, looks, vec, num, truss
from . import physics, rovers

DATA = ROOT / "data" / "hardware"

def records(file="surface.json"):
    return json.loads((DATA / file).read_text())["hardware"]

def camel(ident):
    return "".join(w[:1].upper() + w[1:] for w in ident.split("-"))

# ---------------------------------------------------------------- geometry
def rot(axis, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return {"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis]

def mul(a, b):
    return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

def app(r, p):
    return tuple(sum(r[i][k]*p[k] for k in range(3)) for i in range(3))

def unit(v):
    n = math.sqrt(sum(c*c for c in v)); return tuple(c/n for c in v)

def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def y_to(d):
    """The turn that carries +Y onto d."""
    v = unit(d); ref = (1, 0, 0) if abs(v[0]) < 0.9 else (0, 0, 1)
    u = unit(cross(v, ref)); w = cross(u, v)
    return [[u[i], v[i], w[i]] for i in range(3)]

class M(Mesh):
    def put(self, other, r=None, t=(0, 0, 0)):
        self.add([tuple(c + t[i] for i, c in enumerate(app(r, p) if r else p)) for p in other.p], other.f)
    def turn(self, profile, at, axis=(0, 1, 0), n=16, squash=None):
        """Lathe (radius, distance along the axis) about an axis through `at`."""
        sub = Mesh(); sub.lathe(profile, n)
        if squash: sub.p = [(p[0]*squash[0], p[1], p[2]*squash[1]) for p in sub.p]
        self.put(sub, y_to(axis), at)
    def cyl(self, a, b, r, n=10, r1=None):
        d = [b[i]-a[i] for i in range(3)]; l = math.sqrt(sum(c*c for c in d))
        self.turn([(0, 0), (r, 0), (r if r1 is None else r1, l), (0, l)], a, d, n)
    def tube(self, points, r, n=8):
        for a, b in zip(points, points[1:]): self.cyl(a, b, r, n)
    def ball(self, c, r, n=12, m=6, s=(1, 1, 1)):
        sub = Mesh(); sub.lathe([(r*math.sin(math.pi*i/m), -r*math.cos(math.pi*i/m)) for i in range(m+1)], n)
        self.put(sub, [[s[0], 0, 0], [0, s[1], 0], [0, 0, s[2]]], c)
    def obox(self, c, s, r):
        sub = Mesh(); sub.box((0, 0, 0), s); self.put(sub, r, c)
    def extrude(self, poly, d):
        """A flat polygon (corners in order) pushed along d."""
        n = [0, 0, 0]
        for a, b in zip(poly, poly[1:] + poly[:1]):
            n[0] += (a[1]-b[1])*(a[2]+b[2]); n[1] += (a[2]-b[2])*(a[0]+b[0]); n[2] += (a[0]-b[0])*(a[1]+b[1])
        if sum(n[i]*d[i] for i in range(3)) < 0: poly = poly[::-1]
        k = len(poly); top = [tuple(p[i]+d[i] for i in range(3)) for p in poly]
        faces = [[i, (i+1) % k, k + (i+1) % k, k + i] for i in range(k)]
        faces += [[0, i+1, i] for i in range(1, k-1)] + [[k, k+i, k+i+1] for i in range(1, k-1)]
        self.add(list(poly) + top, faces)
    def side(self, zy, x0, x1):
        """A side view (z, y) given thickness along X."""
        self.extrude([(x0, y, z) for z, y in zy], (x1-x0, 0, 0))
    def slab(self, xz, y0, y1):
        self.extrude([(x, y0, z) for x, z in xz], (0, y1-y0, 0))
    def face(self, xy, z0, z1):
        self.extrude([(x, y, z0) for x, y in xy], (0, 0, z1-z0))

class Model:
    """Meshes of one item, one per material and shading, and the wheels among them: `wheels` lists each
    wheel's centre, radius and width as wheel() made it, and the wheel's pieces carry the role `wheel<n>`
    (the pieces of a mesh are Mesh.g), so that a vehicle can lift them out (build/rovers.py)."""
    def __init__(self): self.parts, self.wheels = {}, []
    def __call__(self, material, smooth=False): return self.parts.setdefault((material, smooth), M())
    def points(self): return [p for m in self.parts.values() for p in m.p]
    def faces(self): return sum(len(m.f) for m in self.parts.values())
    def bounds(self):
        p = self.points()
        return [min(q[i] for q in p) for i in range(3)], [max(q[i] for q in p) for i in range(3)]
    def settle(self):
        """Stand it on the ground with the centre of its footprint at the origin."""
        lo, hi = self.bounds(); t = (-(lo[0]+hi[0])/2, -lo[1], -(lo[2]+hi[2])/2)
        for m in self.parts.values(): m.p = [(p[0]+t[0], p[1]+t[1], p[2]+t[2]) for p in m.p]
        for w in self.wheels: w["c"] = tuple(w["c"][i] + t[i] for i in range(3))
        return self
    def size(self):
        lo, hi = self.bounds(); return {"width_m": hi[0]-lo[0], "height_m": hi[1]-lo[1], "length_m": hi[2]-lo[2]}

def circle(r, n, a0=0.0):
    return [(r*math.cos(a0 + 2*math.pi*i/n), r*math.sin(a0 + 2*math.pi*i/n)) for i in range(n)]

# ---------------------------------------------------------------- materials
LOOKS = {  # name: colour, metallic, roughness, glow
    "White": ((0.86, 0.86, 0.84), 0.0, 0.6), "Grey": ((0.42, 0.43, 0.45), 0.2, 0.6), "Dark": ((0.11, 0.11, 0.12), 0.1, 0.7),
    "Tyre": ((0.2, 0.2, 0.21), 0.4, 0.65), "Metal": ((0.7, 0.71, 0.73), 0.8, 0.35), "Gold": ((0.83, 0.6, 0.2), 0.7, 0.4),
    "Solar": ((0.04, 0.07, 0.3), 0.3, 0.3), "Glass": ((0.03, 0.04, 0.06), 0.6, 0.15), "Visor": ((0.8, 0.58, 0.14), 0.9, 0.2),
    "Red": ((0.72, 0.1, 0.08), 0.0, 0.6), "Orange": ((0.9, 0.42, 0.08), 0.0, 0.6), "Blue": ((0.1, 0.28, 0.7), 0.0, 0.6),
    "Copper": ((0.72, 0.42, 0.22), 0.8, 0.4), "Radiator": ((0.93, 0.93, 0.93), 0.0, 0.4), "Tan": ((0.78, 0.73, 0.62), 0.0, 0.85),
    "Regolith": ((0.3, 0.3, 0.31), 0.0, 0.95), "Sinter": ((0.17, 0.17, 0.18), 0.0, 0.9), "Lamp": ((1.0, 0.95, 0.8), 0.0, 0.6, 3.0),
}

def material(name):
    v = LOOKS[name]
    return emissive(name, v[0], v[3]) if len(v) > 3 else surface(name, v[0], v[1], v[2])

# ---------------------------------------------------------------- shared parts
def wheel(m, c, r, w, n=18, grousers=0, tyre="Tyre", hub="Metal", trim=None, axis="x"):
    """A wheel with its axle along X (or Z): rounded tyre, dished hub, optional cleats and coloured rim.
    The model remembers it (Model.wheels) and which pieces of its meshes are this wheel."""
    d = (1, 0, 0) if axis == "x" else (0, 0, 1); h = w/2
    had = {k: len(mesh.g) for k, mesh in m.parts.items()}
    m(tyre, True).turn([(r*0.66, -h), (r*0.93, -h), (r, -h*0.55), (r, h*0.55), (r*0.93, h), (r*0.66, h)], c, d, n)
    m(hub).turn([(0, -h*0.3), (r*0.3, -h*0.5), (r*0.66, -h*0.85), (r*0.66, h*0.85), (r*0.3, h*0.5), (0, h*0.3)], c, d, max(8, n//2))
    if trim:
        for s in (-1, 1): m(trim).turn([(r*0.62, s*h*1.01), (r*0.8, s*h*1.01)], c, d, n)
    for i in range(grousers):
        a = 360.0*i/grousers; q = rot("x", a) if axis == "x" else rot("z", a)
        s = (w*0.92, r*0.07, r*0.06) if axis == "x" else (r*0.06, r*0.07, w*0.92)
        m(tyre).obox(tuple(c[k] + app(q, (0, r, 0))[k] for k in range(3)), s, q)
    for k, mesh in m.parts.items():
        for piece in mesh.g[had.get(k, 0):]: piece[2] = f"wheel{len(m.wheels)}"
    m.wheels.append({"c": tuple(c), "r": r, "w": w, "grousers": grousers, "axis": axis})

def dish(m, c, r, toward=(0, 0.5, -1), look="White", n=14):
    """A dish antenna whose bowl opens toward a direction, with its feed."""
    d = unit(toward)
    m(look, True).turn([(0, 0), (r*0.5, r*0.07), (r*0.85, r*0.2), (r, r*0.3)], c, d, n)
    m("Grey").cyl(c, tuple(c[i] + d[i]*r*0.45 for i in range(3)), r*0.05, 6)

def panel(m, c, s, look="Solar", frame="Metal", r=None, t=0.02):
    """A flat panel with a thin frame behind it; s = (width, height, 0) in its own plane before turning."""
    r = r or rot("y", 0)
    m(look).obox(c, (s[0], s[1], t), r)
    back = app(r, (0, 0, t))
    m(frame).obox(tuple(c[i] + back[i] for i in range(3)), (s[0]*1.02, s[1]*1.02, t), r)

def pad_foot(m, top, foot, r=0.2, look="Metal", leg=0.05):
    m(look).cyl(top, (foot[0], foot[1] + 0.05, foot[2]), leg, 8)
    m(look).turn([(0, 0), (r, 0), (r, 0.03), (r*0.4, 0.07), (0, 0.07)], foot, (0, 1, 0), 10)

def hull_z(m, look, c, r, z0, z1, dome=0.35, n=24, smooth=True):
    """A pressure hull lying along Z from z0 to z1, with shallow domed ends."""
    l = z1 - z0; e = r*dome
    prof = [(0, 0), (r*0.5, e*0.15), (r*0.85, e*0.55), (r, e), (r, l-e), (r*0.85, l-e*0.55), (r*0.5, l-e*0.15), (0, l)]
    m(look, smooth).turn(prof, (c[0], c[1], z0), (0, 0, 1), n)

# ---------------------------------------------------------------- the models
def astronaut(r):
    m = Model(); k = r["height_m"]/1.9; w = r["width_m"]/0.8; W, D = m("White", True), m("White")
    for s in (-1, 1):
        x = s*0.13*w
        D.box((x, 0.06*k, -0.03*k), (0.14*w, 0.12*k, 0.3*k))                                   # boot
        W.cyl((x, 0.1*k, 0), (x*0.95, 0.88*k, 0), 0.1*k, 10, 0.11*k)                           # leg
        m("Grey", True).turn([(0.105*k, -0.03*k), (0.105*k, 0.03*k)], (x, 0.5*k, 0), (0, 1, 0), 10)   # knee ring
        sh, el, ha = (s*0.25*w, 1.42*k, 0), (s*0.315*w, 1.13*k, -0.02*k), (s*0.32*w, 0.86*k, -0.1*k)
        W.ball(sh, 0.1*k, 8, 5); W.tube([sh, el, ha], 0.07*k); m("Grey", True).ball(ha, 0.08*k, 8, 5)
    W.turn([(0, 0.8*k), (0.2*k, 0.82*k), (0.23*k, 1.0*k), (0.25*k, 1.3*k), (0.2*k, 1.5*k), (0.12*k, 1.56*k), (0, 1.56*k)], (0, 0, 0), (0, 1, 0), 14, squash=(w, 0.8))
    m("Grey").box((0, 1.27*k, -0.225*k), (0.24*w, 0.16*k, 0.06*k))                               # chest controls
    D.box((0, 1.28*k, 0.25*k), (0.46*w, 0.78*k, 0.2*k))                                      # life-support backpack
    m("Grey").box((0, 1.69*k, 0.28*k), (0.3*w, 0.06*k, 0.1*k))
    W.ball((0, 1.7*k, 0.0), 0.2*k, 20, 12)                                                     # helmet
    m("Visor", True).ball((0, 1.71*k, -0.1*k), 0.135*k, 20, 12, (1.05, 0.95, 0.9))
    m("Lamp").box((0.17*w, 1.76*k, -0.08*k), (0.05*k, 0.05*k, 0.06*k)); m("Lamp").box((-0.17*w, 1.76*k, -0.08*k), (0.05*k, 0.05*k, 0.06*k))
    m("Red").box((0, 1.6*k, 0.352*k), (0.3*w, 0.04*k, 0.01*k))                                # commander's stripe
    return m

def seat(m, x, y, z, k=1.0, look="Dark"):
    m(look).box((x, y + 0.05*k, z), (0.5*k, 0.1*k, 0.5*k))
    m(look).obox((x, y + 0.42*k, z + 0.27*k), (0.5*k, 0.75*k, 0.08*k), rot("x", -12))
    m("Metal").box((x, y - 0.15*k, z), (0.1*k, 0.3*k, 0.1*k))

def ltv_clv1(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.2*W, 0.17*W; ax = hw - ww/2; az = hl - rw - 0.06*L
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(m, (sx*ax, rw, sz*az), rw, ww, 20)
            m("Grey").cyl((sx*(ax - ww*0.5), rw, sz*az), (sx*0.2*W, rw*1.25, sz*az*0.72), 0.05*W, 8)        # suspension arm
            m("White").obox((sx*ax, rw*2.12, sz*az), (ww*1.05, 0.03*W, rw*2.0), rot("x", 0))               # fender
    y0, y1 = rw*0.95, rw*1.55
    m("White").slab([(-0.27*W, -hl*0.97), (0.27*W, -hl*0.97), (0.3*W, -az*0.4), (0.3*W, az*0.5), (0.27*W, hl), (-0.27*W, hl), (-0.3*W, az*0.5), (-0.3*W, -az*0.4)], y0, y1)
    m("Grey").box((0, y1 + 0.02, -hl*0.55), (0.5*W, 0.04, 0.3*L))                                          # foot deck
    for sx in (-1, 1): seat(m, sx*0.14*W, y1 + 0.3, -0.03*L, 0.42*W/1.0)
    m("Grey").cyl((0, y1, -0.2*L), (0, y1 + 0.55, -0.16*L), 0.03, 6); m("Dark").box((0, y1 + 0.58, -0.16*L), (0.3, 0.06, 0.12))  # hand controller
    m("Metal").tube([(-0.27*W, y1, 0.09*L), (-0.27*W, y1 + 1.25, 0.11*L), (0.27*W, y1 + 1.25, 0.11*L), (0.27*W, y1, 0.09*L)], 0.03, 6)   # roll hoop
    m("White").box((0, y1 + 0.3, 0.3*L), (0.52*W, 0.6, 0.3*L))                                             # battery and avionics box
    panel(m, (0, y1 + 0.66, 0.3*L), (0.56*W, 0.3*L, 0), r=rot("x", -80))                                   # solar array over the radiator
    m("Lamp").box((-0.2*W, y1 - 0.1, -hl*0.975), (0.14, 0.08, 0.03)); m("Lamp").box((0.2*W, y1 - 0.1, -hl*0.975), (0.14, 0.08, 0.03))
    m("Metal").box((0, y0 + 0.1, hl - 0.03), (0.5*W, 0.08, 0.06))
    mast = (0.2*W, y1 + 0.6, 0.42*L)
    m("Metal").cyl(mast, (mast[0], H - 0.42, mast[2]), 0.035, 8)
    dish(m, (mast[0], H - 0.36, mast[2]), 0.36, (0, 1, -0.25)); m("Grey").cyl((mast[0], H - 0.36, mast[2]), (mast[0], H, mast[2]), 0.012, 5)   # antenna
    m("Dark").box((-0.2*W, y1 + 1.0, 0.42*L), (0.22, 0.12, 0.12)); m("Metal").cyl((-0.2*W, y1 + 0.6, 0.42*L), (-0.2*W, y1 + 0.95, 0.42*L), 0.025, 6)  # camera
    return m

def ltv_pegasus(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.135*L, 0.11*L; ax = 0.3*W; az = hl - rw - 0.04*L; bw = ax - ww*0.6
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(m, (sx*ax, rw, sz*az), rw, ww, 20, trim="Copper")
            m("Grey").cyl((sx*(ax - ww*0.5), rw, sz*az), (sx*bw*0.7, rw*1.3, sz*az*0.75), 0.05, 8)
            m("Grey").obox((sx*ax, rw*2.15, sz*az), (ww*1.1, 0.04, rw*1.9), rot("x", 0))
    y0, y1 = rw*1.0, rw*1.7
    m("White").side([(-hl, y0 + 0.1), (-hl, y1 - 0.12), (-hl*0.8, y1), (hl*0.95, y1), (hl, y1 - 0.1), (hl, y0 + 0.05), (hl*0.8, y0), (-hl*0.85, y0)], -bw, bw)
    m("Grey").side([(-hl*0.99, y1 - 0.1), (-hl*0.62, y1 + 0.32), (-hl*0.5, y1 + 0.32), (-hl*0.5, y1)], -bw*0.9, bw*0.9)   # dashboard cowl
    for sx in (-1, 1): seat(m, sx*bw*0.5, y1 + 0.28, -0.05*L, 0.9)
    m("Metal").tube([(-bw, y1, 0.1*L), (-bw, y1 + 1.2, 0.12*L), (bw, y1 + 1.2, 0.12*L), (bw, y1, 0.1*L)], 0.03, 6)
    m("White").box((0, y1 + 0.28, 0.31*L), (bw*1.9, 0.56, 0.32*L)); m("Radiator").box((0, y1 + 0.57, 0.31*L), (bw*1.7, 0.02, 0.28*L))
    for sx in (-1, 1):                                                                                      # solar arrays out to both sides
        x0, x1, y = sx*bw, sx*hw, y1 + 0.62
        m("Metal").cyl((x0, y, 0.31*L), (sx*(hw - 0.02), y + 0.24, 0.31*L), 0.025, 6)
        q = rot("z", sx*15)
        for i in range(2):
            cx = x0 + (x1 - x0)*(0.27 + 0.48*i)
            m("Solar").obox((cx, y + 0.06 + abs(cx - x0)*0.268, 0.31*L), (abs(x1 - x0)*0.46, 0.02, 0.34*L), q)
    m("Lamp").box((-bw*0.6, y1 - 0.2, -hl - 0.005), (0.16, 0.07, 0.03)); m("Lamp").box((bw*0.6, y1 - 0.2, -hl - 0.005), (0.16, 0.07, 0.03))
    mast = (0, y1 + 0.56, 0.38*L)
    m("Metal").cyl(mast, (0, H - 0.4, mast[2]), 0.035, 8); dish(m, (0, H - 0.4, mast[2]), 0.36, (0, 1, -0.2)); m("Grey").cyl((0, H - 0.4, mast[2]), (0, H, mast[2]), 0.012, 5)
    return m

def pressurized_rover(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.125*L, 0.115*L; ax = hw - ww/2; bw = 0.31*W; yb = rw*1.35; top = H - 0.3
    for sx in (-1, 1):
        for z in (-(hl - rw - 0.02), 0.0, hl - rw - 0.02):
            wheel(m, (sx*ax, rw, z), rw, ww, 22)
            m("Grey").cyl((sx*(ax - ww*0.5), rw, z), (sx*bw*0.9, yb + 0.35, z*0.82), 0.12, 8)            # wheel arm
            m("Metal").cyl((sx*(ax - ww*0.3), rw*1.9, z), (sx*bw*0.95, yb + 0.9, z*0.82), 0.05, 6)        # damper
    body = [(-hl, yb + 0.25), (-hl, yb + 0.95), (-hl*0.72, top - 0.15), (-hl*0.55, top), (hl*0.8, top), (hl, top - 0.5), (hl, yb + 0.1), (hl*0.85, yb), (-hl*0.85, yb)]
    m("White").side(body, -bw, bw)
    m("Glass").side([(-hl - 0.01, yb + 1.0), (-hl*0.735, top - 0.22), (-hl*0.72, top - 0.2), (-hl*0.99, yb + 1.05)], -bw*0.86, bw*0.86)   # windscreen
    for sx in (-1, 1):
        m("Glass").box((sx*(bw + 0.005), top - 0.75, -hl*0.45), (0.02, 0.6, hl*0.42))                     # side window
        m("Glass").box((sx*(bw + 0.005), top - 0.75, hl*0.1), (0.02, 0.5, hl*0.3))
        m("Grey").box((sx*(bw + 0.01), yb + 1.05, hl*0.55), (0.03, 1.5, 0.95))                            # side hatch
        m("Radiator").box((sx*(bw + 0.02), yb + 0.5, -hl*0.1), (0.04, 0.55, hl*0.9))
        m("Lamp").box((sx*bw*0.7, yb + 0.6, -hl - 0.01), (0.3, 0.14, 0.03))
    m("Grey", True).turn([(0.62, 0), (0.62, 0.14), (0.5, 0.14)], (0, yb + 1.2, hl - 0.02), (0, 0, 1), 16)  # docking ring at the back
    m("Dark").turn([(0, 0.1), (0.5, 0.1)], (0, yb + 1.2, hl - 0.02), (0, 0, 1), 16)
    m("Solar").box((0, top + 0.06, hl*0.1), (bw*1.8, 0.05, hl*1.1)); m("Metal").box((0, top + 0.02, hl*0.1), (bw*1.86, 0.04, hl*1.14))   # folded solar array
    dish(m, (bw*0.5, H - 0.24, -hl*0.42), 0.3, (0, 1, -0.3)); m("Metal").cyl((bw*0.5, top, -hl*0.42), (bw*0.5, H - 0.24, -hl*0.42), 0.03, 6)
    m("Grey").cyl((-bw*0.5, top, -hl*0.42), (-bw*0.5, H, -hl*0.42), 0.02, 6); m("Dark").box((-bw*0.5, top + 0.12, -hl*0.5), (0.3, 0.16, 0.2))
    return m

def habitat_mph(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    R = r["specs"]["hull_diameter_m"]/2; rw, ww = 0.26*R*1.4, 0.3*R; cy = rw*2 + 0.12 + R; ax = hw - ww/2
    hull_z(m, "White", (0, cy, 0), R, -hl, hl, 0.4, 28)
    for z in (-hl*0.55, 0.0, hl*0.55): m("Grey", True).turn([(R*1.012, -0.06), (R*1.012, 0.06)], (0, cy, z), (0, 0, 1), 28)   # hull rings
    m("Grey", True).turn([(0.55, 0), (0.55, 0.12), (0.42, 0.12)], (0, cy, -hl - 0.1), (0, 0, 1), 16); m("Dark").turn([(0, 0.02), (0.42, 0.02)], (0, cy, -hl - 0.1), (0, 0, 1), 16)   # hatch
    for sx in (-1, 1):
        m("Metal").box((sx*R*0.55, cy - R - 0.02, 0), (0.16, 0.16, L*0.8))                                # chassis rails
        for z in (-hl*0.66, 0.0, hl*0.66):
            wheel(m, (sx*ax, rw, z), rw, ww, 18)
            m("Grey").cyl((sx*(ax - ww*0.5), rw, z), (sx*R*0.55, cy - R, z), 0.09, 8)
        m("Radiator").obox((sx*R*0.84, cy + R*0.61, 0), (0.04, R*0.62, L*0.55), rot("z", sx*36))          # body radiators lying on the hull
        for z in (-hl*0.3, hl*0.3): m("Glass").obox((sx*R*1.0, cy + R*0.1, z), (0.03, 0.34, 0.34), rot("z", -sx*6))
    for z in (-hl*0.5, hl*0.5):                                                                           # solar panels that rise from the roof
        m("Metal").cyl((0, cy + R - 0.02, z), (0, H, z), 0.05, 8)
        for sx in (-1, 1): panel(m, (sx*W*0.2, (cy + R + 0.25 + H)/2, z), (W*0.36, H - cy - R - 0.3, 0))
        m("Metal").box((0, cy + R + 0.2, z), (W*0.76, 0.05, 0.05))
    dish(m, (0, cy + R + 0.3, 0), 0.4, (0, 1, 0.15)); m("Metal").cyl((0, cy + R - 0.02, 0), (0, cy + R + 0.3, 0), 0.04, 6)
    return m

def habitat_us(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw = W/2
    deck, core = 0.2*H, 0.33*W; zf = -(L - hw)                                                           # front reach of the airlock stairs
    m("Grey").slab(circle(core*1.05, 8, math.pi/8), deck - 0.35, deck)                                    # landing base
    for a in (45, 135, 225, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); f = (hw - 0.4)*math.sqrt(2)
        pad_foot(m, (c*core*1.0, deck - 0.1, s*core*1.0), (c*f*1.0, 0, s*f*1.0), 0.4, "Metal", 0.1)
        m("Metal").cyl((c*core*0.9, deck*0.4, s*core*0.9), (c*f*0.93, 0.25, s*f*0.93), 0.06, 6)
    for i in range(4): m("Gold", True).ball((core*0.6*math.cos(i*math.pi/2), deck*0.55, core*0.6*math.sin(i*math.pi/2)), deck*0.3, 10, 6)   # tanks under the deck
    m("White", True).turn([(0, deck), (core, deck), (core, deck + 0.22*H)], (0, 0, 0), (0, 1, 0), 28)     # rigid lower floor
    y0 = deck + 0.22*H; hs = H*0.93 - y0; rb = 0.44*W
    soft = [(core, 0), (rb*0.93, hs*0.1), (rb, hs*0.3), (rb, hs*0.62), (rb*0.9, hs*0.82), (rb*0.62, hs*0.95), (0.6, hs)]
    m("Tan", True).turn(soft, (0, y0, 0), (0, 1, 0), 28)                                                  # inflated upper floors
    for f in (0.2, 0.46, 0.72): m("Grey", True).turn([(rb*1.008, hs*f - 0.05), (rb*1.008, hs*f + 0.05)] if 0.3 <= f <= 0.62 else [(rb*(0.975 if f < 0.3 else 0.955), hs*f - 0.05), (rb*(0.975 if f < 0.3 else 0.955), hs*f + 0.05)], (0, y0, 0), (0, 1, 0), 28)
    for a in range(0, 360, 45):
        c, s = math.cos(math.radians(a + 22.5)), math.sin(math.radians(a + 22.5))
        m("Glass").obox((c*rb*1.0, y0 + hs*0.46, s*rb*1.0), (0.05, 0.5, 0.5), rot("y", -(a + 22.5)))
    m("Metal", True).turn([(0.6, 0), (0.6, 0.15), (0, 0.15)], (0, y0 + hs, 0), (0, 1, 0), 12)
    dish(m, (0, H - 0.4, 0), 0.4, (0.2, 1, -0.3)); m("Metal").cyl((0, y0 + hs, 0), (0, H - 0.4, 0), 0.04, 6); m("Grey").cyl((0.5, y0 + hs, 0.3), (0.5, H, 0.3), 0.015, 5)
    ay, ar, az = deck + 1.25, 1.1, zf + 1.3                                                               # airlock
    hull_z(m, "White", (0, ay, 0), ar, az, -core*0.85, 0.3, 18)
    m("Grey", True).turn([(0.6, 0), (0.6, 0.1), (0.48, 0.1)], (0, ay, az - 0.08), (0, 0, 1), 14); m("Dark").turn([(0, 0.03), (0.48, 0.03)], (0, ay, az - 0.08), (0, 0, 1), 14)
    m("Metal").box((0, deck - 0.02, az - 0.45), (1.6, 0.06, 0.9))                                         # porch
    n = 7
    for i in range(n): m("Metal").box((0, (deck - 0.05)*(1 - (i + 1)/(n + 1)), az - 0.9 - (i + 0.5)*(az - 0.9 - zf)/n), (1.2, 0.04, (az - 0.9 - zf)/n*0.8))
    for sx in (-1, 1):
        m("Metal").tube([(sx*0.62, 0, zf + 0.03), (sx*0.62, deck - 0.05, az - 0.9), (sx*0.78, deck, az)], 0.03, 5)
        m("Metal").tube([(sx*0.78, deck + 0.9, az), (sx*0.78, deck + 0.9, az - 0.88), (sx*0.62, 0.9, zf + 0.03), (sx*0.62, 0, zf + 0.03)], 0.02, 5)
        m("Metal").cyl((sx*0.78, deck, az - 0.88), (sx*0.78, deck + 0.9, az - 0.88), 0.02, 5)
        m("Radiator").obox((sx*(core + 0.32), deck + 0.11*H, core*0.5), (0.04, 0.19*H, core*0.9), rot("y", sx*25))   # radiators
    return m

def lunar_reactor_1(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2; deck = 0.11*H
    m("Grey").slab(circle(hl*0.7, 8, math.pi/8), deck - 0.2, deck)
    for a in (45, 135, 225, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); f = (hl - 0.28)*math.sqrt(2)
        pad_foot(m, (c*hl*0.65, deck - 0.05, s*hl*0.65), (c*f, 0, s*f), 0.28, "Metal", 0.06)
    m("Dark", True).turn([(0, deck), (hl*0.4, deck), (hl*0.4, deck + 0.14*H), (hl*0.33, deck + 0.17*H), (0, deck + 0.17*H)], (0, 0, 0), (0, 1, 0), 18)   # reactor and shield
    m("Metal", True).turn([(hl*0.3, 0), (hl*0.3, 0.05*H), (hl*0.12, 0.09*H), (hl*0.12, 0.2*H)], (0, deck + 0.17*H, 0), (0, 1, 0), 14)                # heat exchanger
    m("Gold", True).turn([(0, 0), (0.24, 0.05), (0.24, 0.85), (0, 0.9)], (-0.45, deck + 0.28, hl*0.52), (1, 0, 0), 12)                                 # turbine and generator
    m("White").box((hl*0.48, deck + 0.3, -hl*0.3), (0.5, 0.6, 0.7))                                                                                  # power box
    m("Orange").box((hl*0.48, deck + 0.3, -hl*0.3 - 0.36), (0.3, 0.3, 0.01))
    m("Dark").tube([(hl*0.48, deck + 0.1, -hl*0.65), (hl*0.9, 0.04, -hl*0.9), (hl*0.95, 0.04, -hl)], 0.035, 6)                                       # power cable
    q = [(-0.16, -0.16), (0.16, -0.16), (0.16, 0.16), (-0.16, 0.16)]
    truss(m("Metal"), q, deck + 0.37*H*0.5, H, 0.9, 0.04, 0.025)                                                                                     # mast
    y0, y1 = deck + 0.27*H, H - 0.08
    for sx in (-1, 1):
        m("Metal").cyl((sx*0.16, y1 - 0.05, 0), (sx*hw, y1 - 0.05, 0), 0.05, 8); m("Metal").cyl((sx*0.16, y0 + 0.05, 0), (sx*hw, y0 + 0.05, 0), 0.05, 8)   # manifolds
        n = 4; w = (hw - 0.3)/n
        for i in range(n):
            cx = sx*(0.3 + w*(i + 0.5))
            m("Radiator").box((cx, (y0 + y1)/2, 0), (w*0.94, y1 - y0 - 0.2, 0.04))
            for j in range(3): m("Grey").box((cx, y0 + 0.1 + (y1 - y0 - 0.2)*(j + 0.5)/3, 0), (w*0.96, 0.03, 0.06))
        m("Metal").cyl((sx*hw*0.55, y0 + 0.05, 0), (sx*hl*0.45, deck, 0), 0.03, 6)
    return m

def solar_station(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    b = hl*0.55
    m("Gold").box((0, 0.95, 0), (b*2, 0.9, b*2)); m("White").box((0, 1.42, 0), (b*2.04, 0.06, b*2.04))                     # base with the batteries
    m("Radiator").box((0, 0.95, b + 0.02), (b*1.6, 0.7, 0.03)); m("Dark").box((b*0.4, 0.9, -b - 0.02), (0.5, 0.4, 0.03))
    for sx in (-1, 1):
        for sz in (-1, 1):
            pad_foot(m, (sx*b*0.9, 0.7, sz*b*0.9), (sx*(hl - 0.22), 0, sz*(hl - 0.22)), 0.22, "Metal", 0.05)
            m("Metal").cyl((sx*b*0.9, 1.3, sz*b*0.9), (sx*(hl - 0.3), 0.15, sz*(hl - 0.3)), 0.03, 6)
    m("Copper", True).turn([(0, 0), (0.4, 0), (0.4, 0.05), (0, 0.05)], (-b*0.3, 0.47, -hl + 0.42), (0, 0, -1), 14)          # wireless power pad, clear of the ground
    m("Metal").cyl((-b*0.3, 0.47, -hl + 0.42), (-b*0.3, 0.6, -b), 0.03, 6)
    ya = 0.29*H; seg = 4
    for i in range(seg): m("Metal", True).cyl((0, 1.45 + (H - 0.5 - 1.45)*i/seg, 0), (0, 1.45 + (H - 0.5 - 1.45)*(i + 1)/seg + 0.05, 0), 0.13 - 0.02*i, 10)   # telescoping mast
    m("Grey", True).turn([(0.24, 0), (0.24, 0.2), (0.14, 0.2)], (0, 1.45, 0), (0, 1, 0), 12)                                # turning ring
    top = H - 0.55
    for sx in (-1, 1):
        m("Metal").cyl((0, top, 0.14), (sx*hw, top, 0.14), 0.04, 6); m("Metal").cyl((0, ya, 0.14), (sx*hw, ya, 0.14), 0.04, 6)
        n = 6; h = (top - ya - 0.1)/n
        for i in range(n): m("Solar").box((sx*(0.17 + (hw - 0.2)/2), ya + 0.05 + h*(i + 0.5), 0.14), (hw - 0.2, h*0.95, 0.02))
        m("Tan").box((sx*(0.17 + (hw - 0.2)/2), (ya + top)/2, 0.165), (hw - 0.2, top - ya - 0.1, 0.01))                     # back of the blanket
    m("White").box((0, H - 0.4, 0), (0.3, 0.25, 0.3)); m("White").obox((0, H - 0.4, -0.2), (0.5, 0.3, 0.04), rot("x", 0))   # radio relay on top
    m("Grey").cyl((0.1, H - 0.3, 0), (0.1, H, 0), 0.015, 5); m("Grey").cyl((-0.1, H - 0.3, 0), (-0.1, H - 0.1, 0), 0.015, 5)
    return m

def comm_tower(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    m("White").box((0, 0.8, 0), (1.1, 1.0, 1.1)); m("Gold").box((0, 0.27, 0), (1.0, 0.1, 1.0))
    panel(m, (0, 1.0, -0.75), (1.4, 1.0, 0), r=rot("x", 20)); m("Radiator").box((0.56, 0.85, 0), (0.02, 0.7, 0.8))
    for sx in (-1, 1):
        for sz in (-1, 1):
            pad_foot(m, (sx*0.5, 0.4, sz*0.5), (sx*(hw - 0.2), 0, sz*(hl - 0.2)), 0.2, "Metal", 0.05)
            m("Grey").cyl((sx*(hw - 0.2), 0.08, sz*(hl - 0.2)), (sx*0.16, H*0.62, sz*0.16), 0.012, 4)                      # stay wire
    q = [(-0.18, -0.18), (0.18, -0.18), (0.18, 0.18), (-0.18, 0.18)]
    truss(m("Metal"), q, 1.3, H - 1.2, 0.8, 0.035, 0.02)
    for a in (0, 120, 240):                                                                                                # three sector aerials
        c, s = math.cos(math.radians(a - 90)), math.sin(math.radians(a - 90))
        m("White").obox((c*0.42, H - 2.0, s*0.42), (0.32, 1.5, 0.12), rot("y", 90 - a + 90))
        m("Metal").cyl((c*0.18, H - 2.0, s*0.18), (c*0.4, H - 2.0, s*0.4), 0.025, 5)
    dish(m, (0.5, H - 3.6, 0), 0.45, (1, 0.25, -0.3)); m("Metal").cyl((0.18, H - 3.6, 0), (0.5, H - 3.6, 0), 0.03, 5)        # link to orbit
    m("Metal").cyl((0, H - 1.2, 0), (0, H - 0.08, 0), 0.03, 6); m("Lamp", True).ball((0, H - 0.06, 0), 0.06, 8, 4)
    return m

def moonfall_drone(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; R = W/2; s = r["specs"]
    yb, yt = 0.3*H, 0.62*H
    m("Gold").slab(circle(R*0.52, 6), yb, yt)                                                                              # body
    m("Solar").slab(circle(R*math.cos(math.pi/12)*0 + R, 12, math.pi/12), yt + 0.03, yt + 0.06); m("Metal").slab(circle(R*0.99, 12, math.pi/12), yt, yt + 0.03)   # solar panel deck
    for i in range(s["engines"]):
        a = 2*math.pi*(i + 0.5)/s["engines"]; c = (R*0.36*math.cos(a), 0, R*0.36*math.sin(a))
        m("Dark", True).turn([(0.075, 0.1*H), (0.035, yb - 0.02), (0.045, yb)], c, (0, 1, 0), 10)                          # engine
    for i in range(s["legs"]):
        a = math.radians(-90 + 360.0*i/s["legs"]); c, sn = math.cos(a), math.sin(a); f = R - 0.12
        pad_foot(m, (c*R*0.5, yt - 0.05, sn*R*0.5), (c*f, 0, sn*f), 0.12, "Metal", 0.03)
        for d in (-1, 1): m("Metal").cyl((c*R*0.45 - d*sn*0.25, yb + 0.03, sn*R*0.45 + d*c*0.25), (c*f*0.96, 0.1, sn*f*0.96), 0.018, 5)
        b = a + math.pi/s["legs"]; m("White", True).ball((R*0.6*math.cos(b), (yb + yt)/2, R*0.6*math.sin(b)), R*0.2, 10, 6)   # propellant tank
    m("Metal").cyl((R*0.3, yt + 0.06, -R*0.3), (R*0.3, H - 0.14, -R*0.3), 0.02, 6); m("Dark").box((R*0.3, H - 0.07, -R*0.3), (0.22, 0.14, 0.14))   # camera head
    m("Lamp").box((R*0.3, H - 0.07, -R*0.3 - 0.075), (0.16, 0.06, 0.01))
    m("Grey").cyl((-R*0.4, yt + 0.06, R*0.2), (-R*0.4, H - 0.1, R*0.2), 0.012, 5)
    for i in range(4): a = math.pi/4 + i*math.pi/2; m("Dark").box((R*0.5*math.cos(a)*0.95, yb + 0.12, R*0.5*math.sin(a)*0.95), (0.1, 0.1, 0.1))
    return m

def viper(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.15*W, 0.12*W; ax = hw - ww/2; az = hl - rw; bw, bl = 0.33*W, 0.4*L; y0, y1 = rw*1.7, rw*1.7 + 0.3*H
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(m, (sx*ax, rw, sz*az), rw, ww, 16, grousers=12, tyre="Metal", hub="Grey")
            m("Grey").tube([(sx*(ax - ww*0.55), rw, sz*az), (sx*(ax - ww*0.75), rw*2.2, sz*az*0.95), (sx*bw, y0 + 0.1, sz*bl*0.8)], 0.035, 6)
    m("Gold").box((0, (y0 + y1)/2, 0), (bw*2, y1 - y0, bl*2)); m("Radiator").box((0, y1 + 0.02, 0.05*L), (bw*1.9, 0.04, bl*1.7))
    for sx in (-1, 1): panel(m, (sx*(bw + 0.07), (y0 + y1)/2 + 0.08, 0), (bl*2.0, (y1 - y0)*1.15, 0), r=mul(rot("y", -sx*90), rot("x", -12)))   # side solar panels
    panel(m, (0, (y0 + y1)/2 + 0.08, bl + 0.07), (bw*2.0, (y1 - y0)*1.15, 0), r=mul(rot("y", 180), rot("x", -12)))                              # rear solar panel
    mz = -bl*0.8
    m("Metal").cyl((0, y1, mz), (0, H - 0.16, mz), 0.04, 8); m("Dark").box((0, H - 0.08, mz), (0.62, 0.16, 0.14))                              # mast and camera bar
    for sx in (-1, 1): m("Lamp").box((sx*0.2, H - 0.08, mz - 0.075), (0.12, 0.1, 0.01))
    dish(m, (0.22, y1 + (H - y1)*0.55, mz), 0.2, (0.3, 0.6, -1)); m("Metal").cyl((0, y1 + (H - y1)*0.55, mz), (0.22, y1 + (H - y1)*0.55, mz), 0.02, 5)
    d = r["specs"]["drill_m"]
    m("Metal").cyl((0, 0.12, 0.02), (0, 0.12 + d, 0.02), 0.035, 8); m("Grey").box((0, y0 - 0.06, 0.02), (0.2, 0.12, 0.2))                      # the drill, stowed through the body
    for sx in (-1, 1): m("Lamp").box((sx*bw*0.7, y0 + 0.12, -bl - 0.01), (0.1, 0.07, 0.02))
    return m

def rtg(m, c, axis, dia, length, fins=8):
    """A radioisotope generator: a dark can with cooling fins along it."""
    d = unit(axis); q = y_to(d); rc = dia*0.3
    m("Dark", True).turn([(0, 0), (rc, 0), (rc, length), (0, length)], c, d, 12)
    for i in range(fins):
        f = mul(q, rot("y", 360.0*i/fins)); o = app(f, ((rc + dia/2)/2, length/2, 0))
        m("Grey").obox(tuple(c[k] + o[k] for k in range(3)), (dia/2 - rc, length*0.92, 0.012), f)

def promise_rover(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw = r["specs"]["wheel_diameter_m"]/2; ww = 0.4; ax = hw - ww/2; zs = (-(hl - rw), -0.07*L, 0.3*L)
    bw, y0, y1, z0, z1 = 0.27*W, 0.6, 1.05, -0.36*L, 0.22*L
    for sx in (-1, 1):
        for z in zs: wheel(m, (sx*ax, rw, z), rw, ww, 16, grousers=14, tyre="Metal", hub="Dark")
        xi = sx*(ax - ww*0.62); piv, bog = (sx*(bw + 0.12), 0.85, -0.05*L), (xi, 0.62, 0.12*L)                               # rocker and bogie
        m("Dark").tube([(xi, rw, zs[0]), (xi, 0.75, zs[0]*0.8), piv, bog], 0.045, 6)
        m("Dark").tube([(xi, rw, zs[1]), bog, (xi, rw, zs[2])], 0.04, 6); m("Dark").cyl((sx*bw, 0.85, -0.05*L), piv, 0.05, 6)
        for z in zs: m("Dark").cyl((xi, rw, z), (sx*(ax - ww*0.3), rw, z), 0.05, 6)
        m("Gold").obox((sx*(bw*0.75), 1.02, z1 + 0.26), (0.5, 0.04, 0.5), rot("x", -28))                                     # heat exchanger plates
    m("White").box((0, (y0 + y1)/2, (z0 + z1)/2), (bw*2, y1 - y0, z1 - z0)); m("Dark").box((0, y1 + 0.01, (z0 + z1)/2), (bw*1.96, 0.02, (z1 - z0)*0.98))
    g = r["specs"]["generator_diameter_m"]
    rtg(m, (0, 0.92, z1 + 0.02), (0, 0.5, 0.87), g, r["specs"]["generator_length_m"])                                                 # generator at the rear
    mx, mz = bw*0.7, z0 + 0.15
    m("White").cyl((mx, y1, mz), (mx, H - 0.2, mz), 0.045, 8); m("White").box((mx, H - 0.1, mz), (0.42, 0.2, 0.22))          # camera mast
    for dx in (-0.12, 0.12): m("Glass").box((mx + dx, H - 0.1, mz - 0.115), (0.09, 0.09, 0.01))
    m("Metal").slab(circle(0.3, 6), y1 + 0.3, y1 + 0.33); m("Metal").cyl((-bw*0.4, y1, z1 - 0.3), (-bw*0.4, y1 + 0.3, z1 - 0.3), 0.03, 6)   # high-gain aerial
    m("Metal").slab([(x - bw*0.4, z + z1 - 0.3) for x, z in circle(0.3, 6)], y1 + 0.3, y1 + 0.33)
    d = r["specs"]["drill_m"]
    m("Grey").box((-bw*0.55, y1 + 0.12, z0 + 0.2 + d/2), (0.16, 0.16, d + 0.25)); m("Metal").cyl((-bw*0.55, y1 + 0.12, z0 + 0.1), (-bw*0.55, y1 + 0.12, z0 + 0.1 + d), 0.03, 6)   # drill stowed on the deck
    m("Grey").box((0, y0 + 0.2, z0 - 0.1), (bw*1.2, 0.25, 0.2)); m("Lamp").box((0, y0 + 0.2, z0 - 0.205), (0.5, 0.08, 0.01))
    return m

def flip_rover(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.21*W, 0.18*W; ax = hw - ww/2; az = hl - rw; bw = ax - ww*0.75; y0, y1 = rw*1.1, rw*2.0
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(m, (sx*ax, rw, sz*az), rw, ww, 20)
            m("Grey").cyl((sx*(ax - ww*0.5), rw, sz*az), (sx*bw*0.8, y0 + 0.1, sz*az*0.6), 0.05, 8)
    m("White").side([(-hl*0.6, y0), (-hl*0.72, y0 + 0.12), (-hl*0.72, y1), (hl*0.72, y1), (hl*0.72, y0 + 0.12), (hl*0.6, y0)], -bw, bw)
    m("Gold").box((0, y1 + 0.13, 0.08*L), (bw*1.3, 0.26, 0.4*L))                                                           # payloads
    panel(m, (0, y1 + 0.45, 0.1*L), (bw*2.3, 0.55*L, 0), r=rot("x", -78))                                                  # solar array
    m("Radiator").box((0, y1 + 0.02, -hl*0.45), (bw*1.6, 0.04, 0.3))
    mz = -hl*0.55
    m("Metal").cyl((0, y1, mz), (0, H - 0.18, mz), 0.03, 8); m("Dark").box((0, H - 0.09, mz), (0.4, 0.18, 0.14))
    for sx in (-1, 1): m("Lamp").box((sx*0.12, H - 0.09, mz - 0.075), (0.1, 0.08, 0.01))
    m("Grey").cyl((bw*0.6, y1, hl*0.6), (bw*0.6, y1 + 0.7, hl*0.6), 0.012, 5)
    return m

def ipex_excavator(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.28*H, 0.14*W; ax = hw - ww/2; az = 0.17*L; bw = ax - ww*0.7; y0, y1 = 0.2*H, 0.56*H
    for sx in (-1, 1):
        for sz in (-1, 1): wheel(m, (sx*ax, rw, sz*az), rw, ww, 14, grousers=10, tyre="Metal", hub="Grey")
    m("White").box((0, (y0 + y1)/2, 0), (bw*2, y1 - y0, L*0.42)); m("Radiator").box((0, y1 + 0.005, 0), (bw*1.7, 0.01, L*0.3))
    rd = 0.36*H; zd = hl - rd; yd = rd + 0.03
    for sz in (-1, 1):
        for sx in (-1, 1): m("Metal").cyl((sx*bw*0.55, (y0 + y1)/2, sz*L*0.19), (sx*bw*0.55, yd, sz*zd), 0.02, 6)          # arm
        for sx in (-1, 1):                                                                                                  # two bucket drums at each end
            c = (sx*W*0.25, yd, sz*zd)
            m("Grey", True).turn([(0, -W*0.235), (rd*0.9, -W*0.235), (rd*0.9, W*0.235), (0, W*0.235)], c, (1, 0, 0), 12)
            for i in range(6):
                q = rot("x", 60*i + (30 if sx > 0 else 0)); o = app(q, (0, rd*0.9, 0))
                m("Dark").obox((c[0], c[1] + o[1], c[2] + o[2]), (W*0.4, rd*0.2, rd*0.3), q)                               # scoop
    m("Metal").cyl((0, y1, -L*0.1), (0, H - 0.06, -L*0.1), 0.012, 5); m("Dark").box((0, H - 0.03, -L*0.1), (0.2, 0.06, 0.06))   # stereo camera
    return m

def landing_pad(r):
    m = Model(); W, H = r["width_m"], r["height_m"]; ro = W/2; rp = r["specs"]["pad_diameter_m"]/2
    m("Sinter", True).turn([(0, 0), (rp, 0), (rp, 0.08), (0, 0.08)], (0, 0, 0), (0, 1, 0), 64)
    m("White").turn([(rp*0.86, 0.085), (rp*0.9, 0.085)], (0, 0, 0), (0, 1, 0), 64); m("White").turn([(rp*0.3, 0.085), (rp*0.33, 0.085)], (0, 0, 0), (0, 1, 0), 32)
    for a in (0, 90): m("White").obox((0, 0.085, 0), (rp*0.5, 0.004, rp*0.03), rot("y", a))
    ri = ro*0.78; rc0, rc1 = ri + (ro - ri)*0.42, ri + (ro - ri)*0.58
    prof = [(ri, 0), (rc0, H), (rc1, H), (ro, 0)]
    gap = math.radians(9)
    for i in range(4):                                                                                                      # four arcs of berm with gaps to drive through
        a0, a1 = i*math.pi/2 + gap, (i + 1)*math.pi/2 - gap
        sub = Mesh(); sub.lathe(prof[::-1], 20, a0, a1); m("Regolith", True).put(sub)
        for a, flip in ((a0, 1), (a1, -1)):
            c, s = math.cos(a), math.sin(a); e = [(q[0]*c, q[1], q[0]*s) for q in prof]
            m("Regolith").extrude(e, (-s*flip*0.01, 0, c*flip*0.01))
    for i in range(8):
        a = i*math.pi/4 + math.pi/8; c = (rp*1.08*math.cos(a), 0, rp*1.08*math.sin(a))
        m("Metal").cyl(c, (c[0], 0.6, c[2]), 0.04, 5); m("Lamp", True).ball((c[0], 0.66, c[2]), 0.09, 6, 4)                # edge lights
    return m

def rtg_station(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2; s = r["specs"]
    m("Grey").box((0, 0.24, 0), (W*0.9, 0.08, L*0.9))
    for sx in (-1, 1):
        for sz in (-1, 1): pad_foot(m, (sx*hw*0.8, 0.22, sz*hl*0.8), (sx*(hw - 0.1), 0, sz*(hl - 0.1)), 0.1, "Metal", 0.03)
    m("Metal", True).turn([(0.2, 0), (0.12, 0.22)], (-0.2, 0.28, 0.15), (0, 1, 0), 10)
    rtg(m, (-0.2, 0.5, 0.15), (0, 1, 0), s["generator_diameter_m"], s["generator_height_m"])
    m("White").box((0.42, 0.53, -0.3), (0.5, 0.5, 0.6)); m("Orange").box((0.42, 0.55, -0.605), (0.3, 0.2, 0.01)); m("Radiator").box((0.68, 0.53, -0.3), (0.02, 0.45, 0.55))
    m("Dark", True).turn([(0.1, -0.1), (0.2, -0.1), (0.2, 0.1), (0.1, 0.1)], (0.42, 0.48, 0.42), (1, 0, 0), 12)            # cable reel
    m("Metal").cyl((0.6, 0.28, 0.6), (0.6, H - 0.1, 0.6), 0.02, 6); m("Lamp", True).ball((0.6, H - 0.07, 0.6), 0.07, 8, 4)
    return m

def cargo_container(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    R = (H - 0.55)/2; cy = 0.45 + R
    hull_z(m, "White", (0, cy, 0), R, -hl*0.9, hl*0.9, 0.3, 22)
    for z in (-hl*0.45, hl*0.45): m("Grey", True).turn([(R*1.015, -0.05), (R*1.015, 0.05)], (0, cy, z), (0, 0, 1), 22)
    m("Grey", True).turn([(0.6, 0), (0.6, 0.12), (0.46, 0.12)], (0, cy, -hl - 0.0), (0, 0, 1), 14); m("Dark").turn([(0, 0.05), (0.46, 0.05)], (0, cy, -hl), (0, 0, 1), 14)
    for sx in (-1, 1):
        m("Metal").box((sx*(hw - 0.08), 0.3, 0), (0.16, 0.16, L)); m("Metal").box((sx*hw*0.55, 0.42, 0), (0.1, 0.1, L*0.8))
        for sz in (-1, 1):
            m("Metal").box((sx*(hw - 0.08), 0.11, sz*(hl - 0.12)), (0.16, 0.22, 0.24))
            m("Metal").cyl((sx*(hw - 0.08), 0.35, sz*hl*0.6), (sx*R*0.72, cy - R*0.6, sz*hl*0.6), 0.04, 5)
    for sz in (-1, 1): m("Metal").box((0, 0.3, sz*(hl - 0.08)), (W, 0.16, 0.16))
    for z in (-hl*0.45, hl*0.45): m("Orange").box((0, H - 0.05, z), (0.3, 0.1, 0.12))                                      # lifting points
    m("Blue").box((R*0.99 + 0.0, cy, 0), (0.04, 0.5, 0.9))
    return m

def logistics_pallet(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    for sx in (-1, 1): m("Metal").box((sx*(hw - 0.12), 0.07, 0), (0.24, 0.14, L))                                          # skids a rover's forks slide under
    m("Grey").box((0, 0.2, 0), (W, 0.12, L))                                                                              # deck
    for sx in (-1, 1):
        for sz in (-1, 1):
            m("Metal").box((sx*(hw - 0.04), (H + 0.26)/2, sz*(hl - 0.04)), (0.08, H - 0.26, 0.08))                         # corner posts
            m("Orange").box((sx*(hw - 0.04), H - 0.04, sz*(hl - 0.2)), (0.08, 0.08, 0.16))                                 # lifting points
    for sz in (-1, 1): m("Metal").box((0, H - 0.04, sz*(hl - 0.04)), (W, 0.08, 0.08))
    for sx in (-1, 1): m("Metal").box((sx*(hw - 0.04), H - 0.04, 0), (0.08, 0.08, L))
    bw, bh, bl = (W - 0.36)/2, 0.42, 0.5; z0 = -hl + 0.2 + bl/2                                                            # bags a suited astronaut can carry, two high
    for row in range(3):
        for sx in (-1, 1):
            for layer in range(2):
                look = "White" if (row + layer) % 2 == 0 else "Tan"
                m(look).box((sx*(bw/2 + 0.03), 0.26 + bh/2 + layer*(bh + 0.02), z0 + row*(bl + 0.04)), (bw, bh, bl))
                m("Blue").box((sx*(bw/2 + 0.03), 0.26 + bh/2 + layer*(bh + 0.02), z0 + row*(bl + 0.04) - bl/2 - 0.005), (bw*0.5, 0.06, 0.01))   # carrying strap
    tz = hl - 0.2 - 0.26; tr = 0.25                                                                                       # gas tanks across the back
    for k in range(2):
        y = 0.26 + tr + k*(2*tr + 0.04); x = hw - 0.3 - tr
        m("White", True).cyl((-x, y, tz), (x, y, tz), tr, 16)
        for sx in (-1, 1): m("White", True).ball((sx*x, y, tz), tr, 16, 6)
        m("Metal").box((0, y, tz), (0.1, 2*tr + 0.03, 2*tr + 0.03))
    m("Gold").box((0, 0.3, hl - 0.75), (W*0.7, 0.08, 0.2))                                                                # tie-down beam under foil
    m("Dark").box((0, 0.32, -hl + 0.01), (0.3, 0.12, 0.02))                                                                # power and data socket for the rover that carries it
    return m

def lunar_utility_vehicle(r):
    m = Model(); W, H, L = r["width_m"], r["height_m"], r["length_m"]; hw, hl = W/2, L/2
    rw, ww = 0.19*W, 0.17*W; ax = hw - ww/2; az = hl - rw - 0.03*L; bw = ax - ww*0.7; y0, y1 = rw*1.25, rw*1.75
    for sx in (-1, 1):
        for sz in (-1, 1):
            wheel(m, (sx*ax, rw, sz*az), rw, ww, 20)
            m("Grey").cyl((sx*(ax - ww*0.5), rw, sz*az), (sx*bw*0.8, y0, sz*az*0.7), 0.06, 8)
    m("White").box((0, (y0 + y1)/2, 0), (bw*2, y1 - y0, L)); m("Grey").box((0, y1 + 0.02, 0.12*L), (bw*2.1, 0.04, 0.7*L))   # flatbed
    m("White").box((0, y1 + 0.3, -hl*0.78), (bw*1.9, 0.6, hl*0.4)); m("Radiator").box((0, y1 + 0.61, -hl*0.78), (bw*1.7, 0.02, hl*0.34))
    m("Red").box((0, y1 + 0.3, -hl*0.985), (0.5, 0.3, 0.01)); m("White").box((0, y1 + 0.3, -hl*0.99), (0.14, 0.14, 0.012))
    for sx in (-1, 1): m("Lamp").box((sx*bw*0.7, y1 + 0.12, -hl - 0.005), (0.16, 0.08, 0.02))
    m("Gold").box((-bw*0.35, y1 + 0.44, 0.15*L), (bw*1.0, 0.8, 0.9)); m("White").box((-bw*0.35, y1 + 0.85, 0.15*L), (bw*1.04, 0.03, 0.94))   # cargo on the bed
    mx, mz = -bw*0.7, -hl*0.7
    m("Metal").cyl((mx, y1 + 0.6, mz), (mx, H - 0.16, mz), 0.035, 8); m("Dark").box((mx, H - 0.08, mz), (0.4, 0.16, 0.14))
    base = (bw*0.6, y1 + 0.04, hl*0.6); a, b, c = (bw*0.6, y1 + 0.95, hl*0.6), (bw*0.2, y1 + 1.3, 0.05*L), (bw*0.15, y1 + 0.95, -0.12*L)       # robotic arm
    m("White", True).tube([base, a, b, c], 0.06, 8)
    for p in (base, a, b, c): m("Grey", True).ball(p, 0.09, 8, 5)
    m("Metal").box((c[0], c[1] - 0.1, c[2]), (0.12, 0.14, 0.12))
    panel(m, (bw*0.2, y1 + 0.5, hl - 0.06), (bw*1.4, 0.9, 0), r=mul(rot("y", 180), rot("x", -10)))
    return m

MODELS = {"astronaut": astronaut, "ltv-clv1": ltv_clv1, "ltv-pegasus": ltv_pegasus, "pressurized-rover": pressurized_rover,
          "habitat-mph": habitat_mph, "habitat-us": habitat_us, "lunar-reactor-1": lunar_reactor_1, "solar-station": solar_station,
          "comm-tower": comm_tower, "moonfall-drone": moonfall_drone, "viper": viper, "promise-rover": promise_rover,
          "flip-rover": flip_rover, "ipex-excavator": ipex_excavator, "landing-pad": landing_pad, "rtg-station": rtg_station,
          "cargo-container": cargo_container, "logistics-pallet": logistics_pallet,
          "lunar-utility-vehicle": lunar_utility_vehicle}

def model(record):
    """The meshes of one record, standing on the ground at the centre of its footprint."""
    return MODELS[record["id"]](record).settle()

def meshes(m):
    """A model's meshes by name, as the component names them."""
    return [(look + ("Round" if smooth else ""), mesh) for (look, smooth), mesh in sorted(m.parts.items())]

def solids(record):
    """The collision shapes of one record's model (None for a fixed obstacle), made from its meshes."""
    return physics.solids_of(record, meshes(model(record)))

def component(record, drive=False):
    """The component of a record. A record that drives and that LunCoSim's brake holds is a vehicle; one that
    drives but does not hold is a plain body, and `drive` asks for its vehicle (see rovers.py)."""
    m = model(record); name = camel(record["id"]); path = "/" + name
    used = sorted({k[0] for k in m.parts}); static = bool(record["physics"].get("static"))
    plan = rovers.plan(record, m) if rovers.drivable(record) else None
    if plan and (drive or plan["hold"]["holds"]):           # an assembly of LunCoSim's mobility parts round the model
        api, head, attrs, kids, drawn, after, p = rovers.assembly(record, m, path, plan)
        body = attrs + looks(path, *[material(k) for k in used]) + kids + physics.render(drawn) + after
        doc = (f"{record['name']}: generated by tools/build/hardware_surface.py and rovers.py from data/hardware/surface.json. A vehicle of "
               f"{record['physics']['mass_kg']} kg on {len(p['wheels'])} driven wheels, built from LunCoSim's mobility components (docs/PHYSICS.md).")
        return layer(name, prim("Xform", name, body, api, refs=f"@{rovers.LIB}/drive_laws/modelica_skid.usda@</DriveLaw>", meta=head), doc.replace('"', "'"))
    api, attrs, kids = physics.body(path, record, physics.solids_of(record, meshes(m)))
    drawn = "".join(mesh.usd(look + ("Round" if smooth else ""), f"{path}/Looks/{look}", smooth, collide=static) for (look, smooth), mesh in sorted(m.parts.items()))
    body = attrs + looks(path, *[material(k) for k in used]) + kids + physics.render(drawn, static)
    doc = f"{record['name']}: generated by tools/build/hardware_surface.py from data/hardware/surface.json. " + (
        "A fixed obstacle: its meshes collide." if static else f"A rigid body of {record['physics']['mass_kg']} kg with convex collision shapes (docs/PHYSICS.md).")
    return layer(name, prim("Xform", name, body, api), doc.replace('"', "'"))

# ---------------------------------------------------------------- the gallery
ROWS = (("person", "drone", "isru", "rover"), ("crew-rover", "logistics"), ("power", "comms"), ("habitat",))   # front to back; anything else stands in the last row
VIEWS = ("All", "Rovers", "Base", "Landers")      # the cameras; LunCoSim opens a scene through the first by name

def hardware():
    """Every record of data/hardware/*.json whose component exists or is made here."""
    out = []
    for f in sorted(DATA.glob("*.json")):
        for r in json.loads(f.read_text())["hardware"]:
            if r["id"] in MODELS or (ROOT / r.get("component", "")).is_file(): out.append(r)
    return out

def layout(only=None):
    """Where each item stands: rows by kind, the front row nearest the cameras (+Z)."""
    items = [r for r in hardware() if not only or r["id"] in only]; rows = [[r for r in items if r["kind"] in kinds] for kinds in ROWS]
    known = {k for kinds in ROWS for k in kinds}
    rows.append(sorted([r for r in items if r["kind"] not in known], key=lambda r: r.get("width_m") or 0))
    out, z = [], 0.0
    for i, row in enumerate(r for r in rows if r):
        depth = max(r.get("length_m") or 3.0 for r in row); gap = lambda r: max(1.2, 0.12*(r.get("width_m") or 3.0))
        width = sum((r.get("width_m") or 3.0) + 2.0 + gap(r) for r in row)
        z -= depth/2 if i == 0 else depth/2 + 6.0
        x = -width/2
        for r in row:
            w = r.get("width_m") or 3.0
            out.append({"record": r, "row": i, "x": x + w/2, "z": z, "man": (x + w + 1.1, z)})
            x += w + 2.0 + gap(r)
        z -= depth/2
    return out

FOCAL, APERTURE = 24.0, (20.955, 15.2908)          # lens and film gate (mm); LunCoSim keeps the vertical angle: atan(gate height / 2 / focal length)

def camera(name, at, look):
    """A fixed camera that looks at a point, exposed for sunlit ground."""
    b = f"float focalLength = {num(FOCAL)}\nfloat horizontalAperture = {num(APERTURE[0])}\nfloat verticalAperture = {num(APERTURE[1])}\nfloat2 clippingRange = (0.1, 100000)\ndouble3 lunco:cameraLookAt = {vec(look)}\n"
    return prim("Camera", name, b + "float exposure:fStop = 16\nfloat exposure:iso = 100\nfloat exposure:responsivity = 1\nfloat exposure:time = 0.008\n" + xform(at), ["LunCoCameraAPI"])

def frame(spots, lift=0.3, side=0.3, margin=1.08):
    """Where a camera stands, and the point it looks at, to show a group of spots whole: from the front, a little to
    the right and from above, in a picture 16 wide by 9 high."""
    tv = APERTURE[1]/2/FOCAL/margin; th = tv*16/9                   # how far to the side and up the lens sees, per metre of distance
    size = lambda s, k, d=3.0: s["record"].get(k) or d
    x0 = min(s["x"] - size(s, "width_m")/2 for s in spots); x1 = max(s["man"][0] + 0.5 for s in spots)
    z0 = min(s["z"] - size(s, "length_m")/2 for s in spots); z1 = max(s["z"] + size(s, "length_m")/2 for s in spots)
    h = max(size(s, "height_m", 2.0) for s in spots)
    corners = [(x, y, z) for x in (x0, x1) for y in (0, h) for z in (z0, z1)]
    back = unit((side, lift, 1)); right = unit(cross((0, 1, 0), back)); up = cross(back, right)
    look = ((x0 + x1)/2, h/2, (z0 + z1)/2); dot = lambda a, b: sum(a[i]*b[i] for i in range(3))
    for _ in range(6):
        lo, hi = 0.5, 5000.0
        for _ in range(40):                                         # the nearest distance from which every corner is in the picture
            d = (lo + hi)/2; cam = tuple(look[i] + d*back[i] for i in range(3)); seen = []
            for c in corners:
                v = tuple(c[i] - cam[i] for i in range(3)); depth = -dot(v, back)
                seen.append((dot(v, right)/depth, dot(v, up)/depth) if depth > 0.1 else (9, 9))
            ok = all(abs(x) <= th and abs(y) <= tv for x, y in seen)
            lo, hi = (lo, d) if ok else (d, hi)
        mx = (min(x for x, _ in seen) + max(x for x, _ in seen))/2; my = (min(y for _, y in seen) + max(y for _, y in seen))/2
        look = tuple(look[i] + d*(mx*right[i] + my*up[i]) for i in range(3))   # centre what is seen
    return tuple(look[i] + hi*back[i] for i in range(3)), look

def gallery(view="All", only=None, without=(), shown=None, extra="", up="../", doc=None):
    """sim/scenes/hardware.usda: every model at true scale in rows by kind, with the astronaut next to each.
    For a test with faults put in on purpose: `without` leaves models out, `shown` {id: another id} puts
    another machine in a model's place, `extra` is added to the scene, which then lies `up` from the components."""
    spots = layout(only); man = next(r for r in records() if r["id"] == "astronaut")
    by_id = {r["id"]: r for r in hardware()}; shown = shown or {}
    ref = lambda r: f"@{up}components/" + r["component"].split("/")[-1] + f"@</{camel(r['id'])}>"
    turn = (0, 180, 0)                                              # fronts toward the cameras
    lift = physics.drop()                                           # set down from just above the floor
    g, people = "", ""
    for s in spots:
        r = s["record"]
        if r["id"] in without: continue
        g += prim("Xform", camel(r["id"]), xform((s["x"], lift, s["z"]), turn), refs=ref(by_id[shown.get(r["id"], r["id"])]))
        if r["id"] != "astronaut":
            people += prim("Xform", camel(r["id"]) + "Astronaut", xform((s["man"][0], lift, s["man"][1]), turn), refs=ref(man))
    x0 = min(s["x"] - (s["record"].get("width_m") or 3)/2 for s in spots) - 15; x1 = max(s["man"][0] for s in spots) + 15
    z0 = min(s["z"] - (s["record"].get("length_m") or 3)/2 for s in spots) - 15
    far = 1500.0                                                    # the floor runs past the horizon of every view: no edge of a slab in the picture
    ground = M(); ground.box(((x0 + x1)/2, -0.25, (z0 + 15)/2), (x1 - x0 + 2*far, 0.5, 15 - z0 + 2*far))
    grid = M()                                                      # a line on the floor every 10 m, a wider one every 50 m: the scale of what stands on it
    step = lambda lo, hi: range(int(math.ceil(lo/10.0))*10, int(hi) + 1, 10)
    for gx in step(x0, x1): grid.box((gx, 0.001, (z0 + 15)/2), (0.16 if gx % 50 == 0 else 0.05, 0.002, 15 - z0))
    for gz in step(z0, 15): grid.box(((x0 + x1)/2, 0.001, gz), (x1 - x0, 0.002, 0.16 if gz % 50 == 0 else 0.05))
    body = looks("/World", surface("Ground", (0.13, 0.13, 0.135), 0.0, 0.95) + surface("GridLine", (0.26, 0.26, 0.27), 0.0, 0.9))
    body += prim("DistantLight", "Sun", "double3 xformOp:rotateXYZ = (-32, 38, 0)\nuniform token[] xformOpOrder = [\"xformOp:rotateXYZ\"]\nfloat inputs:shadow:distance = 400\n", refs="@lunco://lighting/sun.usda@</Sun>")
    body += prim("DomeLight", "Fill", "float inputs:intensity = 12000\n")          # soft light in the shadows, so that shaded sides can be read
    body += ground.usd("Ground", "/World/Looks/Ground", collide=True) + grid.usd("Grid", "/World/Looks/GridLine") + physics.gravity()
    body += prim("Xform", "Gallery", g) + prim("Xform", "Scale", people)
    rows = sorted({s["row"] for s in spots})
    groups = {"All": spots,
              "Rovers": [s for s in spots if s["row"] in rows[:2]] or spots,
              "Base": [s for s in spots if s["row"] in rows[2:4]] or spots,
              "Landers": [s for s in spots if s["row"] in rows[4:]] or spots}
    cams, poses = "", {}
    for name in VIEWS:                                              # the rows behind are seen from higher up, over the rows in front
        poses[name] = frame(groups[name], lift={"Rovers": 0.35}.get(name, 0.5))
        cams += camera(name, *poses[name])
    if only: poses[view] = frame(spots, lift=0.22, side=0.55, margin=1.02)   # a few items alone, seen closer: for checking the models and for pictures
    if only or view != VIEWS[0]: cams = camera("AShot", *poses[view]) + cams   # a picture through another view: a camera that sorts first
    else:                                                           # the camera the user flies starts at the first view: left to itself LunCoSim
        here, look = poses[VIEWS[0]]                                # stands back to see the whole floor, and the models are a dot on it
        cams += prim("Camera", "Avatar", f"uniform bool lunco:avatar = true\ndouble3 lunco:cameraLookAt = {vec(look)}\nfloat focalLength = {num(FOCAL)}\n" + xform(here),
                     ["LunCoCameraAPI", "LunCoAvatarAPI"], refs="@lunco://components/cameras/lunar_surface_camera.usda@</LunarSurfaceCamera>")
    body += cams
    if extra: return layer("World", prim("Xform", "World", body + extra), doc)
    if not only:                                                    # the twin's panel (years, missions, views), as in every scene a viewer opens
        from build import panel as plan_panel
        body += plan_panel.program("sim/scenes/hardware.usda")
    doc = "Gallery of the Moon Base plan's hardware at true scale, in rows by kind, with an astronaut next to each for size. Generated by tools/build/hardware_surface.py from data/hardware/*.json."
    return layer("World", prim("Xform", "World", body), doc)

LAYERS = {f"sim/components/{r['id']}.usda": (lambda r=r: component(r)) for r in records()}
LAYERS["sim/scenes/hardware.usda"] = gallery
