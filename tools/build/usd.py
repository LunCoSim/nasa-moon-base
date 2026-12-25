"""Shared helpers for the twin's scene builders: USD text, meshes, materials and
the LunCoSim document API. Adapted from LunCo's Starship twin (Apache-2.0).

All numbers are metres, kilograms and seconds. Local frames are Y up,
right-handed, -Z forward, as LunCoSim uses them.
"""
import json, math, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------- USD writing
def num(v):
    return repr(round(float(v), 5))

def vec(v):
    return "(" + ", ".join(num(c) for c in v) + ")"

def indent(text, n=1):
    return "\n".join(("    " * n + l if l else l) for l in text.strip("\n").split("\n"))

def prim(kind, name, body="", api=(), refs=None, over=False, meta=()):
    meta = list(meta)
    if api:
        meta.append("prepend apiSchemas = [%s]" % ", ".join(f'"{a}"' for a in api))
    if refs:
        meta.append(f"prepend references = {refs}")
    head = f'{"over" if over else "def " + kind if kind else "def"} "{name}"'
    if meta:
        head += " (\n" + indent("\n".join(meta)) + "\n)"
    return head + "\n{\n" + (indent(body) + "\n" if body.strip() else "") + "}\n"

def xform(t=None, r=None, s=None):
    out, order = [], []
    for value, op in ((t, "translate"), (r, "rotateXYZ"), (s, "scale")):
        if value is not None:
            out.append(f"double3 xformOp:{op} = {vec(value)}")
            order.append(f'"xformOp:{op}"')
    out.append(f"uniform token[] xformOpOrder = [{', '.join(order)}]")
    return "\n".join(out) + "\n"

def bind(material):
    return f"rel material:binding = <{material}>\n"

def layer(default, body, doc):
    return ('#usda 1.0\n(\n    defaultPrim = "%s"\n    doc = "%s"\n    metersPerUnit = 1.0\n    upAxis = "Y"\n)\n\n' % (default, doc)) + body

# ---------------------------------------------------------------- meshes
class Mesh:
    """Points and faces. `g` remembers each piece as it was added, [first point, count, role]: the
    collision shapes are made from the pieces (build/physics.py)."""
    def __init__(self):
        self.p, self.f, self.g = [], [], []
    def add(self, pts, faces):
        o = len(self.p)
        self.p += pts
        self.f += [[i + o for i in f] for f in faces]
        self.g.append([o, len(pts), ""])
    def one(self, since, role=""):
        """Count the pieces added since piece number `since` as a single piece: a lattice, say."""
        if len(self.g) > since: self.g[since:] = [[self.g[since][0], len(self.p) - self.g[since][0], role]]
    def beam(self, a, b, w, d=None):
        """A square bar from a to b."""
        d = d or w
        ax = [b[i] - a[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in ax)); ax = [c / n for c in ax]
        ref = (0, 1, 0) if abs(ax[1]) < 0.9 else (1, 0, 0)
        u = [ax[1]*ref[2]-ax[2]*ref[1], ax[2]*ref[0]-ax[0]*ref[2], ax[0]*ref[1]-ax[1]*ref[0]]
        m = math.sqrt(sum(c * c for c in u)); u = [c / m for c in u]
        v = [ax[1]*u[2]-ax[2]*u[1], ax[2]*u[0]-ax[0]*u[2], ax[0]*u[1]-ax[1]*u[0]]
        pts = [tuple(e[i] + su*u[i]*w/2 + sv*v[i]*d/2 for i in range(3))
               for e in (a, b) for su, sv in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.add(pts, [[3,2,1,0],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])
    def box(self, c, s):
        self.beam((c[0], c[1]-s[1]/2, c[2]), (c[0], c[1]+s[1]/2, c[2]), s[2], s[0])
    def lathe(self, profile, n=48, a0=0.0, a1=2*math.pi, at=(0, 0)):
        """Turn (radius, y) points about +Y; closed when a full circle."""
        full = abs(a1 - a0 - 2*math.pi) < 1e-9
        k = n if full else n + 1
        pts = [(at[0] + r*math.cos(a0+(a1-a0)*i/n), y, at[1] + r*math.sin(a0+(a1-a0)*i/n)) for r, y in profile for i in range(k)]
        faces = []
        for j in range(len(profile)-1):
            for i in range(n):
                q = (i+1) % k
                faces.append([j*k+i, (j+1)*k+i, (j+1)*k+q, j*k+q])
        self.add(pts, faces)
    def usd(self, name, material, smooth=False, extra="", collide=False):
        """The mesh as USD. `collide` makes its own triangles a fixed obstacle (for what is built into the ground)."""
        lo = [min(p[i] for p in self.p) for i in range(3)]; hi = [max(p[i] for p in self.p) for i in range(3)]
        body = (f"point3f[] points = [{', '.join(vec(p) for p in self.p)}]\n"
                f"int[] faceVertexCounts = [{', '.join(str(len(f)) for f in self.f)}]\n"
                f"int[] faceVertexIndices = [{', '.join(str(i) for f in self.f for i in f)}]\n"
                f"float3[] extent = [{vec(lo)}, {vec(hi)}]\n"
                'uniform token subdivisionScheme = "none"\nuniform bool doubleSided = true\n' + self.normals(smooth) + bind(material) + extra)
        if collide: body += 'uniform token physics:approximation = "none"\nbool physics:collisionEnabled = true\n'
        return prim("Mesh", name, body, ["MaterialBindingAPI"] + (["PhysicsCollisionAPI", "PhysicsMeshCollisionAPI"] if collide else []))
    def normals(self, smooth):
        if not smooth:
            return ""
        acc = [[0, 0, 0] for _ in self.p]
        for f in self.f:
            a, b, c = (self.p[f[i]] for i in (0, 1, 2))
            if len(f) > 3 and math.dist(a, b) < 1e-6: b, c = self.p[f[2]], self.p[f[3]]
            if math.dist(a, c) < 1e-6 or math.dist(b, c) < 1e-6: c = self.p[f[3]]
            u = [b[i]-a[i] for i in range(3)]; v = [c[i]-a[i] for i in range(3)]
            n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
            for i in f:
                for k in range(3): acc[i][k] += n[k]
        out = []
        for n in acc:
            m = math.sqrt(sum(c*c for c in n)) or 1
            out.append(vec([c/m for c in n]))
        return f"normal3f[] normals = [{', '.join(out)}] (\n    interpolation = \"vertex\"\n)\n"

def truss(m, corners, y0, y1, step, leg, brace):
    """Vertical lattice through four (x, z) corners."""
    n = max(1, round((y1-y0)/step)); h = (y1-y0)/n; since = len(m.g)
    for c in corners: m.beam((c[0], y0, c[1]), (c[0], y1, c[1]), leg)
    for j in range(n+1):
        for i in range(4):
            a, b = corners[i], corners[(i+1) % 4]; y = y0 + j*h
            m.beam((a[0], y, a[1]), (b[0], y, b[1]), brace)
            if j < n:
                p, q = (a, b) if (i+j) % 2 else (b, a)
                m.beam((p[0], y, p[1]), (q[0], y+h, q[1]), brace)
    m.one(since)                                             # the lattice collides as one column

def surface(name, color, metallic=0.0, rough=0.8):
    return prim("Material", name, f"token outputs:surface.connect = <{{looks}}/{name}/Shader.outputs:surface>\n" + prim("Shader", "Shader",
        f'uniform token info:id = "UsdPreviewSurface"\ncolor3f inputs:diffuseColor = {vec(color)}\nfloat inputs:metallic = {metallic}\nfloat inputs:roughness = {rough}\ntoken outputs:surface\n'))

def picture(name, file):
    base = f"{{looks}}/{name}"
    return prim("Material", name, f"token outputs:surface.connect = <{base}/Shader.outputs:surface>\n"
        + prim("Shader", "Shader", f'uniform token info:id = "UsdPreviewSurface"\ncolor3f inputs:diffuseColor.connect = <{base}/Pixels.outputs:rgb>\nfloat inputs:roughness = 1.0\nfloat inputs:metallic = 0.0\ntoken outputs:surface\n')
        + prim("Shader", "Pixels", f'uniform token info:id = "UsdUVTexture"\nasset inputs:file = @{file}@\ntoken inputs:sourceColorSpace = "sRGB"\ntoken inputs:wrapS = "clamp"\ntoken inputs:wrapT = "clamp"\nfloat2 inputs:st.connect = <{base}/UV.outputs:result>\nfloat3 outputs:rgb\n')
        + prim("Shader", "UV", 'uniform token info:id = "UsdPrimvarReader_float2"\ntoken inputs:varname = "st"\nfloat2 outputs:result\n'))

def looks(path, *mats):
    return prim("Scope", "Looks", "".join(mats).replace("{looks}", path + "/Looks"))

def emissive(name, color, glow=1.0):
    """A material that gives off its own light: pins, beacons, lamps."""
    return prim("Material", name, f"token outputs:surface.connect = <{{looks}}/{name}/Shader.outputs:surface>\n" + prim("Shader", "Shader",
        f'uniform token info:id = "UsdPreviewSurface"\ncolor3f inputs:diffuseColor = {vec(color)}\ncolor3f inputs:emissiveColor = {vec([c * glow for c in color])}\nfloat inputs:roughness = 0.6\ntoken outputs:surface\n'))

# ---------------------------------------------------------------- LunCoSim API
class Sim:
    """A running LunCoSim started with --no-ui --api PORT."""
    def __init__(self, port): self.url = f"http://127.0.0.1:{port}/api"
    def cmd(self, command, **params):
        r = urllib.request.Request(self.url + "/commands", json.dumps({"type": "ExecuteCommand", "command": command, "params": params}).encode(), {"Content-Type": "application/json"})
        why = ""
        for _ in range(100):
            try:
                with urllib.request.urlopen(r, timeout=60) as f: return json.load(f)
            except urllib.error.HTTPError as e: why = e.read().decode()
            if "awaiting dependency" not in why and "lease" not in why: break
            time.sleep(0.2)     # LunCoSim is still loading the layer's references
        sys.exit(f"{command}: {why[:1500]}")
    def docs(self): return self.cmd("ListOpenDocuments")["data"]["open_documents"]
    def save_layer(self, path, text):
        """Write one USD layer through the document API, so LunCoSim parses what is saved."""
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        before = {d["doc_id"] for d in self.docs()}
        old = target.exists()
        self.cmd("OpenFile", path=str(target)) if old else self.cmd("NewDocument", kind="usd")
        doc = None
        for _ in range(100):
            fresh = [d["doc_id"] for d in self.docs() if d["doc_id"] not in before and d["kind"] == "usd"]
            if fresh: doc = fresh[0]; break
            time.sleep(0.1)
        if doc is None: sys.exit(f"{path}: LunCoSim opened no document")
        if not old:     # relative references resolve only from a saved layer
            self.cmd("SaveAsDocument", doc_id=doc, path=str(target)); time.sleep(0.4)
        reply = self.cmd("ApplyUsdOps", doc_id=doc, label=f"Generate {path}", ops=[{"ReplaceSource": {"edit_target": "@root@", "text": text}}])
        saved = self.cmd("SaveDocument", doc_id=doc)
        time.sleep(0.4)
        self.cmd("CloseDocument", doc_id=doc)
        return reply, saved
