"""The landers of the plan as USD components, and a scene that lines them up.

Every lander is a function that takes its record of data/hardware/landers.json
and returns a Kit of named meshes. Overall sizes come from the record: the
height, the footprint (legs included) and, where the record has them, the
diameter of the body. Everything else is a proportion of those, read off the
published pictures named in the record's sources. Each model is a rigid body
(build/physics.py): its collision shapes are made from the pieces of its meshes,
its mass is the record's landed mass.

Each component follows the contract of data/README.md: the origin is on the
ground at the centre of the footprint, Y is up, -Z is forward, metres.
tools/check_landers.py checks the result against the data.
"""
import json, math

from build.usd import ROOT, Mesh, emissive, layer, looks, prim, surface, vec, xform
from build import physics

DATA = ROOT / "data/hardware/landers.json"
TAU = 2*math.pi
E = 0.002           # radius that closes a turned shape on its axis

def records(path=DATA):
    return {r["id"]: r for r in json.load(open(path))["hardware"]}

def camel(name):
    return "".join(w.capitalize() for w in name.split("-"))

# ---------------------------------------------------------------- shapes
def _unit(v):
    n = math.sqrt(sum(c*c for c in v)); return [c/n for c in v]

def _cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]

def pol(r, deg, y=0.0):
    """A point at radius r and height y, deg degrees round from +X towards +Z."""
    return (r*math.cos(math.radians(deg)), y, r*math.sin(math.radians(deg)))

def spin(m, profile, a=(0, 0, 0), b=None, n=12, phase=0.0):
    """Turn (radius, distance) points about the line from a towards b (up when b is not given).
    Give the profile from the a end to the b end for faces that look outwards."""
    w = _unit([b[i]-a[i] for i in range(3)]) if b else [0, 1, 0]
    u = _unit(_cross((0, 1, 0) if abs(w[1]) < 0.9 else (1, 0, 0), w)) if abs(w[1]) < 0.999 else [1, 0, 0]
    v = _cross(u, w)
    pts = [tuple(a[k] + w[k]*d + r*(math.cos(phase + TAU*i/n)*u[k] + math.sin(phase + TAU*i/n)*v[k]) for k in range(3))
           for r, d in profile for i in range(n)]
    m.add(pts, [[j*n+i, (j+1)*n+i, (j+1)*n+(i+1) % n, j*n+(i+1) % n] for j in range(len(profile)-1) for i in range(n)])

def tube(m, a, b, r, n=8, r1=None):
    """A round bar from a to b."""
    e = min(E, r/8); l = math.dist(a, b)
    spin(m, [(e, 0), (r, 0), (r if r1 is None else r1, l), (e, l)], a, b, n)

def capsule(m, a, b, r, n=14, k=4):
    """A tank with round ends, from tip a to tip b."""
    l = math.dist(a, b); e = min(E, r/8)
    low = [(max(e, r*math.sin(math.pi/2*i/k)), r - r*math.cos(math.pi/2*i/k)) for i in range(k+1)]
    spin(m, low + [(q, l - s) for q, s in reversed(low)], a, b, n)

def ball(m, c, r, n=16, k=8, squash=1.0):
    """A sphere at c, flattened vertically by squash."""
    spin(m, [(max(min(E, r/8), r*math.sin(math.pi*i/k)), -r*squash*math.cos(math.pi*i/k)) for i in range(k+1)], c, None, n)

def bell(m, exit_at, r, length, n=16, to=None):
    """An engine nozzle that opens at exit_at and narrows towards `to` (up when not given), with its chamber."""
    to = to or (exit_at[0], exit_at[1] + 1, exit_at[2])
    spin(m, [(r, 0), (0.9*r, 0.18*length), (0.72*r, 0.42*length), (0.48*r, 0.68*length), (0.24*r, 0.9*length), (0.2*r, length),
             (0.36*r, 1.08*length), (0.36*r, 1.3*length), (min(E, r/8), 1.3*length)], exit_at, to, n)

def pad(m, at, r, h, n=16):
    """A footpad standing on the ground at `at`."""
    spin(m, [(E, 0), (0.82*r, 0), (r, 0.45*h), (r, 0.7*h), (0.5*r, h), (E, h)], (at[0], 0, at[2]), None, n)

def slab(m, c, x, y, z):
    """A box at c from three half-edges, which need not follow the axes."""
    if sum(_cross(z, x)[i]*y[i] for i in range(3)) < 0: x = [-q for q in x]
    pts = [tuple(c[i] + s*y[i] + su*z[i] + sv*x[i] for i in range(3)) for s in (-1, 1) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m.add(pts, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])

def plate(m, r, y0, y1, sides, phase=0.0, at=(0, 0), r1=None):
    """A flat prism with `sides` corners at radius r (r1 at the top), the first one phase degrees round from +X."""
    a = math.radians(phase)
    m.lathe([(E, y0), (r, y0), (r if r1 is None else r1, y1), (E, y1)], sides, a, a + TAU, at)

def wall(m, lines, deg, dist, y, half_w, half_h, thick=0.02, nx=4, ny=3):
    """An upright panel that faces outwards at deg degrees, dist from the axis, with a grid of lines on it."""
    out = pol(1, deg); side = pol(1, deg + 90); c = pol(dist, deg, y)
    slab(m, c, [q*half_w for q in side], (0, half_h, 0), [q*thick for q in out])
    t = min(half_w, half_h)*0.015
    for i in range(1, nx):
        f = 2*i/nx - 1
        slab(lines, [c[k] + side[k]*half_w*f for k in range(3)], [q*t for q in side], (0, half_h, 0), [q*thick*1.3 for q in out])
    for j in range(1, ny):
        slab(lines, (c[0], c[1] + half_h*(2*j/ny - 1), c[2]), [q*half_w for q in side], (0, t, 0), [q*thick*1.3 for q in out])

def leg(struts, pads, hip, foot, lows=(), r=0.05, pad_r=0.2, pad_h=0.06, knee=0.85, braces=None, r2=None):
    """A landing leg: the main strut from hip, on the body, to the footpad on the ground at foot,
    braced from the low points on the body to the strut, knee of the way down."""
    top = (foot[0], pad_h*0.8, foot[2])
    tube(struts, hip, top, r)
    k = [hip[i] + (top[i]-hip[i])*knee for i in range(3)]
    for low in lows: tube(struts if braces is None else braces, low, k, r2 or r*0.6, 6)
    pad(pads, foot, pad_r, pad_h)

def ladder(m, a, b, width, steps, r=0.025):
    """Two rails from a to b with steps between them."""
    d = _unit([b[0]-a[0], 0, b[2]-a[2]]); s = [-d[2]*width/2, 0, d[0]*width/2]
    for q in (-1, 1): tube(m, [a[i] + q*s[i] for i in range(3)], [b[i] + q*s[i] for i in range(3)], r, 6)
    for j in range(1, steps + 1):
        p = [a[i] + (b[i]-a[i])*j/(steps+1) for i in range(3)]
        tube(m, [p[i] - s[i] for i in range(3)], [p[i] + s[i] for i in range(3)], r*0.8, 6)

def dish(m, c, r, to, n=16):
    """A dish antenna at c that looks towards `to`."""
    spin(m, [(E, 0), (0.45*r, 0.05*r), (0.75*r, 0.14*r), (r, 0.26*r)], c, to, n)

class Kit:
    """The named meshes of one model, each with its material."""
    def __init__(self): self.parts = {}
    def __call__(self, name, material, smooth=False):
        if name not in self.parts: self.parts[name] = (Mesh(), material, smooth)
        return self.parts[name][0]
    def points(self): return [p for m, _, _ in self.parts.values() for p in m.p]
    def faces(self): return sum(len(m.f) for m, _, _ in self.parts.values())
    def size(self):
        """Height, width (X) and length (Z) of everything, and the lowest point and the centre of the footprint."""
        p = self.points(); lo = [min(q[i] for q in p) for i in range(3)]; hi = [max(q[i] for q in p) for i in range(3)]
        return {"height_m": hi[1], "width_m": hi[0]-lo[0], "length_m": hi[2]-lo[2], "lowest_m": lo[1], "centre_m": ((hi[0]+lo[0])/2, (hi[2]+lo[2])/2)}

MATERIALS = {
    "White": surface("White", (0.9, 0.9, 0.88), 0.0, 0.55),
    "Grey": surface("Grey", (0.42, 0.43, 0.45), 0.3, 0.6),
    "Dark": surface("Dark", (0.05, 0.05, 0.06), 0.2, 0.6),
    "Gold": surface("Gold", (1.0, 0.7, 0.2), 0.35, 0.42),
    "Copper": surface("Copper", (0.85, 0.42, 0.16), 0.35, 0.42),
    "Silver": surface("Silver", (0.8, 0.81, 0.83), 0.45, 0.38),
    "Foil": surface("Foil", (0.72, 0.73, 0.76), 0.4, 0.5),
    "Solar": surface("Solar", (0.012, 0.018, 0.055), 0.3, 0.3),
    "Lines": surface("Lines", (0.55, 0.57, 0.62), 0.6, 0.4),
    "Engine": surface("Engine", (0.2, 0.2, 0.22), 0.8, 0.45),
    "Glass": surface("Glass", (0.02, 0.03, 0.05), 0.6, 0.1),
    "Blue": surface("Blue", (0.08, 0.18, 0.55), 0.1, 0.5),
    "Red": surface("Red", (0.75, 0.1, 0.08), 0.1, 0.5),
    "Orange": surface("Orange", (0.95, 0.38, 0.05), 0.1, 0.5),
    "Yellow": surface("Yellow", (0.92, 0.72, 0.1), 0.1, 0.5),
    "Brown": surface("Brown", (0.3, 0.2, 0.14), 0.3, 0.5),
    "Lamp": emissive("Lamp", (1.0, 0.95, 0.82), 2.0),
}

# ---------------------------------------------------------------- the landers
def blue_moon_mk1(d):
    """A white eight-sided upper body over a gold core with four white tanks, one engine, four legs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; R = s["body_diameter_m"]/2; U = s["upper_body_width_m"]/2
    p = 0.05*W; F = W/2 - p; n = s["legs"]
    bell(k("Engine", "Engine", True), (0, 0.055*H, 0), 0.075*H, 0.13*H, 20)
    plate(k("Frame", "Gold"), 0.62*R, 0.2*H, 0.225*H, 8, 22.5)
    k("Core", "Gold", True).lathe([(E, 0.21*H), (0.46*R, 0.21*H), (0.46*R, 0.42*H), (0.75*U, 0.47*H), (E, 0.47*H)], 24)
    for i in range(n):
        a = (i + 0.5)*360/n
        capsule(k("LowerTanks", "White", True), pol(0.9*R, a, 0.13*H), pol(0.9*R, a, 0.42*H), 0.43*R, 18, 5)
        capsule(k("UpperTanks", "Gold", True), pol(0.924*U + 0.14*R, a, 0.6*H), pol(0.924*U + 0.14*R, a, 0.86*H), 0.19*R, 12, 4)
    body = k("UpperBody", "White"); t = math.radians(22.5)
    body.lathe([(E, 0.465*H), (0.76*U, 0.465*H), (U, 0.62*H), (U, 0.955*H), (E, 0.955*H)], 8, t, t + TAU)
    plate(k("Deck", "Grey"), 1.03*U, 0.955*H, 0.965*H, 8, 22.5)
    plate(k("SolarPanel", "Solar"), 0.9*U, 0.965*H, 0.975*H, 8, 22.5)
    rail = k("Rail", "Silver")
    for i in range(8):
        a, b = pol(0.98*U, 22.5 + 45*i, 0.995*H), pol(0.98*U, 67.5 + 45*i, 0.995*H)
        tube(rail, a, b, 0.004*H, 6); tube(rail, (a[0], 0.965*H, a[2]), a, 0.004*H, 6)
    tube(rail, pol(0.6*U, 200, 0.965*H), pol(0.6*U, 200, H - 0.01*H), 0.006*H, 6)
    ball(rail, pol(0.6*U, 200, H - 0.01*H), 0.01*H, 8, 4)
    dish(k("Antenna", "Silver", True), pol(1.02*U, 160, 0.9*H), 0.045*H, pol(2*U, 160, 0.98*H))
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Copper", True), k("Pads", "Gold", True), pol(0.5*R, a, 0.43*H), pol(F, a), [pol(0.6*R, a - 30, 0.21*H), pol(0.6*R, a + 30, 0.21*H)], 0.011*H, p, 0.012*H)
    return k

def blue_moon_mk2(d):
    """The crew cabin at the base, a tank in an open frame above it, white shields round the upper tank, four legs, stairs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; R = s["body_diameter_m"]/2; n = s["legs"]
    p = 0.035*W; F = W/2 - p; top_cabin = 0.33*H
    for i in range(3): bell(k("Engines", "Engine", True), pol(0.32*R, 90 + 120*i, 0.035*H), 0.04*H, 0.06*H, 16)
    k("Skirt", "Gold", True).lathe([(E, 0.085*H), (0.86*R, 0.085*H), (0.94*R, 0.105*H), (0.93*R, 0.108*H)], 32)
    k("Cabin", "White", True).lathe([(0.93*R, 0.105*H), (0.93*R, top_cabin - 0.02*H), (0.82*R, top_cabin), (E, top_cabin)], 40)
    glass = k("Windows", "Glass"); grey = k("Hatch", "Grey")
    for a in (-104, -76):
        slab(glass, pol(0.93*R + 0.01*R, a, 0.225*H), [q*0.085*R for q in pol(1, a + 90)], (0, 0.024*H, 0), [q*0.02*R for q in pol(1, a)])
        slab(grey, pol(0.93*R + 0.005*R, a, 0.225*H), [q*0.1*R for q in pol(1, a + 90)], (0, 0.029*H, 0), [q*0.018*R for q in pol(1, a)])
    door = -42
    slab(grey, pol(0.935*R, door, 0.175*H), [q*0.15*R for q in pol(1, door + 90)], (0, 0.055*H, 0), [q*0.02*R for q in pol(1, door)])
    tube(k("Port", "Silver", True), pol(0.9*R, -135, 0.2*H), pol(1.0*R, -135, 0.2*H), 0.03*H, 16)
    # the tank in its open frame
    ball(k("MiddleTank", "Foil", True), (0, 0.445*H, 0), 0.9*R, 32, 10, 0.092*H/(0.9*R))
    frame = k("Frame", "Silver", True); y0, y1 = top_cabin, 0.55*H; m = 16
    for y in (y0, y1): frame.lathe([(0.94*R, y - 0.006*H), (0.99*R, y - 0.006*H), (0.99*R, y + 0.006*H), (0.94*R, y + 0.006*H), (0.94*R, y - 0.006*H)], 32)
    for i in range(m):
        a = 360*i/m
        tube(frame, pol(0.965*R, a, y0), pol(0.965*R, a + 360/m, y1), 0.0045*H, 6)
        tube(frame, pol(0.965*R, a + 360/m, y0), pol(0.965*R, a, y1), 0.0045*H, 6)
    # the upper tank and its shields
    k("UpperTank", "White", True).lathe([(E, 0.55*H), (0.82*R, 0.55*H), (0.86*R, 0.58*H), (0.86*R, 0.86*H), (0.8*R, 0.905*H), (0.64*R, 0.945*H), (0.36*R, 0.972*H), (E, 0.982*H)], 40)
    k("Stripe", "Blue", True).lathe([(0.865*R, 0.868*H), (0.872*R, 0.874*H), (0.865*R, 0.88*H)], 40)
    shield = k("Shields", "White")
    for i in range(n):
        c = (i + 0.5)*360/n; rows = [(0.555*H, 1.06*R, 41), (0.66*H, 1.03*R, 39), (0.77*H, 0.98*R, 33), (0.875*H, 0.92*R, 26)]; cols = 6
        pts = [pol(r, c + half*(2*j/cols - 1), y) for y, r, half in rows for j in range(cols + 1)]
        shield.add(pts, [[q*(cols+1) + j, (q+1)*(cols+1) + j, (q+1)*(cols+1) + j + 1, q*(cols+1) + j + 1] for q in range(len(rows)-1) for j in range(cols)])
    ant = k("Antennas", "Silver", True)
    for a in (35, 215):
        tube(ant, pol(0.6*R, a, 0.94*H), pol(0.72*R, a, 0.965*H), 0.004*H, 6)
        dish(ant, pol(0.72*R, a, 0.965*H), 0.022*H, pol(1.6*R, a, 1.02*H))
    tube(ant, (0, 0.975*H, 0), (0, H, 0), 0.005*H, 6)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Gold", True), k("Pads", "Gold", True), pol(0.96*R, a, top_cabin), pol(F, a), [pol(0.93*R, a - 24, 0.1*H), pol(0.93*R, a + 24, 0.1*H)],
            0.011*H, p, 0.012*H, 0.86, k("Braces", "Silver", True), 0.006*H)
    # the stairs from the hatch to the ground
    stairs = k("Stairs", "Silver", True); foot = pol(0.93*R + 0.125*H, door, 0.003*H); head = pol(0.95*R, door, 0.118*H)
    ladder(stairs, head, foot, 0.06*H, 7, 0.0025*H)
    for q in (-1, 1):
        side = [c*q*0.03*H for c in pol(1, door + 90)]
        a, b = [head[i] + side[i] for i in range(3)], [foot[i] + side[i] for i in range(3)]
        tube(stairs, (a[0], a[1] + 0.06*H, a[2]), (b[0], b[1] + 0.06*H, b[2]), 0.002*H, 6)
        for f in (0.0, 0.5, 1.0):
            c = [a[i] + (b[i] - a[i])*f for i in range(3)]; tube(stairs, c, (c[0], c[1] + 0.06*H, c[2]), 0.002*H, 6)
    return k

def griffin(d):
    """Low and wide: a square deck over a cone of engines, four round tanks, solar panel walls on two sides, a leg at each corner."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.045*W; F = W/2 - p; C = 0.34*W
    plate(k("Deck", "Grey"), C, 0.56*H, 0.61*H, n)
    k("Cone", "Silver", True).lathe([(E, 0.2*H), (0.24*C, 0.2*H), (0.42*C, 0.56*H)], 24)
    eng = k("Engines", "Engine", True)
    for at in [(0, 0)] + [pol(0.15*C, 60*i)[::2] for i in range(6)]: bell(eng, (at[0], 0.11*H, at[1]), 0.06*C, 0.09*H, 10)
    for i in range(n):
        a = (i + 0.5)*360/n
        ball(k("Tanks", "Foil", True), pol(0.5*C, a, 0.38*H), 0.2*C, 18, 8)
        slab(k("Radiators", "White"), pol(0.69*C, a, 0.5*H), [q*0.5*C for q in pol(1, a + 90)], (0, 0.055*H, 0), [q*0.01*C for q in pol(1, a)])
    for a in (45, 135): wall(k("SolarPanels", "Solar"), k("PanelLines", "Lines"), a, 0.707*C + 0.02*C, 0.64*H, 0.68*C, 0.33*H, 0.012*C, 6, 4)
    k("Adapter", "Silver", True).lathe([(0.26*C, 0.61*H), (0.3*C, 0.61*H), (0.3*C, 0.67*H), (0.26*C, 0.67*H), (0.26*C, 0.61*H)], 24)
    box = k("Boxes", "Gold")
    for a, r in ((20, 0.55), (160, 0.5), (250, 0.6)): slab(box, pol(r*C, a, 0.66*H), [q*0.12*C for q in pol(1, a + 90)], (0, 0.05*H, 0), [q*0.1*C for q in pol(1, a)])
    ramps = k("Ramps", "Silver")       # folded back on the deck
    for a in (-45, -135):
        for q in (-0.3, 0.3):
            c = [pol(0.36*C, a, 0.625*H)[i] + pol(q*C, a + 90)[i] for i in range(3)]
            slab(ramps, c, [v*0.045*C for v in pol(1, a + 90)], (0, 0.012*H, 0), [v*0.33*C for v in pol(1, a)])
    mast = k("Mast", "Silver", True)
    tube(mast, pol(0.8*C, 90, 0.61*H), pol(0.8*C, 90, 0.985*H), 0.012*H, 6); ball(mast, pol(0.8*C, 90, 0.985*H), 0.015*H, 8, 4)
    ball(k("Lamp", "Lamp", True), pol(0.75*C, -90, 0.66*H), 0.02*H, 8, 4)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Gold", True), k("Pads", "Silver", True), pol(C, a, 0.56*H), pol(F, a), [pol(0.5*C, a - 32, 0.24*H), pol(0.5*C, a + 32, 0.24*H)],
            0.028*H, p, 0.03*H, 0.8, k("Braces", "Silver", True), 0.016*H)
    return k

def nova_c(d):
    """A tall six-sided body on six long thin legs, a tank and an engine under it."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; R = s["body_diameter_m"]/2; n = s["legs"]; p = 0.045*W; F = W/2 - p
    bell(k("Engine", "Engine", True), (0, 0.1*H, 0), 0.34*R, 0.11*H, 16)
    ball(k("Tank", "Foil", True), (0, 0.39*H, 0), 0.82*R, 24, 10)
    plate(k("LowerBody", "Dark"), R, 0.4*H, 0.62*H, n)
    plate(k("UpperBody", "White"), R, 0.62*H, 0.92*H, n)
    plate(k("TopPanel", "Solar"), 0.9*R, 0.92*H, 0.93*H, n)
    face = R*math.cos(math.pi/n)
    for a in (330, 150): wall(k("SolarPanels", "Solar"), k("PanelLines", "Lines"), a, face + 0.03*R, 0.67*H, 0.44*R, 0.2*H, 0.02*R, 3, 6)
    ball(k("HeliumTanks", "Copper", True), pol(face + 0.3*R, 270, 0.68*H), 0.42*R, 18, 8)
    ball(k("HeliumTanks", "Copper", True), pol(face + 0.18*R, 210, 0.56*H), 0.26*R, 14, 6)
    box = k("Boxes", "Foil")
    for a, r, h in ((0, 0.45, 0.035), (130, 0.5, 0.05), (250, 0.4, 0.03)): slab(box, pol(r*R, a, (0.93 + h/2)*H), [q*0.2*R for q in pol(1, a + 90)], (0, h*H/2, 0), [q*0.25*R for q in pol(1, a)])
    top = k("Antennas", "Silver", True)
    tube(top, pol(0.6*R, 60, 0.93*H), pol(0.6*R, 60, 0.992*H), 0.006*H, 6); ball(top, pol(0.6*R, 60, 0.992*H), 0.008*H, 8, 4)
    dish(top, pol(0.5*R, 200, 0.95*H), 0.03*H, pol(2*R, 200, 1.1*H))
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Silver", True), k("Pads", "Silver", True), pol(R, a, 0.43*H), pol(F, a), [pol(0.55*R, a - 34, 0.27*H), pol(0.55*R, a + 34, 0.27*H)], 0.011*H, p, 0.012*H, 0.97, None, 0.007*H)
    return k

def blue_ghost(d):
    """A gold box with a dish on its deck, solar panels on two sides, a leg with a round pad at each corner."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.07*W; F = W/2 - p; B = 0.3*W; T = 0.28*W
    bell(k("Engine", "Engine", True), (0, 0.09*H, 0), 0.05*W, 0.13*H, 16)
    for i in range(8): bell(k("Thrusters", "Engine", True), pol(0.2*W, 22.5 + 45*i, 0.2*H), 0.012*W, 0.07*H, 8)
    for i in range(n): ball(k("Tanks", "Gold", True), pol(0.14*W, (i + 0.5)*360/n, 0.28*H), 0.085*W, 16, 8)
    k("Body", "Gold").lathe([(E, 0.32*H), (B, 0.32*H), (T, 0.8*H), (E, 0.8*H)], n)
    plate(k("Deck", "Dark"), 1.04*T, 0.8*H, 0.82*H, n)
    plate(k("TopPanel", "Solar"), 0.55*T, 0.82*H, 0.835*H, n, 0, pol(0.3*T, 45)[::2])
    for a in (45, 225): wall(k("SolarPanels", "Solar"), k("PanelLines", "Lines"), a, 0.707*(B + T)/2 + 0.009*W, 0.56*H, 0.6*T, 0.2*H, 0.006*W, 5, 3)
    top = k("Antennas", "Silver", True); base = pol(0.45*T, 225, 0.82*H); hub = (base[0], 0.87*H, base[2])
    tube(top, base, hub, 0.012*H, 6); dish(k("Dish", "White", True), hub, 0.085*W, (hub[0] + pol(1, 250)[0], hub[1] + 1.2, hub[2] + pol(1, 250)[2]))
    tube(top, pol(0.8*T, 0, 0.82*H), pol(0.8*T, 0, 0.99*H), 0.008*H, 6); slab(k("Camera", "Dark"), pol(0.8*T, 0, 0.985*H), (0.025*H, 0, 0), (0, 0.015*H, 0), (0, 0, 0.02*H))
    box = k("Payloads", "Foil")
    for a, r in ((120, 0.55), (310, 0.6)): slab(box, pol(r*T, a, 0.86*H), [q*0.12*T for q in pol(1, a + 90)], (0, 0.04*H, 0), [q*0.14*T for q in pol(1, a)])
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Gold", True), k("Pads", "Silver", True), pol(T, a, 0.78*H), pol(F, a), [pol(0.71*B, a - 38, 0.33*H), pol(0.71*B, a + 38, 0.33*H)], 0.022*H, p, 0.035*H, 0.88, None, 0.014*H)
    return k

def starship_hls(d):
    """A white hull with a dark band of solar panels below the nose, an elevator down its side, six legs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; R = s["body_diameter_m"]/2; n = s["legs"]; p = 0.04*W; F = W/2 - p
    b, band, nose, tip = 0.035*H, 0.63*H, 0.72*H, 0.84*H; long = H - nose; rho = (R*R + long*long)/(2*R)
    def ogive(y): return max(E, math.sqrt(max(0, rho*rho - (y - nose)**2)) + R - rho) if y > nose else R
    def run(y0, y1, steps): return [(ogive(y0 + (y1 - y0)*i/steps), y0 + (y1 - y0)*i/steps) for i in range(steps + 1)]
    k("Hull", "White", True).lathe([(R, b), (R, band)], 48)
    k("SolarBand", "Solar", True).lathe([(R, band)] + run(nose, tip, 6), 48)
    k("Nose", "White", True).lathe(run(tip, H, 14), 48)
    k("Base", "Dark", True).lathe([(E, b + 0.02*H), (0.985*R, b + 0.02*H), (0.985*R, b)], 32)
    seams = k("Seams", "Grey", True)
    for i in range(1, 9): y = b + (band - b)*i/9; seams.lathe([(R + 0.004*R, y - 0.001*H), (R + 0.008*R, y), (R + 0.004*R, y + 0.001*H)], 48)
    lines = k("PanelLines", "Lines", True)
    for y in (band, nose, tip): lines.lathe([(ogive(y) + 0.004*R, y - 0.0012*H), (ogive(y) + 0.01*R, y), (ogive(y) + 0.004*R, y + 0.0012*H)], 48)
    eng = k("Engines", "Engine", True)
    for i in range(3):
        bell(eng, pol(0.2*R, 90 + 120*i, 0.012*H), 0.145*R, 0.032*H, 16)
        bell(eng, pol(0.62*R, 30 + 120*i, 0.012*H), 0.27*R, 0.036*H, 20)
    front = -90
    for i in range(4):          # the windows of the cabin, lit from inside
        a = front + (i - 1.5)*7; y = 0.775*H; r = ogive(y)
        slab(k("Windows", "Lamp"), pol(r, a, y), [q*0.035*R for q in pol(1, a + 90)], (0, 0.006*H, 0), [q*0.012*R for q in pol(1, a)])
    for i in range(n):          # the landing engines, half way up
        for q in (-5, 5): slab(k("LandingEngines", "Dark"), pol(R, i*360/n + q, 0.565*H), [c*0.05*R for c in pol(1, i*360/n + q + 90)], (0, 0.008*H, 0), [c*0.012*R for c in pol(1, i*360/n + q)])
    # the elevator: a door below the band, two rails to the ground, the platform
    slab(k("Hatch", "Dark"), pol(R, front, 0.6*H), [q*0.2*R for q in pol(1, front + 90)], (0, 0.022*H, 0), [q*0.012*R for q in pol(1, front)])
    lift = k("Elevator", "Silver", True); half = math.degrees(0.22)
    for q in (-half, half): tube(lift, pol(R + 0.03*R, front + q, 0.02*H), pol(R + 0.03*R, front + q, 0.625*H), 0.0022*H, 6)
    tube(lift, pol(R, front, 0.63*H), pol(R + 0.3*R, front, 0.63*H), 0.003*H, 6)
    c = pol(R + 0.19*R, front, 0.022*H); out = pol(1, front); side = pol(1, front + 90); fl = 0.15*R
    slab(k("Platform", "Grey"), c, [q*fl for q in side], (0, 0.002*H, 0), [q*fl for q in out])
    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = [c[i] + side[i]*fl*sx + out[i]*fl*sz for i in range(3)]; tube(lift, q, (q[0], q[1] + 0.024*H, q[2]), 0.0015*H, 6)
        r = [c[i] + side[i]*fl*sz + out[i]*fl*(-sx) for i in range(3)]; tube(lift, (q[0], q[1] + 0.024*H, q[2]), (r[0], r[1] + 0.024*H, r[2]), 0.0015*H, 6)
    for i in range(n):
        a = i*360/n
        slab(k("LegFairings", "White"), pol(R + 0.03*R, a, 0.09*H), [q*0.13*R for q in pol(1, a + 90)], (0, 0.055*H, 0), [q*0.05*R for q in pol(1, a)])
        leg(k("Legs", "White", True), k("Pads", "Grey", True), pol(R + 0.04*R, a, 0.11*H), pol(F, a), [pol(R, a - 9, b), pol(R, a + 9, b)], 0.0045*H, p, 0.006*H, 0.84, k("Braces", "Grey", True), 0.003*H)
    return k

def lanyue(d):
    """A white upright cabin, four yellow outriggers that each carry an engine, legs between them, a ladder down the front leg."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.04*W; F = W/2 - p; C = 0.2*H; front = -90
    plate(k("Base", "White"), 0.31*H, 0.22*H, 0.34*H, 8, 22.5)
    k("Cabin", "White", True).lathe([(C, 0.34*H), (C, 0.8*H), (0.8*C, 0.86*H), (E, 0.86*H)], 32)
    k("DockingPort", "Silver", True).lathe([(0.42*C, 0.86*H), (0.5*C, 0.86*H), (0.5*C, 0.93*H), (0.42*C, 0.93*H), (0.42*C, 0.86*H)], 24)
    top = k("Antennas", "Silver", True)
    for a in (0, 180):
        tube(top, pol(0.7*C, a, 0.86*H), pol(1.45*C, a, 0.9*H), 0.006*H, 6)
        spin(k("SolarDiscs", "Solar", True), [(E, 0), (0.42*C, 0), (0.42*C, 0.006*H), (E, 0.006*H)], pol(1.45*C, a, 0.9*H), None, 20)
    tube(top, pol(0.7*C, 120, 0.86*H), pol(0.7*C, 120, 0.992*H), 0.005*H, 6); ball(top, pol(0.7*C, 120, 0.992*H), 0.008*H, 8, 4)
    dish(k("Dish", "White", True), pol(0.75*C, 235, 0.9*H), 0.035*H, pol(2*C, 235, 1.0*H))
    hatch = k("Hatch", "Grey"); glass = k("Windows", "Glass", True)
    slab(hatch, pol(C, front, 0.5*H), [q*0.42*C for q in pol(1, front + 90)], (0, 0.085*H, 0), [q*0.03*C for q in pol(1, front)])
    for y, r in ((0.52*H, 0.2*C), (0.7*H, 0.14*C)): tube(glass, pol(C, front, y), pol(1.06*C, front, y), r, 14)
    for a in (0, 180, 38, 142): capsule(k("Tanks", "Silver", True), pol(1.28*C, a, 0.4*H), pol(1.28*C, a, 0.74*H), 0.27*C, 12, 4)
    for i in range(4):          # the rover's wheels, stowed on the wall behind
        c = pol(C, 90, (0.5 + 0.13*(i//2))*H); q = pol((i % 2 - 0.5)*0.72*C, 180)
        c = [c[j] + q[j] for j in range(3)]; tube(k("RoverWheels", "White", True), c, (c[0], c[1], c[2] + 0.3*C), 0.055*H, 14)
        tube(k("WheelRims", "Silver", True), (c[0], c[1], c[2] + 0.3*C), (c[0], c[1], c[2] + 0.32*C), 0.03*H, 10)
    for i in range(n):
        a = (i + 0.5)*360/n
        slab(k("Outriggers", "Yellow"), pol(0.37*H, a, 0.37*H), [q*0.05*H for q in pol(1, a + 90)], (0, 0.03*H, 0), [q*0.12*H for q in pol(1, a)])
        for q in (-14, 14): tube(k("Outriggers", "Yellow"), pol(C, a + q, 0.56*H), pol(0.47*H, a, 0.39*H), 0.008*H, 6)
        bell(k("Engines", "Engine", True), pol(0.45*H, a, 0.15*H), 0.055*H, 0.15*H, 16)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Brown", True), k("Pads", "Grey", True), pol(0.3*H, a, 0.32*H), pol(F, a), [pol(0.28*H, a - 26, 0.23*H), pol(0.28*H, a + 26, 0.23*H)], 0.013*H, p, 0.014*H, 0.86, k("Braces", "Silver", True), 0.008*H)
    slab(k("Porch", "Grey"), pol(0.37*H, front, 0.345*H), [q*0.08*H for q in pol(1, front + 90)], (0, 0.004*H, 0), [q*0.06*H for q in pol(1, front)])
    ladder(k("Ladder", "Silver", True), pol(0.43*H, front, 0.345*H), pol(F - 1.4*p, front, 0.035*H), 0.09*H, 7, 0.004*H)
    return k

def change_7(d):
    """A squat box in gold foil with a solar panel, a dish, a rover and a six-legged hopping probe on it."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.05*W; F = W/2 - p; B = 0.3*W
    bell(k("Engine", "Engine", True), (0, 0.1*H, 0), 0.07*W, 0.2*H, 16)
    plate(k("Body", "Gold"), B, 0.3*H, 0.72*H, n)
    plate(k("Deck", "Grey"), 1.02*B, 0.72*H, 0.735*H, n)
    # the solar panel, raised on its hinge at the back of the deck
    slab(k("SolarPanel", "Solar"), (0, 0.84*H, 0.32*B), (0.5*B, 0, 0), (0, 0.12*H, 0.11*B), (0, 0.003*W, -0.004*W))
    slab(k("Radiator", "White"), pol(0.707*B + 0.004*W, 45, 0.52*H), [q*0.42*B for q in pol(1, 135)], (0, 0.13*H, 0), [q*0.004*W for q in pol(1, 45)])
    slab(k("Flag", "Red"), pol(0.707*B + 0.004*W, -45, 0.6*H), [q*0.14*B for q in pol(1, 45)], (0, 0.05*H, 0), [q*0.004*W for q in pol(1, -45)])
    for i in range(3): ball(k("Domes", "Silver", True), [pol(0.707*B, -45, 0.42*H)[j] + pol((i - 1)*0.22*B, 45)[j] for j in range(3)], 0.035*W, 12, 6)
    top = k("Antennas", "White", True); hub = pol(0.75*B, 180, 0.9*H)
    tube(top, pol(0.75*B, 180, 0.735*H), hub, 0.012*H, 6); dish(top, hub, 0.075*W, (hub[0] - 0.6, hub[1] + 1, hub[2] - 0.4))
    tube(top, pol(0.8*B, 0, 0.735*H), pol(0.8*B, 0, 0.99*H), 0.008*H, 6); ball(top, pol(0.8*B, 0, 0.99*H), 0.01*H, 8, 4)
    # the rover, stowed on the front left face
    a = -135; c = pol(0.707*B + 0.09*W, a, 0.5*H); out = pol(1, a); side = pol(1, a + 90)
    slab(k("Rover", "Grey"), c, [q*0.1*W for q in side], (0, 0.07*H, 0), [q*0.06*W for q in out])
    slab(k("RoverPanel", "Solar"), (c[0], c[1] + 0.085*H, c[2]), [q*0.11*W for q in side], (0, 0.006*H, 0), [q*0.07*W for q in out])
    for i in range(6):
        w = [c[j] + side[j]*0.075*W*(i % 3 - 1) + out[j]*0.075*W*(1 if i < 3 else -1) for j in range(3)]
        tube(k("RoverWheels", "Dark", True), (w[0] - side[0]*0.012*W, w[1] - 0.07*H, w[2] - side[2]*0.012*W), (w[0] + side[0]*0.012*W, w[1] - 0.07*H, w[2] + side[2]*0.012*W), 0.035*H, 10)
    # the hopping probe on the deck
    h = pol(0.4*B, -60, 0.82*H)
    slab(k("Hopper", "Gold"), h, (0.07*W, 0, 0), (0, 0.06*H, 0), (0, 0, 0.07*W))
    dish(top, (h[0], h[1] + 0.07*H, h[2]), 0.035*W, (h[0] + 0.3, h[1] + 1, h[2] - 0.5))
    for i in range(6): tube(k("HopperLegs", "Silver", True), (h[0] + pol(0.07*W, 60*i)[0], h[1], h[2] + pol(0.07*W, 60*i)[2]), (h[0] + pol(0.11*W, 60*i)[0], 0.74*H, h[2] + pol(0.11*W, 60*i)[2]), 0.006*H, 6)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Gold", True), k("Pads", "Silver", True), pol(B, a, 0.52*H), pol(F, a), [pol(0.71*B, a - 36, 0.31*H), pol(0.71*B, a + 36, 0.31*H)], 0.022*H, p, 0.03*H, 0.86, None, 0.014*H)
    return k

def argonaut(d):
    """An eight-sided body under a thick cargo deck, a solar array on one side, tanks and engines below, four tripod legs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; R = s["body_diameter_m"]/2; n = s["legs"]; p = 0.045*W; F = W/2 - p; face = R*math.cos(math.pi/8)
    for i in range(4): bell(k("Engines", "Engine", True), pol(0.2*R, 45 + 90*i, 0.21*H), 0.09*R, 0.09*H, 14)
    for i in range(4): ball(k("Tanks", "Foil", True), pol(0.5*R, 45 + 90*i, 0.39*H), 0.3*R, 18, 8)
    plate(k("Body", "White"), R, 0.37*H, 0.7*H, 8, 22.5)
    plate(k("CargoDeck", "Foil"), 1.06*R, 0.7*H, 0.745*H, 8, 22.5)
    wall(k("SolarArray", "Solar"), k("PanelLines", "Lines"), -45, face + 0.02*R, 0.535*H, 0.36*R, 0.14*H, 0.012*R, 3, 2)
    for a in (45, 135, 225): slab(k("Radiators", "Grey"), pol(face + 0.01*R, a, 0.535*H), [q*0.34*R for q in pol(1, a + 90)], (0, 0.13*H, 0), [q*0.01*R for q in pol(1, a)])
    posts = k("Posts", "Silver", True)
    for i in range(4): tube(posts, pol(0.92*R, 45 + 90*i, 0.745*H), pol(0.92*R, 45 + 90*i, 0.83*H), 0.018*R, 8)
    slab(k("Cargo", "White"), (0, 0.845*H, 0), (0.42*R, 0, 0), (0, 0.1*H, 0), (0, 0, 0.32*R))
    tube(posts, pol(0.7*R, 200, 0.745*H), pol(0.7*R, 200, 0.99*H), 0.012*R, 6); ball(posts, pol(0.7*R, 200, 0.99*H), 0.01*H, 8, 4)
    dish(k("Dish", "White", True), pol(0.75*R, 20, 0.8*H), 0.06*H, pol(2*R, 20, 1.05*H)); tube(posts, pol(0.75*R, 20, 0.745*H), pol(0.75*R, 20, 0.8*H), 0.012*R, 6)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Copper", True), k("Pads", "Silver", True), pol(face, a, 0.56*H), pol(F, a), [pol(0.93*R, a - 24, 0.38*H), pol(0.93*R, a + 24, 0.38*H)], 0.013*H, p, 0.014*H, 0.9, k("Braces", "Grey", True), 0.008*H)
    return k

def nova_d(d):
    """A low wide drum of black solar panels in orange frames, a black tapered section with one engine, four splayed legs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.04*W; F = W/2 - p; R = 0.346*W; deck = 0.83*H; m = 12
    bell(k("Engine", "Silver", True), (0, 0.2*H, 0), 0.06*W, 0.1*H, 16)
    k("Taper", "Dark").lathe([(E, 0.3*H), (0.1*W, 0.3*H), (0.95*R, 0.54*H)], m)
    plate(k("Drum", "Orange"), R, 0.54*H, deck, m)
    for i in range(m): slab(k("SolarPanels", "Solar"), pol(R*math.cos(math.pi/m) + 0.004*W, (i + 0.5)*360/m, (0.54*H + deck)/2), [q*0.2*R for q in pol(1, (i + 0.5)*360/m + 90)], (0, 0.115*H, 0), [q*0.004*W for q in pol(1, (i + 0.5)*360/m)])
    plate(k("Deck", "Dark"), 0.97*R, deck, deck + 0.008*H, m)
    top = k("Antennas", "Silver", True)
    for i in range(3): tube(top, pol(0.12*R, 120*i, deck), (0, deck + 0.07*H, 0), 0.006*H, 6)
    tube(top, (0, deck + 0.07*H, 0), (0, H, 0), 0.004*H, 6)
    hub = pol(0.5*R, 200, deck + 0.07*H); tube(top, pol(0.5*R, 200, deck), hub, 0.008*H, 6); dish(k("Dish", "White", True), hub, 0.06*W, (hub[0] - 0.5, hub[1] + 1, hub[2] - 0.4))
    tube(top, pol(0.5*R, 60, deck + 0.03*H), pol(1.2*R, 60, deck + 0.03*H), 0.006*H, 6); slab(k("Boxes", "Foil"), pol(1.2*R, 60, deck + 0.03*H), (0.02*W, 0, 0), (0, 0.02*H, 0), (0, 0, 0.02*W))
    for a, r in ((330, 0.55), (120, 0.6)): slab(k("Boxes", "Foil"), pol(r*R, a, deck + 0.04*H), [q*0.12*R for q in pol(1, a + 90)], (0, 0.035*H, 0), [q*0.1*R for q in pol(1, a)])
    legs = k("Legs", "Dark", True)
    for i in range(n):
        a = i*360/n; foot = pol(F, a); toe = (foot[0], 0.03*H, foot[2])
        for q in (-13, 13): tube(legs, pol(R, a + q, 0.55*H), toe, 0.011*H, 8)
        for q in (-40, 40): tube(legs, pol(0.1*W, a + q, 0.31*H), [pol(R, a, 0.55*H)[j]*0.25 + toe[j]*0.75 for j in range(3)], 0.007*H, 6)
        pad(k("Pads", "Grey", True), foot, p, 0.035*H)
    return k

def ispace_ultra(d):
    """A wide eight-sided band of solar cells over gold foil, a dish between two upright panels on top, four legs."""
    k = Kit(); H, W, s = d["height_m"], d["width_m"], d["specs"]; n = s["legs"]; p = 0.05*W; F = W/2 - p; R = 0.4*W; face = R*math.cos(math.pi/8)
    bell(k("Engines", "Engine", True), (0, 0.12*H, 0), 0.055*W, 0.1*H, 16)
    for i in range(4): bell(k("Engines", "Engine", True), pol(0.16*W, 90*i, 0.17*H), 0.025*W, 0.06*H, 10)
    k("Foil", "Gold", True).lathe([(E, 0.25*H), (0.17*W, 0.25*H), (0.3*W, 0.5*H)], 8)
    for i in range(4): ball(k("Tanks", "Gold", True), pol(0.2*W, 45 + 90*i, 0.37*H), 0.11*W, 16, 8)
    plate(k("Band", "Dark"), R, 0.49*H, 0.73*H, 8, 22.5)
    for i in range(8): wall(k("SolarCells", "Solar"), k("PanelLines", "Lines"), 45*i, face + 0.004*W, 0.61*H, 0.36*R, 0.095*H, 0.004*W, 3, 2)
    for a in (0, 180): wall(k("UprightPanels", "Solar"), k("PanelLines", "Lines"), a, 0.2*W, 0.855*H, 0.15*W, 0.125*H, 0.012*W, 3, 3)
    top = k("Antennas", "Silver", True); hub = (0, 0.8*H, 0)
    tube(top, (0, 0.73*H, 0), hub, 0.012*H, 6); dish(top, hub, 0.085*W, (0, hub[1] + 1, -0.9))
    tube(top, pol(0.75*R, 90, 0.73*H), pol(0.75*R, 90, 0.992*H), 0.006*H, 6); ball(top, pol(0.75*R, 90, 0.992*H), 0.008*H, 8, 4)
    for i in range(n):
        a = i*360/n
        leg(k("Legs", "Silver", True), k("Pads", "Silver", True), pol(face, a, 0.5*H), pol(F, a), [pol(0.2*W, a - 32, 0.3*H), pol(0.2*W, a + 32, 0.3*H)], 0.012*H, p, 0.014*H, 0.88, k("Braces", "Dark", True), 0.008*H)
    return k

MODELS = {"blue-moon-mk1": blue_moon_mk1, "griffin": griffin, "nova-c": nova_c, "blue-ghost": blue_ghost, "starship-hls": starship_hls, "blue-moon-mk2": blue_moon_mk2,
          "lanyue": lanyue, "change-7": change_7, "argonaut": argonaut, "nova-d": nova_d, "ispace-ultra": ispace_ultra}

# ---------------------------------------------------------------- layers
def kit(name, data=None):
    """The model of one lander, built from its record."""
    return MODELS[name]((data or records())[name])

def meshes(k):
    """A model's meshes by name, as the component names them."""
    return [(part, m) for part, (m, _, _) in k.parts.items()]

def solids(name, data=None):
    """The collision shapes of one lander, made from its meshes."""
    d = (data or records())[name]; return physics.solids_of(d, meshes(kit(name, data)))

def component(name):
    d = records()[name]; root = camel(name); k = kit(name); path = "/" + root
    used = [MATERIALS[m] for m in dict.fromkeys(mat for _, mat, _ in k.parts.values())]
    api, attrs, kids = physics.body(path, d, physics.solids_of(d, meshes(k)))
    drawn = "".join(m.usd(part, f"/{root}/Looks/{mat}", smooth) for part, (m, mat, smooth) in k.parts.items())
    body = attrs + looks(path, *used) + kids + physics.render(drawn)
    doc = (f"{d['name']}: {d['height_m']} m tall, a rigid body of {d['physics']['mass_kg']} kg as it stands on the Moon, with convex collision shapes "
           "(docs/PHYSICS.md). Sizes and mass from data/hardware/landers.json; made by tools/build/hardware_landers.py.")
    return layer(root, prim("Xform", root, body, api), doc)

def camera(name, at, look, focal=24.0):
    b = f"float focalLength = {focal}\nfloat2 clippingRange = (0.1, 5000)\nfloat exposure:fStop = 11\nfloat exposure:iso = 100\nfloat exposure:responsivity = 1\nfloat exposure:time = 0.004\ndouble3 lunco:cameraLookAt = {vec(look)}\n"
    return prim("Camera", name, b + xform(at), ["LunCoCameraAPI"])

def placing(data=None):
    """Where each lander stands in the line: smallest first, a gap between neighbours. {id: x}."""
    d = data or records(); x = 0.0; out = {}; last = None
    for name in sorted(MODELS, key=lambda i: d[i]["height_m"]):
        w = d[name]["width_m"]
        if last is not None: x += last/2 + w/2 + 0.45*max(last, w) + 1.5
        out[name] = x; last = w
    return out

def lineup():
    """Every lander side by side at true scale on a flat floor, for pictures."""
    d = records(); at = placing(d); W = "/LandersLineup"; xs = list(at.values()); mid = (min(xs) + max(xs))/2; span = max(xs) - min(xs)
    tall = max(d[i]["height_m"] for i in at)
    b = prim("DistantLight", "Sun", "double3 xformOp:rotateXYZ = (-32, 145, 0)\nfloat inputs:shadow:distance = 400\n", refs="@lunco://lighting/sun.usda@</Sun>")
    b += prim("DomeLight", "Fill", "float inputs:intensity = 2500\ncolor3f inputs:color = (0.8, 0.82, 0.9)\n")
    floor = Mesh(); floor.box((mid, -0.25, 0), (span + 6000, 0.5, 6000))
    ruler = Mesh()                                                  # a line across the row every 10 m, a wider one every 50 m, between two rails
    x0, x1 = math.floor((min(xs) - 15)/10)*10, math.ceil((max(xs) + 15)/10)*10
    for gx in range(x0, x1 + 1, 10): ruler.box((gx, 0.001, 0), (0.16 if gx % 50 == 0 else 0.05, 0.002, 30))
    for gz in (-15, 15): ruler.box(((x0 + x1)/2, 0.001, gz), (x1 - x0, 0.002, 0.05))
    b += looks(W, surface("Regolith", (0.32, 0.32, 0.33), 0.0, 1.0) + surface("Ruler", (0.5, 0.5, 0.51), 0.0, 0.9))
    b += floor.usd("Floor", W + "/Looks/Regolith", collide=True) + ruler.usd("Ruler", W + "/Looks/Ruler") + physics.gravity()
    for name, x in at.items():
        b += prim("Xform", camel(name), xform((x, physics.drop(), 0)), refs=f"@../components/{name}.usda@</{camel(name)}>")
    order = sorted(xs)                                              # a person for scale, between the first two landers of the row and after the last
    for n, x in enumerate(((order[0] + order[1])/2, order[-1] + 5.0)):
        b += prim("Xform", f"Astronaut{n + 1}", xform((x, physics.drop(), 0)), refs="@../components/astronaut.usda@</Astronaut>")
    def shot(ids, pad=1.1, side=0.25, up=0.3, focal=24.0):
        """A camera in front (-Z) that frames these landers. The simulator takes the vertical field of view
        from USD's default film height and the horizontal one from the picture's 16:9 shape."""
        x0 = min(at[i] - d[i]["width_m"]/2 for i in ids); x1 = max(at[i] + d[i]["width_m"]/2 for i in ids); h = max(d[i]["height_m"] for i in ids)
        half_h = math.atan(15.2908/2/focal); half_w = math.atan(15.2908*16/9/2/focal)
        deep = max(d[i]["length_m"] for i in ids)/2
        dist = pad*max(((x1 - x0)/2 + side*deep)/math.tan(half_w), (h/2 + up*deep)/math.tan(half_h)) + deep
        c = ((x0 + x1)/2, h*0.5, 0); q = math.sqrt(1 + side*side + up*up)
        return (c[0] + side*dist/q, c[1] + up*dist/q, -dist/q), c
    order = list(at)
    b += camera("All", *shot(order, 1.06, 0.1, 0.06))
    b += camera("Small", *shot([i for i in order if d[i]["height_m"] < tall/8], 1.08, 0.12, 0.2))
    b += camera("Medium", *shot([i for i in order if tall/8 <= d[i]["height_m"] < tall/2], 1.08, 0.12, 0.12))
    for name in order: b += camera("At" + camel(name), *shot([name], 1.12, 0.35, 0.3))
    here, look = shot(order, 1.06, 0.1, 0.06)
    b += prim("Camera", "Avatar", f"uniform bool lunco:avatar = true\ndouble3 lunco:cameraLookAt = {vec(look)}\nfloat focalLength = 24\n" + xform(here), ["LunCoCameraAPI", "LunCoAvatarAPI"], refs="@lunco://components/cameras/lunar_surface_camera.usda@</LunarSurfaceCamera>")
    return layer("LandersLineup", prim("Xform", "LandersLineup", b), "The landers of the plan side by side at true scale, for pictures. Made by tools/build/hardware_landers.py.")

LAYERS = {f"sim/components/{name}.usda": (lambda name=name: component(name)) for name in MODELS}
LAYERS["sim/scenes/landers_lineup.usda"] = lineup
