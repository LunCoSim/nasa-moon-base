"""The Moon and south pole maps: real terrain, where it stands on the Moon, the
Sun and the date, and a pin at every site of data/sites.json.

Nothing here holds a position or a date. Sites come from data/sites.json, the
colours of landing sites from data/missions.json and data/agencies.json, the
scene's date from data/terrain.json, and the terrain crops from Assets.toml.

For other builders (see docs/TERRAIN.md):

    from build import sites
    ridge = sites.RIDGE                         the detailed Connecting Ridge terrain
    x, y, z = ridge.ground(lat, lon)            a point on its surface, scene metres
    y = ridge.ground_y(x, z)                    the ground height under a local point
    sites.anchor_api(), sites.anchor(ridge)     the root prim's schemas and attributes (place and date)
    sites.sky()                                 the Sun, the Earth and Moon, exposure and shadow fill
    ridge.usd("/Root")                          the terrain prim and its material
    sites.camera(name, eye, look=point)         a camera
    sites.pins(root, sites.on_terrain(ridge), style)   pins standing on a terrain
"""
import array, json, math, struct, tomllib
from functools import cached_property
from pathlib import Path

from .usd import ROOT, Mesh, bind, emissive, indent, layer, looks, num, prim, vec, xform


def _json(name):
    return json.loads((ROOT / "data" / name).read_text())

def sites():
    return _json("sites.json")["sites"]

def scene_settings():
    return _json("terrain.json")

MOON = scene_settings()["moon"]["naif_id"]        # the Moon's number in LunCoSim's ephemeris
RADIUS_M = scene_settings()["moon"]["radius_m"]   # the sphere the LOLA heights are measured from

def prim_name(site_id):
    """A site's prim name: its id with underscores, e.g. /World/Pins/mons_mouton."""
    return site_id.replace("-", "_")

# ---------------------------------------------------------------- terrain
class Terrain:
    """One prepared crop of Assets.toml: a square height map on the plane that
    touches the Moon at the crop's centre.

    Local scene axes, as LunCoSim uses them: x east, y up, z south, metres, with
    the origin on the reference sphere at the crop's centre.
    """
    def __init__(self, key):
        entry = tomllib.loads((ROOT / "Assets.toml").read_text())[key]
        p = entry["process"]
        self.key, self.name, self.url = key, entry["name"], entry["url"]
        self.lat, self.lon = p["center_lat"], p["center_lon"]
        self.span, self.res = p["window_m"], p["target_resolution"][0]
        self.asset = p["output"]                       # scenes say @terrain/<name>@
        self.file = ROOT / ".cache" / p["output"] / "materials/textures/heightmap.tif"
        self.spacing = self.span / (self.res - 1)

    # -- where a place on the Moon is on this map
    def local(self, lat, lon):
        """(x, z) of a latitude and longitude, and how far below the touching plane the sphere is there."""
        p, p0, d = math.radians(lat), math.radians(self.lat), math.radians(lon - self.lon)
        east = RADIUS_M * math.cos(p) * math.sin(d)
        north = RADIUS_M * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(d))
        return east, -north

    def geodetic(self, x, z):
        """The latitude and longitude of a local point: the inverse of local()."""
        north, rho = -z, math.hypot(x, z)
        if rho < 1e-9: return self.lat, self.lon
        c, p0 = math.asin(rho / RADIUS_M), math.radians(self.lat)
        lat = math.asin(math.cos(c) * math.sin(p0) + north * math.sin(c) * math.cos(p0) / rho)
        lon = self.lon + math.degrees(math.atan2(x * math.sin(c), rho * math.cos(p0) * math.cos(c) - north * math.sin(p0) * math.sin(c)))
        return math.degrees(lat), (lon + 180) % 360 - 180

    def holds(self, lat, lon, margin=0.0):
        """Is this place on the map, at least `margin` metres from its edge?"""
        p, p0, d = math.radians(lat), math.radians(self.lat), math.radians(lon - self.lon)
        if math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(d) <= 0: return False   # far side of the Moon
        x, z = self.local(lat, lon)
        return max(abs(x), abs(z)) <= self.span / 2 - margin

    # -- heights
    @cached_property
    def heights(self):
        """The prepared height map: rows from north to south, metres above the reference sphere."""
        if not self.file.exists():
            raise SystemExit(f"{self.file} is missing: run tools/get_terrain.sh, which has LunCoSim download and prepare "
                             f"'{self.key}' (docs/TERRAIN.md, 'Getting the terrain').")
        with open(self.file, "rb") as f:
            head = f.read(8)
            if head[:4] != b"II*\0": raise SystemExit(f"{self.file}: not a little-endian TIFF")
            f.seek(struct.unpack("<I", head[4:])[0])
            tags = {}
            for _ in range(struct.unpack("<H", f.read(2))[0]):
                tag, kind, count, raw = struct.unpack("<HHI4s", f.read(12))
                tags[tag] = (kind, count, raw)
            def values(tag):
                kind, count, raw = tags[tag]
                size, code = {3: (2, "H"), 4: (4, "I")}[kind]
                if size * count > 4:
                    at = f.tell(); f.seek(struct.unpack("<I", raw)[0]); raw = f.read(size * count); f.seek(at)
                return struct.unpack(f"<{count}{code}", raw[:size * count])
            width, height = values(256)[0], values(257)[0]
            if (width, height) != (self.res, self.res) or values(258)[0] != 64 or values(259)[0] != 1 or values(339)[0] != 3:
                raise SystemExit(f"{self.file}: expected {self.res} x {self.res} uncompressed 64-bit heights; prepare '{self.key}' again")
            out = array.array("d")
            for at, size in zip(values(273), values(279)):
                f.seek(at); out.frombytes(f.read(size))
        return out

    def height(self, x, z):
        """Metres above the reference sphere at a local point: a smooth curve through the sixteen
        nearest samples (Catmull-Rom, along x and then along z), which is how LunCoSim fills in the
        ground between samples. The twin must use the same rule: a model set down on a straight-line
        estimate would start up to half a metre inside or above the ground the simulator collides with."""
        i, j = (x + self.span / 2) / self.spacing, (z + self.span / 2) / self.spacing
        if not (0 <= i <= self.res - 1 and 0 <= j <= self.res - 1):
            raise ValueError(f"({x:.0f}, {z:.0f}) is off the {self.key} terrain")
        i0, j0 = min(int(i), self.res - 2), min(int(j), self.res - 2)
        fx, fz, h, n = i - i0, j - j0, self.heights, self.res
        def curve(a, b, c, d, f):
            return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f * f * f)
        at = lambda col, row: h[min(max(row, 0), n - 1) * n + min(max(col, 0), n - 1)]
        return curve(*(curve(*(at(i0 + a, j0 + b) for a in (-1, 0, 1, 2)), fx) for b in (-1, 0, 1, 2)), fz)

    @cached_property
    def datum(self):
        """The middle value of the heights along the map's edge. LunCoSim bends the map onto a
        sphere of the Moon's radius plus this height (its "border datum"), so we do the same."""
        h, n = self.heights, self.res
        ring = sorted(v for i in range(n) for v in (h[i], h[(n - 1) * n + i], h[i * n], h[i * n + n - 1]))
        return ring[len(ring) // 2]

    def sag(self, x, z):
        """How far the Moon's sphere has dropped below the touching plane at a local point (negative)."""
        r = RADIUS_M + self.datum
        return math.sqrt(r * r - x * x - z * z) - r

    def ground_y(self, x, z):
        """The scene height of the ground under a local point, as LunCoSim draws it: the
        measured height plus the drop of the sphere away from the centre."""
        return self.height(x, z) + self.sag(x, z)

    def ground(self, lat, lon):
        """(x, y, z) of the ground at a latitude and longitude, in scene metres."""
        x, z = self.local(lat, lon)
        return x, self.ground_y(x, z), z

    # -- USD
    def usd(self, root, name="Terrain", collide=False):
        """The terrain prim and its material, to put under the scene's root prim `root`. `collide` gives the
        ground a collision surface for bodies to stand on (the grid is in data/physics.json)."""
        grid = _json("physics.json")["terrain"]
        ground = prim("Xform", "Ground",
            'uniform token lunco:layer = "dem"\n'
            f"asset lunco:layer:demSource = @{self.asset}@\n"
            "float lunco:layer:windowM = 0.0\n"          # 0: the whole prepared map, at its own resolution
            "int lunco:layer:targetRes = 0\n"
            "bool lunco:layer:lodViz = true\n"
            # Always the ring: LunCoSim then makes collision ground only round the bodies of a scene. Without it
            # it makes one collider of the whole map when the scene opens, which for the 400 km map of the pole
            # took 50 s, in a scene that has no body at all.
            "bool lunco:layer:colliderRing = true\n"
            + (f"int lunco:layer:colliderDepth = {grid['collider_depth']}\nint lunco:layer:colliderResolution = {grid['collider_resolution']}\n" if collide else ""),
            ["LunCoTerrainLayerAPI"])
        terrain = prim("Xform", name,
            'string lunco:assetMode = "layered"\n'
            f"int lunco:anchor:body = {MOON}\n"
            f"double lunco:anchor:lat = {self.lat!r}\n"
            f"double lunco:anchor:lon = {self.lon!r}\n"
            "double lunco:anchor:height = 0.0\n"
            f'custom string lunco:terrain:source = "{self.name}; {self.url}"\n'
            "bool lunco:terrain:horizonShadows = true\n"
            + bind(f"{root}/{name}Looks/Regolith") + ground, ["LunCoTerrainAPI", "MaterialBindingAPI"])
        shader = prim("Shader", "Shader",
            'uniform token info:implementationSource = "sourceAsset"\n'
            "uniform asset info:wesl:sourceAsset = @lunco://shaders/terrain_layered.wesl@\n"
            "uniform asset info:wesl:vertexAsset = @lunco://shaders/terrain_geomorph.wesl@\n"
            "color3f inputs:albedo = (0.13, 0.125, 0.12)\n"
            "float inputs:roughness = 0.88\n"
            "token outputs:surface\n")
        material = prim("Material", "Regolith", f"token outputs:surface.connect = <{root}/{name}Looks/Regolith/Shader.outputs:surface>\n" + shader)
        return terrain + prim("Scope", name + "Looks", material)

REGION = Terrain("south_pole_dem")      # 400 km around the pole
RIDGE = Terrain("ridge_dem")            # the Shackleton Connecting Ridge in detail

# ---------------------------------------------------------------- where and when
def anchor_api():
    """The schemas a scene's root prim needs to stand on the Moon at a fixed date."""
    return ["LunCoAnchorAPI", "LunCoEpochAPI"]

def anchor(where, lon=None):
    """Root prim attributes: the scene's origin is a place on the Moon's reference sphere,
    x east, y up, z south, at the twin's date. `where` is a Terrain (its centre), or a
    latitude followed by a longitude."""
    lat, lon = (where.lat, where.lon) if isinstance(where, Terrain) else (where, lon)
    return (f"int lunco:anchor:body = {MOON}\n"
            f"double lunco:anchor:lat = {lat!r}\n"
            f"double lunco:anchor:lon = {lon!r}\n"
            "double lunco:anchor:height = 0.0\n"
            + epoch())

def epoch():
    """The date every scene starts at, as LunCoSim wants it (a Julian date, TDB)."""
    return f"double lunco:time:epochJd = {scene_settings()['epoch']['jd_tdb']!r}\n"

def sky(look="pole"):
    """The Sun as the scene's light, the Sun, Earth and Moon where the ephemeris puts them,
    the camera's exposure and a faint even light so that ground in shadow is not pure black."""
    v = scene_settings()["look"][look]
    fill = prim("DomeLight", "ShadowFill",
        f"float inputs:intensity = {num(v['shadow_fill'])}\n"
        "color3f inputs:color = (0.8, 0.86, 1.0)\n"
        "bool lunco:dome:skybox = false\n", ["LunCoDomeAPI"])
    return (prim("DistantLight", "Sun", "", refs="@lunco://lighting/sun.usda@</Sun>")
            + prim("", "SolarSystem", "", refs="@lunco://celestial/solar_system.usda@</SolarSystem>")
            + prim("LunCoEnvironment", "Environment", f"float lunco:env:exposureEv100 = {num(v['exposure_ev100'])}\n" + fill))

def camera(name, eye, look=None, rotate=None, focal=18.0, far=4.0e6, near=1.0, avatar=False):
    """A camera at `eye` that looks at the point `look`, or is turned by `rotate` degrees.
    `avatar` makes it the camera the user flies."""
    body = (("uniform bool lunco:avatar = true\n" if avatar else "")
            + f"float focalLength = {num(focal)}\n"
            f"float2 clippingRange = ({num(near)}, {num(far)})\n"
            + (f"double3 lunco:cameraLookAt = {vec(look)}\n" if look else "")
            + xform(t=eye, r=rotate))
    if avatar:
        return prim("Camera", name, body, ["LunCoCameraAPI", "LunCoAvatarAPI"],
                    refs="@lunco://components/cameras/lunar_surface_camera.usda@</LunarSurfaceCamera>")
    return prim("Camera", name, body, ["LunCoCameraAPI"])

# ---------------------------------------------------------------- pins
# How pins look. Colours of landing sites are not here: they are the colours of the
# groups in data/agencies.json.
PIN_STYLE = {
    #  key          label in the legend                        colour              size
    "base":       ("Moon Base site",                           (0.1, 0.95, 0.95),  1.35),
    "candidate":  ("Candidate landing region",                 (0.76, 0.6, 0.42),  0.85),
    "feature":    ("Crater or mountain, for orientation",      (0.5, 0.5, 0.5),    0.55),
    "mixed":      ("Landing site of several countries",        (1.0, 1.0, 1.0),    1.0),
    "unassigned": ("Landing site with no mission listed",      (0.78, 0.78, 0.78), 1.0),
}
LANDING_SIZE = 1.0
KIND_COLORS = {k: PIN_STYLE[k][1] for k in ("base", "candidate", "feature")}     # for the panel's legend

def pin_colour(site):
    """The one rule for a pin's colour: (key, legend label, (r, g, b), relative size).

    A base, a candidate region and a named feature have a colour of their kind. A landing
    site takes the colour of the country group of the missions that go there (the first
    name in each mission's `who`); white when they belong to more than one group.
    """
    kind = site["kind"]
    if kind != "landing":
        return (kind, *PIN_STYLE[kind])
    table = _json("agencies.json")
    groups = sorted({table["agencies"][m["who"][0]]["group"] for m in _json("missions.json")["missions"] if m.get("site") == site["id"] and m.get("who")})
    if not groups: return ("unassigned", *PIN_STYLE["unassigned"])
    if len(groups) > 1: return ("mixed", *PIN_STYLE["mixed"])
    g = table["groups"][groups[0]]
    return (groups[0], g["name"], tuple(g["color"]), LANDING_SIZE)

def legend(shown=None):
    """The colours in use, in a fixed order: [(key, label, (r, g, b))]. `shown` limits it to some sites."""
    used = {}
    for s in (shown if shown is not None else sites()):
        key, label, colour, _ = pin_colour(s)
        used[key] = (label, colour)
    order = ["base"] + list(_json("agencies.json")["groups"]) + ["mixed", "unassigned", "candidate", "feature"]
    return [(k, *used[k]) for k in order if k in used]

def _frame(up):
    """Two unit vectors that make a right-handed frame with `up`: (side, up, forward)."""
    ref = (0.0, 0.0, 1.0) if abs(up[2]) < 0.9 else (1.0, 0.0, 0.0)
    a = (up[1] * ref[2] - up[2] * ref[1], up[2] * ref[0] - up[0] * ref[2], up[0] * ref[1] - up[1] * ref[0])
    n = math.sqrt(sum(c * c for c in a)); a = tuple(c / n for c in a)
    b = (a[1] * up[2] - a[2] * up[1], a[2] * up[0] - a[0] * up[2], a[0] * up[1] - a[1] * up[0])
    return a, up, b

def _marker(height, radius, up):
    """A pin: a needle from the ground to a ball, standing along `up`."""
    m = Mesh()
    ball = [(radius * math.sin(math.pi * k / 8), height - radius * math.cos(math.pi * k / 8)) for k in range(1, 8)]
    m.lathe([(0.0, 0.0), (radius * 0.16, height - radius * 0.98)] + ball + [(0.0, height + radius)], n=16)
    a, u, b = _frame(up)
    m.p = [tuple(x * a[i] + y * u[i] + z * b[i] for i in range(3)) for x, y, z in m.p]
    return m

def _ring(points, width):
    """A flat band through `points` (a closed loop of (position, up) pairs), `width` metres wide."""
    m = Mesh()
    n = len(points)
    centre = [sum(p[0][i] for p in points) / n for i in range(3)]
    for (p, up) in points:
        out = [p[i] - centre[i] for i in range(3)]
        d = sum(out[i] * up[i] for i in range(3)); out = [out[i] - d * up[i] for i in range(3)]
        k = math.sqrt(sum(c * c for c in out)) or 1.0
        m.p += [tuple(p[i] - out[i] / k * width / 2 for i in range(3)), tuple(p[i] + out[i] / k * width / 2 for i in range(3))]
    m.f = [[2 * i, 2 * i + 1, 2 * ((i + 1) % n) + 1, 2 * ((i + 1) % n)] for i in range(n)]
    return m

def _text(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"')

def pins(root, place, style, shown=None):
    """The pins of a scene, as the prim <root>/Pins with one child per site.

    `place(lat, lon)` gives a point of the scene's ground and the up direction there, or
    None when the scene does not hold that place. `style` is the scene's entry of
    data/terrain.json "pins": sizes in metres.
    """
    out, materials, listed = "", {}, []
    for s in (shown if shown is not None else sites()):
        here = place(s["lat"], s["lon"])
        if here is None: continue
        (x, y, z), up = here
        key, label, colour, size = pin_colour(s)
        materials[key] = emissive("Pin_" + key, colour, style["glow"])
        listed.append(s)
        height, radius = style["height_m"] * size, style["head_radius_m"] * size
        body = (f'custom string site:id = "{s["id"]}"\n'
                f'custom string site:name = "{_text(s["name"])}"\n'
                f'custom string site:kind = "{s["kind"]}"\n'
                f'custom string site:colour = "{key}"\n'
                f"custom double site:lat = {s['lat']!r}\n"
                f"custom double site:lon = {s['lon']!r}\n"
                + xform(t=(x, y, z))
                + _marker(height, radius, up).usd("Marker", f"{root}/Pins/Looks/Pin_{key}", smooth=True))
        if s.get("diameter_km"):
            r, loop = s["diameter_km"] * 500.0, []
            for k in range(96):
                a = 2 * math.pi * k / 96
                # a circle on the sphere around the site: step r metres in each compass direction
                dlat = math.degrees(r * math.cos(a) / RADIUS_M)
                dlon = math.degrees(r * math.sin(a) / (RADIUS_M * max(math.cos(math.radians(s["lat"] + dlat)), 1e-6)))
                q = place(s["lat"] + dlat, s["lon"] + dlon)
                if q is None: loop = []; break
                loop.append((tuple(q[0][i] - (x, y, z)[i] + q[1][i] * style["ring_lift_m"] for i in range(3)), q[1]))
            if loop:
                body += _ring(loop, style["ring_width_m"]).usd("Ring", f"{root}/Pins/Looks/Pin_{key}")
        top = tuple(up[i] * (height + radius * 1.6) for i in range(3))
        body += prim("Xform", "Label",
            "bool lunco:billboard = true\n"
            f'string lunco:billboard:text = "{_text(s["name"])}"\n'
            "float lunco:billboard:offsetY = 0.0\n"
            f"float lunco:billboard:fadeEnd = {num(style['label_range_m'])}\n"
            + xform(t=top), ["LunCoBillboardAPI"])
        out += prim("Xform", prim_name(s["id"]), body)
    keys = legend(listed)
    head = ("custom string[] legend:keys = [%s]\n" % ", ".join(f'"{k}"' for k, _, _ in keys)
            + "custom string[] legend:labels = [%s]\n" % ", ".join(f'"{_text(l)}"' for _, l, _ in keys)
            + "custom color3f[] legend:colors = [%s]\n" % ", ".join(vec(c) for _, _, c in keys))
    return prim("Xform", "Pins", head + looks(f"{root}/Pins", *[materials[k] for k, _, _ in keys]) + out)

def on_terrain(terrain, margin=0.0):
    """A `place` for pins(): on the ground of a prepared terrain, standing straight up."""
    def place(lat, lon):
        if not terrain.holds(lat, lon, margin): return None
        return terrain.ground(lat, lon), (0.0, 1.0, 0.0)
    return place

def on_globe(lat0, lon0):
    """A `place` for pins(): on the Moon's reference sphere, in a scene whose origin is
    the point (lat0, lon0) of that sphere; a pin stands away from the Moon's centre."""
    p0, l0 = math.radians(lat0), math.radians(lon0)
    east = (-math.sin(l0), math.cos(l0), 0.0)
    north = (-math.sin(p0) * math.cos(l0), -math.sin(p0) * math.sin(l0), math.cos(p0))
    upward = (math.cos(p0) * math.cos(l0), math.cos(p0) * math.sin(l0), math.sin(p0))
    def place(lat, lon):
        p, l = math.radians(lat), math.radians(lon)
        v = (math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p))     # from the Moon's centre, body axes
        e, n, u = (sum(v[i] * axis[i] for i in range(3)) for axis in (east, north, upward))
        up = (e, u, -n)                                                              # scene axes: x east, y up, z south
        return (RADIUS_M * up[0], RADIUS_M * (up[1] - 1.0), RADIUS_M * up[2]), up
    return place

# ---------------------------------------------------------------- scenes
def _panel(layer_path):
    """The prim that runs the twin's panel in a map scene (docs/PANEL.md). The panel finds
    the pins by their paths, /World/Pins/<site id with underscores>."""
    from . import panel             # here, not at the top: panel.py reads this module's colours
    assert all(panel.pin_name(s["id"]) == prim_name(s["id"]) for s in sites())
    return panel.program(layer_path)

def site(site_id):
    return next(s for s in sites() if s["id"] == site_id)

def ridge_sites():
    """The sites the detailed ridge terrain must hold: those whose id names the Connecting Ridge."""
    found = [s for s in sites() if "connecting-ridge" in s["id"]]
    for s in found:
        if not RIDGE.holds(s["lat"], s["lon"], 1000.0):
            raise SystemExit(f"{s['id']} is off the ridge terrain: move or widen [ridge_dem.process] in Assets.toml")
    return found

def south_pole():
    root, t, v = "/World", REGION, scene_settings()
    views = v["cameras"]
    over = views["overview"]
    ridge, crater = site(views["ridge"]["look_from"]), site(views["ridge"]["look_at"])
    rx, ry, rz = t.ground(ridge["lat"], ridge["lon"])
    cx, cy, cz = t.ground(crater["lat"], crater["lon"])
    # the oblique view: from beyond the crater, across it to the ridge
    dx, dz = cx - rx, cz - rz
    d = math.hypot(dx, dz)
    back, up = views["ridge"]["distance_m"], views["ridge"]["height_m"]
    eye = (cx + dx / d * back, ry + up, cz + dz / d * back)
    aim = ((rx + cx) / 2, ry, (rz + cz) / 2)
    body = (anchor(t) + sky("pole") + t.usd(root)
            + pins(root, on_terrain(t, v["pins"]["south_pole"]["edge_margin_m"]), v["pins"]["south_pole"])
            + camera("Avatar", (0.0, over["height_m"] * 0.75, over["height_m"] * 0.55), look=(0.0, 0.0, 0.0), avatar=True)
            + camera("Overview", (0.0, over["height_m"], 0.0), rotate=(-90, 0, 0))
            + camera("ShackletonRidge", eye, look=aim, focal=views["ridge"]["focal_mm"])
            + _panel("sim/scenes/south_pole.usda"))
    return layer("World", prim("Xform", "World", body, anchor_api()),
                 "The lunar south pole: real LOLA terrain 400 km across, with a pin at every landing site near the pole.")

def moon():
    root, v = "/World", scene_settings()
    c = v["cameras"]
    lat0, lon0 = c["moon_centre"]["lat"], c["moon_centre"]["lon"]
    place = on_globe(lat0, lon0)
    def above(lat, lon, height):
        (x, y, z), up = place(lat, lon)
        return (x + up[0] * height, y + up[1] * height, z + up[2] * height)
    centre = (0.0, -RADIUS_M, 0.0)
    near, pole, region = c["near_side"], c["south_pole"], c["south_pole_region"]
    target = place(region["look_lat"], region["look_lon"])[0]
    # The near side camera hangs straight above the scene's origin and looks down, north up.
    # A look-at point straight below a camera leaves "up" undecided, so it is turned instead.
    assert (near["lat"], near["lon"]) == (lat0, lon0), "the near side camera must stand above the scene's origin"
    down = (-90.0, 0.0, 0.0)
    wide = dict(far=1.0e8, near=1000.0)
    body = (anchor(lat0, lon0) + sky("moon")
            + pins(root, place, v["pins"]["moon"])
            + camera("Avatar", above(near["lat"], near["lon"], near["height_m"]), rotate=down, focal=near["focal_mm"], avatar=True, **wide)
            + camera("NearSide", above(near["lat"], near["lon"], near["height_m"]), rotate=down, focal=near["focal_mm"], **wide)
            + camera("SouthPole", above(pole["lat"], pole["lon"], pole["height_m"]), look=centre, focal=pole["focal_mm"], **wide)
            + camera("SouthPoleRegion", above(region["lat"], region["lon"], region["height_m"]), look=target, focal=region["focal_mm"], **wide)
            + _panel("sim/scenes/moon.usda"))
    return layer("World", prim("Xform", "World", body, anchor_api()),
                 "The whole Moon as a globe, with a pin at every landing site of the twin.")

def ridge_test():
    """The detailed ridge terrain on its own, with the three ridge sites pinned: the scene of its test."""
    root, t, v = "/World", RIDGE, scene_settings()
    view = v["cameras"]["ridge_detail"]
    found = ridge_sites()
    base = next(s for s in found if s["kind"] == "base")
    bx, by, bz = t.ground(base["lat"], base["lon"])
    eye = (bx + view["east_m"], by + view["height_m"], bz + view["south_m"])
    body = (anchor(t) + sky("pole") + t.usd(root)
            + pins(root, on_terrain(t), v["pins"]["ridge"], shown=found)
            + camera("Avatar", eye, look=(bx, by, bz), avatar=True, far=2.0e6)
            + observer("terrain_heights.rhai"))
    return layer("World", prim("Xform", "World", body, anchor_api()),
                 "Test: the detailed terrain of the Shackleton Connecting Ridge matches the LOLA heights.")

def observer(script, expect_faults=False):
    """The prim that runs a test script. `expect_faults` marks a scene with faults put in on purpose."""
    return prim("Scope", "Verification", prim("Scope", "Observer",
        'uniform token info:implementationSource = "sourceAsset"\n'
        f"uniform asset info:sourceAsset = @../../scripts/tests/{script}@\n", ["LunCoProgramAPI"])
        + (prim("Scope", "ExpectFaults", "") if expect_faults else ""))

def test_scene(scene, script, doc, extra=None):
    """A test: a scene of the twin with an observer script, and optional faults put in on purpose."""
    def make():
        body = observer(script, bool(extra)) + (extra() if extra else "")
        return layer("World", prim("Xform", "World", body, refs=f"@../{scene}@"), doc)
    return make

def broken_pins():
    """Faults for the negative pin test: one pin moved, one taken away. Which ones is in data/terrain.json."""
    fault = scene_settings()["tests"]["broken_pins"]
    moved, missing = site(fault["moved"]), site(fault["missing"])
    x, y, z = REGION.ground(moved["lat"], moved["lon"])
    return prim("", "Pins",
        prim("", prim_name(moved["id"]), xform(t=(x + fault["moved_east_m"], y, z)), over=True)
        + 'over "%s" (\n    active = false\n)\n{\n}\n' % prim_name(missing["id"]), over=True)

# ---------------------------------------------------------------- heights straight from LOLA
class Lola:
    """A raw LOLA polar product as downloaded: 16-bit samples on a polar stereographic
    grid, described by the label next to it. Read here without LunCoSim, to check its work."""
    def __init__(self, key):
        entry = tomllib.loads((ROOT / "Assets.toml").read_text())[key]
        self.file = ROOT / ".cache" / entry["dest"]
        label = ROOT / ".cache" / entry["process"]["pipeline"]["sources"]["label"]["dest"]
        for f in (self.file, label):
            if not f.exists(): raise SystemExit(f"{f} is missing: let LunCoSim download '{key}' first (docs/TERRAIN.md)")
        facts = {}
        for line in label.read_text().splitlines():
            name, _, value = line.partition("=")
            if value: facts.setdefault(name.strip(), value.split("<")[0].strip().strip('"'))
        if facts["MAP_PROJECTION_TYPE"] != "POLAR STEREOGRAPHIC" or facts["SAMPLE_TYPE"] != "LSB_INTEGER" or facts["SAMPLE_BITS"] != "16":
            raise SystemExit(f"{label}: not a 16-bit polar stereographic product")
        self.lines, self.samples = int(facts["LINES"]), int(facts["LINE_SAMPLES"])
        self.scale = float(facts["MAP_SCALE"])                      # metres per pixel at the pole
        self.line0, self.sample0 = float(facts["LINE_PROJECTION_OFFSET"]), float(facts["SAMPLE_PROJECTION_OFFSET"])
        self.metres = float(facts["SCALING_FACTOR"])                # height in metres = sample * this
        self.radius = float(facts["A_AXIS_RADIUS"]) * 1000.0
        self.pole, self.lon0 = float(facts["CENTER_LATITUDE"]), float(facts["CENTER_LONGITUDE"])
        if self.pole != -90.0: raise SystemExit(f"{label}: not a south pole product")

    def height(self, lat, lon):
        """Metres above the label's reference sphere, between the four nearest samples."""
        r = 2 * self.radius * math.tan(math.radians(90 + lat) / 2)      # polar stereographic, true at the pole
        a = math.radians(lon - self.lon0)
        i, j = self.sample0 + r * math.sin(a) / self.scale, self.line0 - r * math.cos(a) / self.scale
        i0, j0 = math.floor(i), math.floor(j)
        if not (0 <= i0 < self.samples - 1 and 0 <= j0 < self.lines - 1): return None
        fx, fy = i - i0, j - j0
        with open(self.file, "rb") as f:
            def row(n):
                f.seek((n * self.samples + i0) * 2)
                return struct.unpack("<2h", f.read(4))
            (a0, a1), (b0, b1) = row(j0), row(j0 + 1)
        return ((a0 * (1 - fx) + a1 * fx) * (1 - fy) + (b0 * (1 - fx) + b1 * fx) * fy) * self.metres

def write_heights():
    """Fill data/terrain.json with the LOLA height at every site a terrain holds, read from
    the raw files, and with what the tests need to know about each prepared terrain."""
    path = ROOT / "data" / "terrain.json"
    settings = json.loads(path.read_text())
    terrains = {t.key: t for t in (REGION, RIDGE)}
    raw = {key: Lola(key) for key in terrains}
    settings["terrains"] = {key: {"lat": t.lat, "lon": t.lon, "width_m": t.span, "spacing_m": t.spacing,
                                  "datum_m": round(t.datum, 3), "sources": [REFERENCE[key]]} for key, t in terrains.items()}
    rows = []
    for s in sites():
        found = {key: round(raw[key].height(s["lat"], s["lon"]), 2) for key, t in terrains.items() if t.holds(s["lat"], s["lon"], t.spacing)}
        if found:
            rows.append({"site": s["id"], "lat": s["lat"], "lon": s["lon"], "lola_m": found, "sources": [REFERENCE[k] for k in found]})
    settings["heights"] = rows
    text = json.dumps(settings, indent=2)
    # one site per line, so that a change in the data shows as one changed line
    text = text.replace(json.dumps(rows, indent=2).replace("\n", "\n  "), "[\n" + ",\n".join("    " + json.dumps(r) for r in rows) + "\n  ]")
    path.write_text(text + "\n")
    for r in rows:
        mine = {k: round(terrains[k].height(*terrains[k].local(r["lat"], r["lon"])), 2) for k in r["lola_m"]}
        print(f"{r['site']:30s} LOLA {r['lola_m']}  prepared {mine}")

REFERENCE = {"south_pole_dem": "lola-ldem-80s-80m", "ridge_dem": "lola-ldem-875s-20m"}   # keys of data/references/terrain.json

LAYERS = {
    "sim/scenes/south_pole.usda": south_pole,
    "sim/scenes/moon.usda": moon,
    "sim/scenes/tests/terrain_ridge.usda": ridge_test,
    "sim/scenes/tests/terrain_region.usda": test_scene("south_pole.usda", "terrain_heights.rhai",
        "Test: the south pole terrain matches the LOLA heights, and a shifted or mirrored map would not."),
    "sim/scenes/tests/terrain_pins.usda": test_scene("south_pole.usda", "terrain_pins.rhai",
        "Test: every site of data/sites.json near the pole has a pin at its latitude and longitude, on the ground."),
    "sim/scenes/tests/terrain_pins_moon.usda": test_scene("moon.usda", "terrain_pins.rhai",
        "Test: every site of data/sites.json has a pin at its latitude and longitude on the globe."),
    "sim/scenes/tests/terrain_pins_broken.usda": test_scene("south_pole.usda", "terrain_pins.rhai",
        "Negative test: one pin is moved and one is missing; the pin check must name exactly these two.", broken_pins),
}

if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["heights"]: write_heights()
    elif sys.argv[1:] == ["legend"]:
        for key, label, colour in legend(): print(f"{key:12s} {label:40s} {colour}")
    else: sys.exit("usage (in tools/): python3 -m build.sites heights | legend")
